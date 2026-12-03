# 注册每日 02:00 执行的备份任务计划
param(
    [string]$TaskName = "DSSystem-Backup",
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$RunAt = "02:00"
)

$ErrorActionPreference = "Stop"

# 用虚拟环境 Python 调用备份命令
function Register-BackupTask {
    $python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { throw "找不到虚拟环境 Python：$python" }
    $action = New-ScheduledTaskAction -Execute $python `
        -Argument "-m backend.scripts.backup_cli" -WorkingDirectory $ProjectRoot
    $trigger = New-ScheduledTaskTrigger -Daily -At $RunAt
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
        -Settings $settings -Description "DS-System 每日备份" -Force
    Write-Host "任务计划 $TaskName 已注册，每日 $RunAt 执行"
}

Register-BackupTask
