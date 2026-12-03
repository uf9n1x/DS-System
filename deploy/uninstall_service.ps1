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
        if (Test-Path $NssmPath) {
            & $NssmPath remove $ServiceName confirm
            Write-Host "服务 $ServiceName 已卸载"
        } else {
            sc.exe delete $ServiceName | Out-Null
            Write-Host "未找到 nssm，已用 sc.exe 删除服务 $ServiceName"
        }
    } else {
        Write-Host "服务 $ServiceName 不存在"
    }
}

Remove-DsService
