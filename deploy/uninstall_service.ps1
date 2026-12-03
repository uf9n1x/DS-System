# 停止并卸载 DS-System 服务
param(
    [string]$ServiceName = "DSSystem",
    [string]$NssmPath = "C:\Tools\nssm\nssm.exe"
)

$ErrorActionPreference = "Stop"

# 先停服务再移除，避免文件占用
function Remove-DsService {
    if (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue) {
        Stop-Service -Name $ServiceName -Force
        & $NssmPath remove $ServiceName confirm
        Write-Host "服务 $ServiceName 已卸载"
    } else {
        Write-Host "服务 $ServiceName 不存在"
    }
}

Remove-DsService
