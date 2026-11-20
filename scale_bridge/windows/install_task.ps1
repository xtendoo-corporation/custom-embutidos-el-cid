# Registra una tarea programada que arranca el puente al iniciar sesión (Windows 10/11).
# Ejecutar en PowerShell:  powershell -ExecutionPolicy Bypass -File install_task.ps1
$bat = Join-Path $PSScriptRoot "run_bridge.bat"
$action = New-ScheduledTaskAction -Execute $bat
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "ScaleBridge" -Action $action -Trigger $trigger -Settings $settings -Force
Start-ScheduledTask -TaskName "ScaleBridge"
Write-Host "Tarea ScaleBridge creada. Prueba: curl http://127.0.0.1:8765/salud"
