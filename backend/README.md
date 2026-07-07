# StreamForge Backend API & Background Jobs 🚀

StreamForge is a production-ready, high-performance video streaming platform featuring JWT authentication, direct-to-S3 video uploads with presigned URLs, asynchronous Celery HLS transcoding pipelines (using FFmpeg), Redis-based view counters, and hot video trending engines.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    Client[Client Browser / Vanilla JS]
    FastAPI[FastAPI Web Server]
    PostgreSQL[(PostgreSQL Database)]
    Redis[(Redis Cache & Message Broker)]
    Celery[Celery Transcoding Worker]
    MinIO[(MinIO / S3 Object Store)]
    FFmpeg[Local FFmpeg Engine]

    Client -->|1. Authenticate / Request Upload URL| FastAPI
    FastAPI -->|2. Return Presigned URL| Client
    Client -->|3. Upload Raw MP4 File| MinIO
    Client -->|4. Confirm Upload Metadata| FastAPI
    FastAPI -->|5. Insert Video (status=pending)| PostgreSQL
    FastAPI -->|6. Trigger Transcode Task| Redis
    Redis -->|7. Consume Task| Celery
    Celery -->|8. Download Raw Video| MinIO
    Celery -->|9. Transcode HLS & Thumbnails| FFmpeg
    Celery -->|10. Upload HLS streams & master.m3u8| MinIO
    Celery -->|11. Update Status (ready) & Progress| PostgreSQL
    Celery -->|12. Set Progress to 100%| Redis
    
    Client -->|13. Stream Playlist master.m3u8| MinIO
    Client -->|14. Track watch event (POST /watch)| FastAPI
    FastAPI -->|15. INCR views & trending| Redis
    Celery ---|16. Flush Redis views hourly| PostgreSQL
```

---

## 🛠️ Tech Stack & Key Concepts

- **Framework**: FastAPI (Python)
- **Database**: PostgreSQL (relational storage via SQLAlchemy ORM)
- **Caching & Broker**: Redis (message queue, live progress percentage, views tracker, trending sorted sets)
- **Worker Pipeline**: Celery (handles cpu-bound transcoding operations in the background)
- **Transcoding Utility**: FFmpeg (converts raw clips into HLS playlists: 360p, 720p, 1080p + master playlist + thumbnails)
- **Object Storage**: MinIO (AWS S3-compatible local bucket system)

---

## 🚀 Setup & Execution Guide (Local & Non-Docker)

Ensure you have Python 3.9+ and the following system tools installed locally:
- **PostgreSQL** (running on port `5432` with a database named `streamforge`)
- **Redis** (running on port `6379`)
- **MinIO** (running on port `9000` with bucket `streamforge` configured)
- **FFmpeg** (available in your command terminal's `PATH`)

---

### Step 1: Install Dependencies
Create a Python virtual environment and install packages:
```bash
# From the backend directory
python -m venv venv
.\venv\Scripts\activate   # Windows PowerShell
source venv/bin/activate  # macOS / Linux

pip install -r requirements.txt
```

### Step 2: Configure Environment Variables
Copy `.env.example` to `.env` and adjust credentials:
```bash
copy .env.example .env
```

### Step 3: Run Database Migrations
On startup, FastAPI automatically runs `Base.metadata.create_all(bind=engine)` which sets up the tables if they don't exist.
However, for production schemas, configure Alembic:
```bash
alembic init alembic
# Configure sqlalchemy.url in alembic.ini or env.py to read settings.DATABASE_URL
```

### Step 4: Launch Celery Worker & Beat scheduler
Start the background transcoding worker:
```bash
# For Windows (use solo pool to prevent thread locks)
celery -A app.tasks.celery_app worker --loglevel=info -P solo

# For macOS / Linux
celery -A app.tasks.celery_app worker --loglevel=info
```

In a separate terminal (with virtual environment active), start the Celery Beat scheduler to flush views:
```bash
celery -A app.tasks.celery_app beat --loglevel=info
```

### Step 5: Start FastAPI Server
Start the development server:
```bash
uvicorn app.main:app --reload --port 8000
```
FastAPI will serve the API endpoints and mount the **StreamForge static frontend** files from `../frontend`.

Visit `http://localhost:8000` in your web browser to open the application!

---

## 🧪 Running Automated Tests

Run integration and unit tests using Pytest. Tests run with an in-memory SQLite configuration and mock external services, requiring no local setups:
```bash
pytest app/tests/
```
