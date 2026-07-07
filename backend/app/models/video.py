from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database.connection import Base

class Video(Base):
    __tablename__ = "videos"

    id = Column(String, primary_key=True, index=True) # UUID or standard custom unique ID
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    raw_file_key = Column(String, nullable=False)
    status = Column(String, default="pending", index=True) # pending, processing, ready, failed
    duration = Column(Integer, default=0) # duration in seconds
    views_count = Column(Integer, default=0)
    thumbnail_key = Column(String, nullable=True)
    uploader_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    uploader = relationship("User", back_populates="videos")
    comments = relationship("Comment", back_populates="video", cascade="all, delete-orphan")
    likes = relationship("Like", back_populates="video", cascade="all, delete-orphan")
    watch_history = relationship("WatchHistory", back_populates="video", cascade="all, delete-orphan")
