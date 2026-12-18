@echo off
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%EngagePilot-AI\agent-service\.venv\Scripts\python.exe" (
  echo Run SETUP_WINDOWS.ps1 first to install the Python environments.
  pause
  exit /b 1
)
if not exist "%ROOT%ecommerce-web\backend\.venv\Scripts\python.exe" (
  echo Run SETUP_WINDOWS.ps1 first to install Django.
  pause
  exit /b 1
)
start "EngagePilot AI Agent API 8000" cmd /k "cd /d ""%ROOT%EngagePilot-AI\agent-service"" && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "NexaMart Django 8001" cmd /k "cd /d ""%ROOT%ecommerce-web\backend"" && .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001"
start "NexaMart Storefront 5173" cmd /k "cd /d ""%ROOT%ecommerce-web\frontend"" && npm run dev -- --host 127.0.0.1 --port 5173"
start "EngagePilot Dashboard 5174" cmd /k "cd /d ""%ROOT%EngagePilot-AI\owner-dashboard"" && npm run dev -- --host 127.0.0.1 --port 5174"
echo Open http://127.0.0.1:5173 for NexaMart
 echo Open http://127.0.0.1:5174 for EngagePilot Dashboard
 echo FastAPI http://127.0.0.1:8000/docs
 echo Django  http://127.0.0.1:8001/api/integrations/engagepilot/health/
echo To stop, close all four windows.
