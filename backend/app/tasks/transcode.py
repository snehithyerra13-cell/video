import os
import subprocess
import tempfile
from app.tasks.celery_app import celery_app
from app.core.config import settings
from app.core.logger import logger
from app.database.connection import SessionLocal
from app.models.video import Video
from app.services.s3_service import s3_service
from app.core.redis_client import redis_client

def update_progress(video_id: str, progress: int):
    try:
        redis_client.set(f"video:{video_id}:progress", progress)
        logger.info(f"Video {video_id} transcoding progress: {progress}%")
    except Exception as e:
        logger.error(f"Error updating progress in Redis: {e}")

@celery_app.task(name="app.tasks.transcode.transcode_video")
def transcode_video(video_id: str):
    logger.info(f"Starting transcoding for video: {video_id}")
    db = SessionLocal()
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        logger.error(f"Video {video_id} not found in database.")
        db.close()
        return False

    # Update status to processing
    video.status = "processing"
    db.commit()
    update_progress(video_id, 5)

    try:
        # Create a temp directory
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_video_path = os.path.join(temp_dir, "raw_video.mp4")
            
            # Step 1: Download raw file from S3 (10%)
            update_progress(video_id, 10)
            s3_service.download_file(video.raw_file_key, raw_video_path)
            
            # Get video duration using ffprobe
            duration = 0
            try:
                probe_cmd = [
                    "ffprobe", "-v", "error", "-show_entries",
                    "format=duration", "-of", "default=noprint_wrappers=1:nokey=1",
                    raw_video_path
                ]
                output = subprocess.check_output(probe_cmd).decode("utf-8").strip()
                duration = int(float(output))
                logger.info(f"Video {video_id} duration detected: {duration}s")
            except Exception as e:
                logger.error(f"Failed to probe video duration: {e}")

            # Step 2: Create resolution directories
            res_dirs = {
                "360": os.path.join(temp_dir, "360"),
                "720": os.path.join(temp_dir, "720"),
                "1080": os.path.join(temp_dir, "1080")
            }
            for d in res_dirs.values():
                os.makedirs(d, exist_ok=True)

            # Step 3: Transcode to 360p (30%)
            logger.info("Transcoding 360p HLS...")
            cmd_360 = [
                "ffmpeg", "-y", "-i", raw_video_path,
                "-vf", "scale=-2:360", "-c:a", "aac", "-ar", "48000", "-c:v", "libx264",
                "-profile:v", "main", "-crf", "20", "-sc_threshold", "0", "-g", "48",
                "-keyint_min", "48", "-hls_time", "4", "-hls_playlist_type", "vod",
                "-b:v", "800k", "-maxrate", "850k", "-bufsize", "1200k",
                "-hls_segment_filename", os.path.join(res_dirs["360"], "360p_%03d.ts"),
                os.path.join(res_dirs["360"], "360p.m3u8")
            ]
            subprocess.run(cmd_360, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            update_progress(video_id, 35)

            # Step 4: Transcode to 720p (60%)
            logger.info("Transcoding 720p HLS...")
            cmd_720 = [
                "ffmpeg", "-y", "-i", raw_video_path,
                "-vf", "scale=-2:720", "-c:a", "aac", "-ar", "48000", "-c:v", "libx264",
                "-profile:v", "main", "-crf", "20", "-sc_threshold", "0", "-g", "48",
                "-keyint_min", "48", "-hls_time", "4", "-hls_playlist_type", "vod",
                "-b:v", "2500k", "-maxrate", "2800k", "-bufsize", "3700k",
                "-hls_segment_filename", os.path.join(res_dirs["720"], "720p_%03d.ts"),
                os.path.join(res_dirs["720"], "720p.m3u8")
            ]
            subprocess.run(cmd_720, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            update_progress(video_id, 65)

            # Step 5: Transcode to 1080p (80%)
            logger.info("Transcoding 1080p HLS...")
            cmd_1080 = [
                "ffmpeg", "-y", "-i", raw_video_path,
                "-vf", "scale=-2:1080", "-c:a", "aac", "-ar", "48000", "-c:v", "libx264",
                "-profile:v", "main", "-crf", "20", "-sc_threshold", "0", "-g", "48",
                "-keyint_min", "48", "-hls_time", "4", "-hls_playlist_type", "vod",
                "-b:v", "5000k", "-maxrate", "5300k", "-bufsize", "7500k",
                "-hls_segment_filename", os.path.join(res_dirs["1080"], "1080p_%03d.ts"),
                os.path.join(res_dirs["1080"], "1080p.m3u8")
            ]
            subprocess.run(cmd_1080, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            update_progress(video_id, 80)

            # Step 6: Create thumbnail (90%)
            logger.info("Generating thumbnail...")
            thumbnail_path = os.path.join(temp_dir, "thumbnail.jpg")
            cmd_thumb = [
                "ffmpeg", "-y", "-i", raw_video_path,
                "-ss", "00:00:01", "-vframes", "1", thumbnail_path
            ]
            subprocess.run(cmd_thumb, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            update_progress(video_id, 90)

            # Step 7: Upload everything to S3
            logger.info("Uploading HLS streams and thumbnail to S3...")
            
            # Upload 360p segments
            for f in os.listdir(res_dirs["360"]):
                local_f = os.path.join(res_dirs["360"], f)
                ext = os.path.splitext(f)[1]
                content_type = "application/x-mpegURL" if ext == ".m3u8" else "video/MP2T"
                s3_service.upload_file(local_f, f"videos/{video_id}/360/{f}", content_type)

            # Upload 720p segments
            for f in os.listdir(res_dirs["720"]):
                local_f = os.path.join(res_dirs["720"], f)
                ext = os.path.splitext(f)[1]
                content_type = "application/x-mpegURL" if ext == ".m3u8" else "video/MP2T"
                s3_service.upload_file(local_f, f"videos/{video_id}/720/{f}", content_type)

            # Upload 1080p segments
            for f in os.listdir(res_dirs["1080"]):
                local_f = os.path.join(res_dirs["1080"], f)
                ext = os.path.splitext(f)[1]
                content_type = "application/x-mpegURL" if ext == ".m3u8" else "video/MP2T"
                s3_service.upload_file(local_f, f"videos/{video_id}/1080/{f}", content_type)

            # Upload thumbnail
            thumbnail_key = f"thumbnails/{video_id}.jpg"
            s3_service.upload_file(thumbnail_path, thumbnail_key, "image/jpeg")

            # Create Master Playlist file
            master_playlist_content = (
                "#EXTM3U\n"
                "#EXT-X-VERSION:3\n"
                "#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360\n"
                "360/360p.m3u8\n"
                "#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720\n"
                "720/720p.m3u8\n"
                "#EXT-X-STREAM-INF:BANDWIDTH=5000000,RESOLUTION=1920x1080\n"
                "1080/1080p.m3u8\n"
            )
            master_path = os.path.join(temp_dir, "master.m3u8")
            with open(master_path, "w") as f:
                f.write(master_playlist_content)
            
            s3_service.upload_file(master_path, f"videos/{video_id}/master.m3u8", "application/x-mpegURL")
            
            # Final DB updates
            video.status = "ready"
            video.duration = duration
            video.thumbnail_key = thumbnail_key
            db.commit()
            
            update_progress(video_id, 100)
            logger.info(f"Video {video_id} transcoding completed successfully.")

    except Exception as e:
        logger.error(f"Error transcoding video {video_id}: {e}")
        try:
            # Re-fetch video inside session in case it was closed/reset
            video = db.query(Video).filter(Video.id == video_id).first()
            if video:
                video.status = "failed"
                db.commit()
            update_progress(video_id, 0)
        except Exception as db_err:
            logger.error(f"Failed to update video status to failed in database: {db_err}")
    finally:
        db.close()
    return True
