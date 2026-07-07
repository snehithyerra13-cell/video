from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from app.core.config import settings
from app.core.logger import logger

# Create engine for database connection (PostgreSQL with SQLite fallback)
try:
    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20
    )
    # Perform a quick connection test to check if PostgreSQL is available
    with engine.connect() as conn:
        pass
    logger.info("Database connection to PostgreSQL established.")
except Exception as e:
    logger.warning(
        f"Could not connect to PostgreSQL at {settings.DATABASE_URL}: {e}. "
        "Falling back to a local SQLite database (streamforge.db)."
    )
    # Fallback to local SQLite database file
    engine = create_engine(
        "sqlite:///./streamforge.db",
        connect_args={"check_same_thread": False}
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

