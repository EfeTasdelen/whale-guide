@echo off
rem Starts Flukeline, the whale-watching tour booking site, on http://127.0.0.1:5530
rem Run it beside start.bat (Deepwatch on http://localhost:5520), so Deepwatch's guide can ask it for tours.
rem The two sites use different host names (localhost and 127.0.0.1) so their saved AI keys stay apart.
cd /d "%~dp0"
echo Starting Flukeline on http://127.0.0.1:5530 ...
start "" http://127.0.0.1:5530
where python >nul 2>nul && (python tools\serve.py 5530 tours & goto :eof)
echo Python is needed to run the local server.
pause
