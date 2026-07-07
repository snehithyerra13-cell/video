import os
import urllib.request
from app.database.connection import SessionLocal, Base, engine
from app.core.security import get_password_hash
from app.models.user import User
from app.models.video import Video
from app.core.logger import logger

def seed():
    print("--- StreamForge Database Seeder ---")
    
    # 1. Initialize tables if they don't exist
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    # 2. Define folders
    uploads_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads"))
    thumbnails_dir = os.path.join(uploads_dir, "thumbnails")
    videos_dir = os.path.join(uploads_dir, "videos")
    
    os.makedirs(thumbnails_dir, exist_ok=True)
    os.makedirs(videos_dir, exist_ok=True)
    
    try:
        # 3. Create Demo Creator User
        creator = db.query(User).filter(User.username == "demo_creator").first()
        if not creator:
            creator = User(
                username="demo_creator",
                email="creator@streamforge.com",
                hashed_password=get_password_hash("password123"),
                is_admin=True
            )
            db.add(creator)
            db.commit()
            db.refresh(creator)
            print("Created demo user: demo_creator / password123")
        else:
            print("Demo user demo_creator already exists.")

        # 4. Define Demo Videos
        demo_videos = [
            {
                "id": "bbb-demo",
                "title": "9X Jalwa Bollywood Retro",
                "description": "9X Jalwa is a popular Indian music channel dedicated to classic Bollywood retro hits from the 90s and 2000s.",
                "duration": 0,
                "hls_url": "https://b.jsrdn.com/strm/channels/9xjalwa/master.m3u8",
                "thumbnail_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=600&q=80"
            },
            {
                "id": "tos-demo",
                "title": "9XM Bollywood Hits",
                "description": "9XM is India's leading Bollywood music channel, broadcasting the latest and greatest Hindi hit songs 24/7.",
                "duration": 0,
                "hls_url": "https://9xjio.wiseplayout.com/9XM/master.m3u8",
                "thumbnail_url": "https://images.unsplash.com/photo-1470225620780-dba8ba36b745?w=600&q=80"
            },
            {
                "id": "sintel-demo",
                "title": "7S Music Hits",
                "description": "7S Music is a prominent Indian regional music channel serving popular hits, Punjabi tunes, and dance numbers.",
                "duration": 0,
                "hls_url": "https://mumt03.tangotv.in/Dsly5z3H7SMUSIC/index.m3u8",
                "thumbnail_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=600&q=80"
            },
            {
                "id": "ed-demo",
                "title": "4TV News India",
                "description": "4TV News is a popular Indian regional news network delivering 24/7 news bulletins, current affairs, and local reports.",
                "duration": 0,
                "hls_url": "https://cdn-4.pishow.tv/live/1007/master.m3u8",
                "thumbnail_url": "https://images.unsplash.com/photo-1585829365295-ab7cd400c167?w=600&q=80"
            }
        ]

        # 5. Populate Database and filesystem structures
        for item in demo_videos:
            vid = db.query(Video).filter(Video.id == item["id"]).first()
            if vid:
                db.delete(vid)
                db.commit()
                
            # 5a. Create local HLS master playlist redirect file
            v_folder = os.path.join(videos_dir, item["id"])
            os.makedirs(v_folder, exist_ok=True)
            
            master_playlist_content = (
                "#EXTM3U\n"
                "#EXT-X-VERSION:3\n"
                f"#EXT-X-STREAM-INF:BANDWIDTH=1500000\n"
                f"{item['hls_url']}\n"
            )
            
            with open(os.path.join(v_folder, "master.m3u8"), "w") as f:
                f.write(master_playlist_content)
            
            # 5b. Download Thumbnail
            thumb_name = f"{item['id']}.jpg"
            thumb_path = os.path.join(thumbnails_dir, thumb_name)
            try:
                print(f"Downloading thumbnail for {item['title']}...")
                urllib.request.urlretrieve(item["thumbnail_url"], thumb_path)
            except Exception as e:
                print(f"Could not download thumbnail for {item['id']}: {e}")
            
            # 5c. Create Database record
            vid = Video(
                id=item["id"],
                title=item["title"],
                description=item["description"],
                raw_file_key=f"raw/{item['id']}_dummy.mp4",
                status="ready",
                duration=item["duration"],
                thumbnail_key=f"thumbnails/{thumb_name}",
                uploader_id=creator.id,
                views_count=0
            )
            db.add(vid)
            db.commit()
            print(f"Successfully seeded: {item['title']}")
                
        print("\nSeeding completed successfully! Refresh your browser to view the videos.")

    except Exception as e:
        print(f"Seeding failed: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed()
