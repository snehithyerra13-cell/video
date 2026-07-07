# StreamForge Local Environment Setup Script

Write-Host "=============================================" -ForegroundColor Magenta
Write-Host "      StreamForge Setup Helper Script" -ForegroundColor Blue
Write-Host "=============================================" -ForegroundColor Magenta

# Check if Python is installed
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Detected Python: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Error "Python is not installed or not in PATH. Please install Python 3.9+."
    exit 1
}

# Navigate to backend directory
Write-Host "`nStep 1: Navigating to backend directory..." -ForegroundColor Yellow
cd backend

# Create Virtual Environment if not exists
if (-not (Test-Path "venv")) {
    Write-Host "Step 2: Creating python virtual environment (venv)..." -ForegroundColor Yellow
    python -m venv venv
    Write-Host "Virtual environment created successfully." -ForegroundColor Green
} else {
    Write-Host "Step 2: Virtual environment already exists. Skipping creation." -ForegroundColor Green
}

# Activate and Install Requirements
Write-Host "`nStep 3: Installing Python dependencies..." -ForegroundColor Yellow
& ".\venv\Scripts\pip.exe" install -r requirements.txt
Write-Host "Dependencies installed successfully!" -ForegroundColor Green

Write-Host "`n=============================================" -ForegroundColor Magenta
Write-Host "                  SUCCESS" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Magenta
Write-Host "Environment is ready! To start the services, run the following commands:"
Write-Host "`n1. Run the FastAPI Web Server (Terminal 1):" -ForegroundColor Cyan
Write-Host "   cd backend"
Write-Host "   .\\venv\\Scripts\\Activate.ps1"
Write-Host "   uvicorn app.main:app --reload --port 8000"

Write-Host "`n2. Run the Celery Transcoding Worker (Terminal 2):" -ForegroundColor Cyan
Write-Host "   cd backend"
Write-Host "   .\\venv\\Scripts\\Activate.ps1"
Write-Host "   celery -A app.tasks.celery_app worker --loglevel=info -P solo"

Write-Host "`n3. Run the Celery Beat scheduler (Terminal 3):" -ForegroundColor Cyan
Write-Host "   cd backend"
Write-Host "   .\\venv\\Scripts\\Activate.ps1"
Write-Host "   celery -A app.tasks.celery_app beat --loglevel=info"
Write-Host "=============================================" -ForegroundColor Magenta
