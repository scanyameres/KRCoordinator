@echo off
rem Double-click this file to start KRCoordinator on this computer.
rem It opens two windows (the API and the interface) and then the browser.
rem To stop everything, close the two windows. Double-clicking it again restarts.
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
rem To restart: just double-click this file again. It first stops a copy
rem that is still running (see "Clean up" below), then starts fresh.

rem Work from the folder this file is in, wherever it was started from.
cd /d "%~dp0"

rem Clean up: stop a copy of the app that is still running from THIS folder
rem (an earlier start, or one a coding assistant left in the background).
rem Otherwise Vite refuses to start ("Found another Vite dev process").
rem The script only touches the app's own programs; see its comments.
rem Never close windows by their title here: the browser tab is also called
rem "KRCoordinator", and that once closed the browser and broke Windows.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-running-app.ps1"

rem The API (Python). "cmd /k" keeps the window open so errors stay readable.
start "KRCoordinator API" cmd /k "cd backend && uv run uvicorn app.api:app --reload"

rem The interface (Node.js).
start "KRCoordinator interface" cmd /k "cd frontend && npm run dev"

rem Give both a few seconds to start, then open the page.
timeout /t 6 /nobreak >nul

rem Chrome in a NEW window (easy to find) if it is installed, otherwise the
rem default browser. This only opens a window; it never closes one.
start "" chrome --new-window "http://localhost:5173" || start "" "http://localhost:5173"
