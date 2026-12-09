@echo off
rem Double-click this file to start KRCoordinator on this computer.
rem It opens two windows (the API and the interface) and then the browser.
rem To stop everything, close the two windows.

rem Work from the folder this file is in, wherever it was started from.
cd /d "%~dp0"

rem The API (Python). "cmd /k" keeps the window open so errors stay readable.
start "KRCoordinator API" cmd /k "cd backend && uv run uvicorn app.api:app --reload"

rem The interface (Node.js).
start "KRCoordinator interface" cmd /k "cd frontend && npm run dev"

rem Give both a few seconds to start, then open the page.
timeout /t 6 /nobreak >nul

rem Chrome if it is installed, otherwise the default browser.
start "" chrome "http://localhost:5173" || start "" "http://localhost:5173"
