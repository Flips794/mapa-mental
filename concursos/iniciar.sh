#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -c "import requests, bs4" 2>/dev/null || python3 -m pip install --user requests beautifulsoup4
python3 monitor_concursos.py
