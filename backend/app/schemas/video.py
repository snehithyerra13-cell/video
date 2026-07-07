from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class VideoCreate(BaseModel):
    title: str
    description: Optional[str] = None
    raw_file_key: str

class VideoResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    raw_file_key: str
    status: str
    duration: int
    views_count: int
    thumbnail_url: Optional[str] = None
    playlist_url: Optional[str] = None # signed master playlist URL
    created_at: datetime
    uploader_id: int
    uploader_username: Optional[str] = None

    class Config:
        from_attributes = True

class VideoStatusResponse(BaseModel):
    status: str
    progress: int

class UploadUrlResponse(BaseModel):
    upload_url: str
    object_key: str
