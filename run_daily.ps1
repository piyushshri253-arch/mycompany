$ProjectDir = "C:\Users\MORENA\.gemini\antigravity\scratch\social-media-agent-force"
Set-Location $ProjectDir
$LogFile = Join-Path $ProjectDir "output\daily.log"

"=== Daily Algo Planner: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" | Out-File -FilePath $LogFile -Append -Encoding utf8

# Algo Strategist checks @piyushshri253 & syncs exact slot times in Windows Task Scheduler
& ".\.venv\Scripts\python.exe" -m src.cli algo-plan 2>&1 | Out-File -FilePath $LogFile -Append -Encoding utf8
