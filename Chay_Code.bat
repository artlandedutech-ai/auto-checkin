@echo off
chcp 65001 >nul
cd /d "%~dp0"
python "master_run.py"
pause
