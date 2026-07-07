from pydantic import BaseModel

class AdminStatsResponse(BaseModel):
    total_users: int
    total_videos: int
    processing_videos: int
    failed_videos: int
    ready_videos: int
