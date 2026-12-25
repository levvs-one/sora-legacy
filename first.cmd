@echo off
mkdir C:\agent
copy /y %1\agent.ps1 C:\agent\agent.ps1
powercfg /h off
powercfg /change monitor-timeout-ac 0
powercfg /change standby-timeout-ac 0
reg add HKLM\Software\Microsoft\Windows\CurrentVersion\Run /v agent /t REG_SZ /d "powershell -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\agent\agent.ps1" /f
start "" powershell -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\agent\agent.ps1
