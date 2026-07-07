from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional
from app.models.video import Video
from app.models.user import User
from app.core.config import settings
from app.services.s3_service import s3_service
from app.core.logger import logger
from app.core.redis_client import redis_client

class VideoService:
    def __init__(self):
        self.redis_client = redis_client
        self.trending_key = "trending_videos"

    def get_videos(self, db: Session, search: Optional[str] = None, limit: int = 20, offset: int = 0) -> List[Video]:
        query = db.query(Video).filter(Video.status == "ready")
        if search:
            query = query.filter(Video.title.ilike(f"%{search}%"))
        return query.order_by(Video.created_at.desc()).offset(offset).limit(limit).all()

    def record_watch(self, db: Session, video_id: str, user_id: Optional[int] = None):
        """Increments view counts in Redis and increments the trending sorted set."""
        try:
            # Increment views for the periodic flush task
            self.redis_client.incr(f"video:{video_id}:views")
            
            # Increment score in the trending sorted set
            self.redis_client.zincrby(self.trending_key, 1.0, video_id)
            
            # Add to user watch history if logged in
            if user_id:
                from app.models.history import WatchHistory
                history = WatchHistory(user_id=user_id, video_id=video_id)
                db.add(history)
                db.commit()
        except Exception as e:
            logger.error(f"Error recording watch in Redis/DB: {e}")

    def get_trending_videos(self, db: Session, limit: int = 10) -> List[Video]:
        """Gets trending videos using Redis Sorted Set. Falls back to views count in DB if empty."""
        try:
            # Get top video IDs from Redis
            video_ids = self.redis_client.zrevrange(self.trending_key, 0, limit - 1)
            
            if video_ids:
                # Fetch videos from DB keeping the Redis order
                videos = db.query(Video).filter(Video.id.in_(video_ids), Video.status == "ready").all()
                # Sort them in the exact order returned by Redis
                video_map = {v.id: v for v in videos}
                sorted_videos = [video_map[vid] for vid in video_ids if vid in video_map]
                return sorted_videos
        except Exception as e:
            logger.error(f"Error fetching trending from Redis, falling back to database: {e}")

        # Fallback to DB views_count ordering
        return db.query(Video).filter(Video.status == "ready").order_by(Video.views_count.desc()).limit(limit).all()

    def delete_video(self, db: Session, video_id: str, user_id: int) -> bool:
        video = db.query(Video).filter(Video.id == video_id).first()
        if not video:
            return False
            
        # Check permissions: Uploader or Admin
        uploader = db.query(User).filter(User.id == user_id).first()
        is_admin = uploader.is_admin if uploader else False
        
        if video.uploader_id != user_id and not is_admin:
            raise PermissionError("Only the uploader or an admin can delete this video.")

        # 1. Delete from S3/MinIO
        # Delete raw file
        s3_service.delete_file(video.raw_file_key)
        # Delete HLS playlists directory prefix
        s3_service.delete_directory(f"videos/{video_id}/")
        # Delete thumbnail
        if video.thumbnail_key:
            s3_service.delete_file(video.thumbnail_key)

        # 2. Delete Redis keys
        try:
            self.redis_client.delete(f"video:{video_id}:progress")
            self.redis_client.delete(f"video:{video_id}:views")
            self.redis_client.zrem(self.trending_key, video_id)
        except Exception as e:
            logger.error(f"Error deleting Redis cache keys for video {video_id}: {e}")

        # 3. Delete from DB (foreign key relationships comment/likes/history will cascade delete)
        db.delete(video)
        db.commit()
        return True

video_service = VideoService()
