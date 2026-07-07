import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks, Request
import os
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from app.database.connection import get_db
from app.api.auth import get_current_user, oauth2_scheme
from app.models.user import User
from app.models.video import Video
from app.models.comment import Comment
from app.models.like import Like
from app.schemas.video import VideoCreate, VideoResponse, VideoStatusResponse, UploadUrlResponse
from app.schemas.comment import CommentCreate, CommentResponse
from app.services.s3_service import s3_service
from app.services.video_service import video_service
from app.tasks.transcode import transcode_video
from app.core.config import settings
from app.core.logger import logger
from app.core.security import decode_access_token
from app.core.redis_client import redis_client

router = APIRouter(prefix="/api/videos", tags=["Videos"])

DEMO_HLS_URLS = {
    "bbb-demo": "https://b.jsrdn.com/strm/channels/9xjalwa/master.m3u8",
    "tos-demo": "https://9xjio.wiseplayout.com/9XM/master.m3u8",
    "sintel-demo": "https://mumt03.tangotv.in/Dsly5z3H7SMUSIC/index.m3u8",
    "ed-demo": "https://cdn-4.pishow.tv/live/1007/master.m3u8"
}

class UploadUrlRequest(BaseModel):
    filename: str
    content_type: str

@router.post("/upload-url", response_model=UploadUrlResponse)
def get_upload_url(payload: UploadUrlRequest, current_user: User = Depends(get_current_user)):
    """Generate a presigned upload URL for the raw video file."""
    unique_id = uuid.uuid4().hex
    # Sanitize filename
    clean_filename = "".join(c for c in payload.filename if c.isalnum() or c in "._-").strip()
    object_key = f"raw/{unique_id}_{clean_filename}"
    
    try:
        upload_url = s3_service.generate_presigned_upload_url(object_key)
        return {
            "upload_url": upload_url,
            "object_key": object_key
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not generate upload URL: {str(e)}"
        )

@router.post("", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
def create_video(
    video_in: VideoCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a video database record (pending status) and trigger background HLS transcoding."""
    video_id = uuid.uuid4().hex[:12] # Generate a clean 12-char ID
    
    db_video = Video(
        id=video_id,
        title=video_in.title,
        description=video_in.description,
        raw_file_key=video_in.raw_file_key,
        status="pending",
        uploader_id=current_user.id,
        views_count=0
    )
    
    db.add(db_video)
    db.commit()
    db.refresh(db_video)
    
    # Trigger background transcoding Celery task
    try:
        transcode_video.delay(video_id)
        logger.info(f"Triggered Celery task for video transcoding: {video_id}")
    except Exception as e:
        logger.warning(
            f"Celery/Redis not available ({e}). "
            f"Falling back to in-process FastAPI BackgroundTasks for video {video_id}."
        )
        background_tasks.add_task(transcode_video, video_id)
    
    # Prepare response
    return VideoResponse(
        id=db_video.id,
        title=db_video.title,
        description=db_video.description,
        raw_file_key=db_video.raw_file_key,
        status=db_video.status,
        duration=db_video.duration,
        views_count=db_video.views_count,
        thumbnail_url=None,
        playlist_url=None,
        created_at=db_video.created_at,
        uploader_id=db_video.uploader_id,
        uploader_username=current_user.username
    )

@router.get("", response_model=List[VideoResponse])
def list_videos(
    search: Optional[str] = Query(None, description="Search term for video titles"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Retrieve lists of published (ready) videos with pagination and title search."""
    videos = video_service.get_videos(db, search, limit, offset)
    response_list = []
    for v in videos:
        # Generate signed URLs for thumbnail & playlist
        thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
        playlist_url = DEMO_HLS_URLS[v.id] if v.id in DEMO_HLS_URLS else s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
        
        response_list.append(VideoResponse(
            id=v.id,
            title=v.title,
            description=v.description,
            raw_file_key=v.raw_file_key,
            status=v.status,
            duration=v.duration,
            views_count=v.views_count,
            thumbnail_url=thumb_url,
            playlist_url=playlist_url,
            created_at=v.created_at,
            uploader_id=v.uploader_id,
            uploader_username=v.uploader.username if v.uploader else "Unknown"
        ))
    return response_list

@router.get("/trending", response_model=List[VideoResponse])
def list_trending(db: Session = Depends(get_db)):
    """Retrieve hot videos based on Redis views and watch frequency, with DB fallbacks."""
    videos = video_service.get_trending_videos(db, limit=10)
    response_list = []
    for v in videos:
        thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
        playlist_url = DEMO_HLS_URLS[v.id] if v.id in DEMO_HLS_URLS else s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
        
        response_list.append(VideoResponse(
            id=v.id,
            title=v.title,
            description=v.description,
            raw_file_key=v.raw_file_key,
            status=v.status,
            duration=v.duration,
            views_count=v.views_count,
            thumbnail_url=thumb_url,
            playlist_url=playlist_url,
            created_at=v.created_at,
            uploader_id=v.uploader_id,
            uploader_username=v.uploader.username if v.uploader else "Unknown"
        ))
    return response_list

@router.get("/{id}", response_model=VideoResponse)
def get_video_by_id(id: str, db: Session = Depends(get_db)):
    """Fetch video metadata and signed player URLs for streaming."""
    v = db.query(Video).filter(Video.id == id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        
    thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
    playlist_url = DEMO_HLS_URLS[v.id] if v.id in DEMO_HLS_URLS else s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
    
    return VideoResponse(
        id=v.id,
        title=v.title,
        description=v.description,
        raw_file_key=v.raw_file_key,
        status=v.status,
        duration=v.duration,
        views_count=v.views_count,
        thumbnail_url=thumb_url,
        playlist_url=playlist_url,
        created_at=v.created_at,
        uploader_id=v.uploader_id,
        uploader_username=v.uploader.username if v.uploader else "Unknown"
    )

@router.get("/{id}/status", response_model=VideoStatusResponse)
def get_video_status(id: str, db: Session = Depends(get_db)):
    """Retrieve live transcoding status and progress percentage."""
    v = db.query(Video).filter(Video.id == id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
    
    # Read progress from Redis
    progress = 0
    try:
        prog_val = redis_client.get(f"video:{id}:progress")
        if prog_val is not None:
            progress = int(prog_val)
        elif v.status == "ready":
            progress = 100
    except Exception as e:
        logger.error(f"Error checking progress in Redis: {e}")
        if v.status == "ready":
            progress = 100
            
    return {
        "status": v.status,
        "progress": progress
    }

@router.post("/{id}/like")
def like_video(id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Like a video (unique mapping constraint checked)."""
    # Check if video exists
    v = db.query(Video).filter(Video.id == id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        
    # Check if already liked
    existing_like = db.query(Like).filter(Like.video_id == id, Like.user_id == current_user.id).first()
    if existing_like:
        return {"message": "Video already liked"}
        
    new_like = Like(video_id=id, user_id=current_user.id)
    db.add(new_like)
    db.commit()
    return {"message": "Video liked successfully"}

@router.delete("/{id}/like")
def unlike_video(id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Unlike a video."""
    like = db.query(Like).filter(Like.video_id == id, Like.user_id == current_user.id).first()
    if not like:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Like not found")
    db.delete(like)
    db.commit()
    return {"message": "Video unliked successfully"}

@router.get("/{id}/comments", response_model=List[CommentResponse])
def get_comments(
    id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Retrieve comments for a specific video (paginated, newest first)."""
    comments = db.query(Comment).filter(Comment.video_id == id).order_by(Comment.created_at.desc()).offset(offset).limit(limit).all()
    return [
        CommentResponse(
            id=c.id,
            content=c.content,
            video_id=c.video_id,
            user_id=c.user_id,
            username=c.user.username if c.user else "Deleted User",
            created_at=c.created_at
        ) for c in comments
    ]

@router.post("/{id}/comments", response_model=CommentResponse)
def post_comment(id: str, payload: CommentCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Post a comment on a video."""
    # Check if video exists
    v = db.query(Video).filter(Video.id == id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        
    new_comment = Comment(
        content=payload.content,
        video_id=id,
        user_id=current_user.id
    )
    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)
    
    return CommentResponse(
        id=new_comment.id,
        content=new_comment.content,
        video_id=new_comment.video_id,
        user_id=new_comment.user_id,
        username=current_user.username,
        created_at=new_comment.created_at
    )

@router.post("/{id}/watch")
def record_watch(id: str, db: Session = Depends(get_db), token: Optional[str] = Depends(oauth2_scheme)):
    """Record a video view and watch history."""
    # Validate video
    v = db.query(Video).filter(Video.id == id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        
    user_id = None
    if token:
        payload = decode_access_token(token)
        if payload:
            user_id = payload.get("user_id")

    video_service.record_watch(db, id, user_id)
    return {"message": "View recorded"}

@router.delete("/{id}")
def delete_video(id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Delete a video, including all database and S3 stored objects."""
    try:
        success = video_service.delete_video(db, id, current_user.id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        return {"message": "Video deleted successfully"}
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to delete video: {str(e)}")

@router.put("/upload-local")
async def upload_local(key: str, request: Request):
    """Local file upload endpoint to bypass S3/MinIO for non-docker setups."""
    uploads_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads"))
    dest_path = os.path.join(uploads_dir, key.replace("/", os.sep))
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    
    # Read the raw request body and write to local destination
    with open(dest_path, "wb") as f:
        async for chunk in request.stream():
            f.write(chunk)
            
    logger.info(f"Locally uploaded file saved to: {dest_path}")
    return {"message": "Upload successful"}

