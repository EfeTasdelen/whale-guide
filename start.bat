@echo off
rem Starts Deepwatch on http://localhost:5520 (double-click this file, or run start.bat in this folder)
rem With the backend installed (.venv), the site runs with its API, LLM proxy and GBIF cache.
rem Without it, a plain static server is used and everything still works except those three.
cd /d "%~dp0"
echo Starting Deepwatch on http://localhost:5520 ...
start "" http://localhost:5520
if exist ".venv\Scripts\python.exe" (
  echo Backend: API docs at http://localhost:5520/api/docs
  ".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 5520
  goto :eof
)
where python >nul 2>nul && (python tools\serve.py 5520 & goto :eof)
where npx >nul 2>nul && (npx --yes http-server -p 5520 -c-1 & goto :eof)
echo Python or Node.js is needed to run a local server. You can also just double-click index.html.
pause
