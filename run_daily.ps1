# Daily 100% Autonomous Script for Windows Task Scheduler
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

# 1. Auto-Research + Auto-Script + Auto-Render MP4 + Auto-Approve (no manual wait)
& ".\.venv\Scripts\python.exe" -m src.cli run --count 1 --with-mp4 --auto

# 2. Scan @piyushshri253 comments & auto-reply to client leads
& ".\.venv\Scripts\python.exe" -m src.cli auto-reply --live

# 3. Print daily status
& ".\.venv\Scripts\python.exe" -m src.cli status
