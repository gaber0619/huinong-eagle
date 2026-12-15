# 一键开四个窗口（Windows PowerShell）
# 用法：在 huinong-eagle 目录下执行  .\scripts\dev.ps1

$root = Split-Path -Parent $PSScriptRoot

Write-Host "项目根目录：$root"

Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command", "cd '$root\broker'; npm start"
)
Start-Sleep -Milliseconds 800

Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command", "cd '$root\backend'; python app.py"
)
Start-Sleep -Milliseconds 800

Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command", "cd '$root\simulator'; python simulator.py"
)
Start-Sleep -Milliseconds 800

Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
)

Write-Host "四个窗口已打开。等 Vite 输出地址后访问 http://127.0.0.1:5173"
