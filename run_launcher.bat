@echo off
wsl -u root service postgresql start >nul 2>&1
timeout /t 2 /nobreak >nul
cd /d "C:\Projects\ableton_plugin_launcher\src"
start "" pythonw main.py