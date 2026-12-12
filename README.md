# FridgeChef — Project B (HTML5 / CSS3 / JS + Python FastAPI + PostgreSQL 19)

Standalone PostgreSQL-first web application implementation of FridgeChef.

## Structure
- `backend/` — Python 3.15 FastAPI REST API + SQLAlchemy 2.0 + `psycopg` 3 + explicit PostgreSQL DDL (`sql/schema.sql` with triggers and views)
- `frontend/` — Pure HTML5 + CSS3 + modular ES6 JavaScript client served directly by FastAPI at `/`
- `setup_db.ps1` — One-command PostgreSQL 19 database creation, DDL execution, and seeding
- `SRS FridgeChef.docx`, `Product Backlog FridgeChef.xlsx`, `Sprint backlog FridgeChef 1.xlsx` — Project documentation

## Quick Start

### 1. Initialize PostgreSQL 19 Database & Seed Data
Run in PowerShell from `b/`:
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_db.ps1
```
Demo login created by `seed.py`:
- **Email:** `demo@fridgechef.com`
- **Password:** `Demo1234!`

### 2. Run Full-Stack App (`http://localhost:8000` & Swagger `/docs`)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

## Verification Commands
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
