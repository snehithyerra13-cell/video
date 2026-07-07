import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load env file
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
load_dotenv(env_path)

class Settings(BaseSettings):
    PORT: int = 8000
    SECRET_KEY: str = "super_secret_jwt_signing_key_change_me_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/streamforge"
    REDIS_URL: str = "redis://localhost:6379/0"

    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "streamforge"
    S3_REGION_NAME: str = "us-east-1"

    class Config:
        case_sensitive = True

settings = Settings()
