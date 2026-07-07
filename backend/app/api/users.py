from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database.connection import get_db
from app.api.auth import get_current_user
from app.models.user import User
from app.models.video import Video
from app.models.like import Like
from app.models.history import WatchHistory
from app.schemas.user import UserResponse
from app.schemas.video import VideoResponse
from app.schemas.stats import AdminStatsResponse
from app.services.s3_service import s3_service

router = APIRouter(prefix="/api/users", tags=["Users"])

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Retrieve details of the currently authenticated user."""
    return current_user

@router.get("/me/videos", response_model=List[VideoResponse])
def get_my_videos(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retrieve all videos uploaded by the authenticated user."""
    videos = db.query(Video).filter(Video.uploader_id == current_user.id).order_by(Video.created_at.desc()).all()
    response_list = []
    for v in videos:
        thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
        playlist_url = s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
        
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
            uploader_username=current_user.username
        ))
    return response_list

@router.get("/me/likes", response_model=List[VideoResponse])
def get_my_liked_videos(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retrieve all videos liked by the authenticated user."""
    videos = db.query(Video).join(Like, Like.video_id == Video.id).filter(Like.user_id == current_user.id).order_by(Like.created_at.desc()).all()
    response_list = []
    for v in videos:
        thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
        playlist_url = s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
        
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

@router.get("/me/history", response_model=List[VideoResponse])
def get_my_watch_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retrieve the watch history log of the authenticated user."""
    history_records = db.query(WatchHistory).filter(WatchHistory.user_id == current_user.id).order_by(WatchHistory.watched_at.desc()).all()
    response_list = []
    seen_ids = set() # Avoid returning duplicates in the list view, just return unique videos recently watched
    
    for record in history_records:
        v = record.video
        if not v or v.id in seen_ids:
            continue
        seen_ids.add(v.id)
        
        thumb_url = s3_service.generate_presigned_download_url(v.thumbnail_key) if v.thumbnail_key else None
        playlist_url = s3_service.generate_presigned_download_url(f"videos/{v.id}/master.m3u8")
        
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

@router.get("/admin/stats", response_model=AdminStatsResponse)
def get_admin_stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retrieve platform statistics for administrators."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to platform administrators"
        )
    
    total_users = db.query(User).count()
    total_videos = db.query(Video).count()
    processing_videos = db.query(Video).filter(Video.status == "processing").count()
    failed_videos = db.query(Video).filter(Video.status == "failed").count()
    ready_videos = db.query(Video).filter(Video.status == "ready").count()
    
    return {
        "total_users": total_users,
        "total_videos": total_videos,
        "processing_videos": processing_videos,
        "failed_videos": failed_videos,
        "ready_videos": ready_videos
    }
