@echo off
set GO_PORT=43230
cd /d "%~dp0www_sys"
start "" http://127.0.0.1:43230/
python server.py
if errorlevel 1 pause
