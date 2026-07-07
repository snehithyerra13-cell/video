import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import redis
from unittest.mock import patch, MagicMock

from app.main import app
from app.database.connection import Base, get_db

# Set up test database (In-memory SQLite)
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create test tables
Base.metadata.create_all(bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    # Clean database before each test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

# Mock Celery delay & Redis & S3
@pytest.fixture(autouse=True)
def mock_external_services():
    with patch("app.tasks.transcode.transcode_video.delay") as mock_celery, \
         patch("app.api.videos.redis_client") as mock_redis, \
         patch("app.api.videos.s3_service") as mock_s3:
        
        mock_redis.get.return_value = "50"
        mock_s3.generate_presigned_upload_url.return_value = "http://mock-upload-url.com"
        mock_s3.generate_presigned_download_url.return_value = "http://mock-download-url.com"
        
        yield mock_celery, mock_redis, mock_s3

def test_auth_flow():
    # 1. Signup
    signup_data = {
        "username": "testuser",
        "email": "testuser@example.com",
        "password": "testpassword"
    }
    response = client.post("/api/auth/signup", json=signup_data)
    assert response.status_code == 201
    assert response.json()["username"] == "testuser"
    assert response.json()["email"] == "testuser@example.com"
    assert "id" in response.json()

    # 2. Login
    login_data = {
        "username": "testuser",
        "password": "testpassword"
    }
    response = client.post("/api/auth/login", json=login_data)
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"

def test_upload_url_and_video_creation():
    # Signup & login to get token
    client.post("/api/auth/signup", json={"username": "uploader", "email": "uploader@example.com", "password": "password123"})
    login_res = client.post("/api/auth/login", json={"username": "uploader", "password": "password123"})
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Request presigned URL
    res = client.post("/api/videos/upload-url", json={"filename": "test.mp4", "content_type": "video/mp4"}, headers=headers)
    assert res.status_code == 200
    assert "upload_url" in res.json()
    assert "object_key" in res.json()
    object_key = res.json()["object_key"]

    # 2. Create video metadata record
    video_data = {
        "title": "My Test Video",
        "description": "This is a test video description",
        "raw_file_key": object_key
    }
    res = client.post("/api/videos", json=video_data, headers=headers)
    assert res.status_code == 201
    video_id = res.json()["id"]
    assert res.json()["title"] == "My Test Video"
    assert res.json()["status"] == "pending"

    # 3. Check status
    res = client.get(f"/api/videos/{video_id}/status")
    assert res.status_code == 200
    assert res.json()["status"] == "pending"
    assert res.json()["progress"] == 50 # Mocked value from redis fixture

def test_likes_and_comments():
    # Users setup
    client.post("/api/auth/signup", json={"username": "user1", "email": "user1@example.com", "password": "password123"})
    login1 = client.post("/api/auth/login", json={"username": "user1", "password": "password123"})
    token1 = login1.json()["access_token"]
    headers1 = {"Authorization": f"Bearer {token1}"}

    client.post("/api/auth/signup", json={"username": "user2", "email": "user2@example.com", "password": "password123"})
    login2 = client.post("/api/auth/login", json={"username": "user2", "password": "password123"})
    token2 = login2.json()["access_token"]
    headers2 = {"Authorization": f"Bearer {token2}"}

    # Create video using user1
    v_res = client.post("/api/videos", json={"title": "Vid", "description": "Desc", "raw_file_key": "raw/123_vid.mp4"}, headers=headers1)
    video_id = v_res.json()["id"]

    # Let's mock the video as ready in DB for likes/comments test
    # (In SQLite we can do a mock patch or update directly by querying the session)
    db = TestingSessionLocal()
    from app.models.video import Video
    v_db = db.query(Video).filter(Video.id == video_id).first()
    v_db.status = "ready"
    db.commit()
    db.close()

    # 1. Like Video (User2 likes User1's video)
    res = client.post(f"/api/videos/{video_id}/like", headers=headers2)
    assert res.status_code == 200
    assert res.json()["message"] == "Video liked successfully"

    # 2. Duplicate Like check
    res = client.post(f"/api/videos/{video_id}/like", headers=headers2)
    assert res.status_code == 200
    assert res.json()["message"] == "Video already liked"

    # 3. Post Comment
    res = client.post(f"/api/videos/{video_id}/comments", json={"content": "Awesome video!"}, headers=headers2)
    assert res.status_code == 200
    assert res.json()["content"] == "Awesome video!"
    assert res.json()["username"] == "user2"

    # 4. Get Comments
    res = client.get(f"/api/videos/{video_id}/comments")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["content"] == "Awesome video!"

    # 5. Unlike Video
    res = client.delete(f"/api/videos/{video_id}/like", headers=headers2)
    assert res.status_code == 200
    assert res.json()["message"] == "Video unliked successfully"
