# 使用 nssm 把 DS-System 注册为 Windows 服务
param(
    [string]$ServiceName = "DSSystem",
    [string]$NssmPath = "C:\Tools\nssm\nssm.exe",
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$RunAsUser = ".\ds_system",
    [string]$RunAsPassword = "",
    [switch]$SkipAccount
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

# 确认专用账号存在；不存在时给出创建命令并中止
function Assert-ServiceAccount {
    param([string]$User)
    if ($User -notmatch '^\.\\(.+)$') {
        throw "RunAsUser 必须是本机账号，格式 .\\账号名，当前为：$User"
    }
    $accountName = $Matches[1]
    if (-not (Get-LocalUser -Name $accountName -ErrorAction SilentlyContinue)) {
        throw "本机账号 $accountName 不存在。请先执行：net user $accountName <强密码> /add"
    }
    return $accountName
}

# 设置服务登录账号；密码为空时交互输入，SkipAccount 时保持 LocalSystem
function Set-ServiceAccount {
    param([string]$User, [string]$Password)
    if ($SkipAccount) {
        Write-Host "已跳过专用账号设置，服务将以 LocalSystem 运行（不推荐用于生产）"
        return
    }
    $accountName = Assert-ServiceAccount -User $User
    if (-not $Password) {
        $secure = Read-Host -Prompt "输入本机账号 $accountName 的密码" -AsSecureString
        $Password = [System.Net.NetworkCredential]::new('', $secure).Password
    }
    & $NssmPath set $ServiceName ObjectName ".\$accountName" $Password
    & $NssmPath set $ServiceName AppDirectory $ProjectRoot
}

$context = Assert-Prerequisites
Install-Service -Context $context
Set-ServiceAccount -User $RunAsUser -Password $RunAsPassword
Start-Service $ServiceName
Write-Host "服务 $ServiceName 已安装并启动，访问 http://<本机IP>:5001"
