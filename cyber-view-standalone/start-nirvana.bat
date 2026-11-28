@echo off
rem Starts Zabbix (WSL docker), gnmic/Prometheus (WSL) and Nirvana 8091 + 8093 (Zabbix only). Stop with Ctrl+C.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install it from https://www.python.org/ & pause & exit /b 1)
python -c "import fastapi, uvicorn, yaml" 2>nul || python -m pip install -r requirements.txt
python start_nirvana_pair.py %*
pause
