@echo off
rem Starts Nirvana from the command line in the mode you choose (no browser screen): 1 native (8091) / 2 Zabbix add-on (8093) / 3 both. Stop with Ctrl+C.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install it from https://www.python.org/ & pause & exit /b 1)
python -c "import fastapi, uvicorn, yaml" 2>nul || python -m pip install -r requirements.txt
python start_nirvana.py %*
pause
