@echo off
cd /d "%~dp0"
if exist "%~dp0LOCAL_SETUP.cmd" call "%~dp0LOCAL_SETUP.cmd"
python app.py
