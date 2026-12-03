@echo off
cd /d "C:\Users\MORENA\.gemini\antigravity\scratch\social-media-agent-force"
start "" "http://127.0.0.1:8765"
.\.venv\Scripts\python.exe -m src.cli ui --port 8765
