@echo off
cd /d "%~dp0"
set PY=python
where python >nul 2>&1 || set PY=py
%PY% -c "import requests, bs4" >nul 2>&1 || %PY% -m pip install -q requests beautifulsoup4
%PY% monitor_concursos.py
