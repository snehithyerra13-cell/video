from pydantic import BaseModel
from datetime import datetime

class CommentCreate(BaseModel):
    content: str

class CommentResponse(BaseModel):
    id: int
    content: str
    video_id: str
    user_id: int
    username: str
    created_at: datetime

    class Config:
        from_attributes = True
