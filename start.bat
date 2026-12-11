@echo off
rem Double-click this file to start KRCoordinator on this computer.
rem It opens two windows (the API and the interface) and then the browser.
rem To stop everything, close the two windows.
rem
rem When do I need to restart? Usually never: both windows reload changes.
rem   What changed                               What to do
rem   ----------------------------------------   ------------------------------
rem   frontend/src (.jsx, styles.css, images)    nothing (press F5 if it looks off)
rem   backend Python files (.py)                 nothing (API window shows "Reloading")
rem   backend/knowledge/*.md                     nothing (read fresh on every use)
rem   settings or prompts on the admin page      nothing (used straight away)
rem   .env (API keys, settings)                  restart the API window
rem   new Python package (uv add, pyproject)     restart the API window
rem   new Node package (npm install)             restart the interface window
rem   frontend/vite.config.js                    usually nothing; else restart interface
rem To restart: close the window(s), then double-click this file again.
rem
rem Error "Found another Vite dev process ... (PID nnnn)": an old interface is
rem still running, often started in the background by a coding assistant.
rem Stop it in PowerShell with:  Stop-Process -Id nnnn   then start again.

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
