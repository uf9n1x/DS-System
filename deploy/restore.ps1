# 从备份 zip 恢复数据库与上传目录
param(
    [Parameter(Mandatory = $true)][string]$BackupZip,
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$MysqlPath = "D:\Mytools\Web_tools\App_Databases\mysql8\bin\mysql.exe",
    [string]$DbUser = "root",
    [string]$DbPassword = "root"
)

$ErrorActionPreference = "Stop"

# 解压备份到临时目录
function Expand-Backup {
    $temp = Join-Path $env:TEMP ("ds_restore_" + (Get-Date -Format "yyyyMMddHHmmss"))
    New-Item -ItemType Directory -Path $temp | Out-Null
    Expand-Archive -LiteralPath $BackupZip -DestinationPath $temp -Force
    return $temp
}

# 导入单个库，先删后建
function Restore-Database {
    param($SqlFile, $Database)
    if (-not (Test-Path $SqlFile)) { throw "缺少 SQL 文件：$SqlFile" }
    & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" -e "DROP DATABASE IF EXISTS ``$Database``; CREATE DATABASE ``$Database`` DEFAULT CHARACTER SET utf8mb4;"
    & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" $Database -e "source $SqlFile"
    Write-Host "已恢复数据库 $Database"
}

# 覆盖上传目录
function Restore-Uploads {
    param($Source)
    $target = Join-Path $ProjectRoot "backend\uploads"
    if (Test-Path $Source) {
        if (Test-Path $target) { Remove-Item -LiteralPath $target -Recurse -Force }
        Copy-Item -LiteralPath $Source -Destination $target -Recurse -Force
        Write-Host "已恢复上传目录"
    }
}

$temp = Expand-Backup
Restore-Database -SqlFile (Join-Path $temp "ds_system.sql") -Database "ds_system"
Restore-Database -SqlFile (Join-Path $temp "ds_data.sql") -Database "ds_data"
Restore-Uploads -Source (Join-Path $temp "uploads")
Remove-Item -LiteralPath $temp -Recurse -Force
Write-Host "恢复完成，请重启 DSSystem 服务"
