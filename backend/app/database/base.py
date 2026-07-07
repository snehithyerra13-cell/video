# Import all the models so that Base has them before Alembic imports it
from app.database.connection import Base
from app.models.user import User
from app.models.video import Video
from app.models.comment import Comment
from app.models.like import Like
from app.models.history import WatchHistory
