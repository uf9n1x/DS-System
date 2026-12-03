# 使用 nssm 把 DS-System 注册为 Windows 服务
param(
    [string]$ServiceName = "DSSystem",
    [string]$NssmPath = "C:\Tools\nssm\nssm.exe",
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$RunAsUser = ".\ds_system"
)

$ErrorActionPreference = "Stop"

# 校验前置条件：nssm、虚拟环境、启动脚本必须存在
function Assert-Prerequisites {
    if (-not (Test-Path $NssmPath)) { throw "找不到 nssm：$NssmPath" }
    $python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { throw "找不到虚拟环境 Python：$python" }
    $entry = Join-Path $ProjectRoot "backend\scripts\run_waitress.py"
    if (-not (Test-Path $entry)) { throw "找不到启动脚本：$entry" }
    return @{ Python = $python; Entry = $entry }
}

# 注册服务并设置工作目录、日志与自动重启
function Install-Service {
    param($Context)
    & $NssmPath install $ServiceName $Context.Python $Context.Entry
    & $NssmPath set $ServiceName AppDirectory $ProjectRoot
    & $NssmPath set $ServiceName AppStdout (Join-Path $ProjectRoot "backend.out.log")
    & $NssmPath set $ServiceName AppStderr (Join-Path $ProjectRoot "backend.err.log")
    & $NssmPath set $ServiceName AppRotateFiles 1
    & $NssmPath set $ServiceName AppRotateOnline 1
    & $NssmPath set $ServiceName AppRotateBytes 10485760
    & $NssmPath set $ServiceName Start SERVICE_AUTO_START
    & $NssmPath set $ServiceName AppExit Default Restart
    & $NssmPath set $ServiceName AppRestartDelay 5000
}

# 可选：把服务登录账号改为专用低权限账号
function Set-ServiceAccount {
    param($User)
    if ($User) {
        $credential = Get-Credential -UserName $User -Message "输入服务账号密码"
        & $NssmPath set $ServiceName ObjectName $credential.UserName $credential.GetNetworkCredential().Password
    }
}

$context = Assert-Prerequisites
Install-Service -Context $context
Set-ServiceAccount -User $RunAsUser
Start-Service $ServiceName
Write-Host "服务 $ServiceName 已安装并启动，访问 http://<本机IP>:5001"
