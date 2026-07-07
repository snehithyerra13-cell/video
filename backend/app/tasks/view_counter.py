from app.tasks.celery_app import celery_app
from app.core.config import settings
from app.core.logger import logger
from app.database.connection import SessionLocal
from app.models.video import Video
from app.core.redis_client import redis_client

@celery_app.task(name="app.tasks.view_counter.flush_views_task")
def flush_views_task():
    logger.info("Starting Redis views flush to PostgreSQL...")
    r = redis_client
    
    # Find all keys matching the view pattern
    try:
        keys = r.keys("video:*:views")
        if not keys:
            logger.info("No views to flush.")
            return True

        db = SessionLocal()
        flushed_count = 0
        
        for key in keys:
            # key is "video:{video_id}:views"
            parts = key.split(":")
            if len(parts) != 3:
                continue
            video_id = parts[1]
            
            # Get count and delete the key atomically using watch/multi if needed,
            # but for simple flush, we can get and delete
            val = r.get(key)
            if not val:
                continue
            
            views_increment = int(val)
            
            # Update video in DB
            video = db.query(Video).filter(Video.id == video_id).first()
            if video:
                video.views_count += views_increment
                # Delete the key in Redis after successfully committing DB or before
                r.delete(key)
                flushed_count += 1
                logger.info(f"Flushed {views_increment} views for video {video_id}")
        
        db.commit()
        db.close()
        logger.info(f"Successfully flushed views for {flushed_count} videos.")
    except Exception as e:
        logger.error(f"Error during Redis views flush: {e}")
        return False
    
    return True
