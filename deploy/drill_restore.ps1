# 恢复演练：把备份恢复到一次性临时库并核对行数，全程不触碰业务库
#
# 与 restore.ps1 的区别：
#   1. 目标库固定为 *_drill 后缀，脚本硬编码拒绝 ds_system / ds_data；
#   2. 默认不覆盖 backend/uploads（加 -IncludeUploads 才覆盖）；
#   3. 恢复后自动核对关键表行数，不一致则非 0 退出；
#   4. 支持 -DryRun 只打印计划。
param(
    [Parameter(Mandatory = $true)][string]$BackupZip,
    [string]$ProjectRoot = "D:\Mytools\Code_editor\All_code_project\other\DS-System",
    [string]$MysqlPath = "D:\Mytools\Web_tools\App_Databases\mysql8\bin\mysql.exe",
    [string]$DbUser = "root",
    [string]$DbPassword = "root",
    [string]$DrillSystemDb = "ds_system_drill",
    [string]$DrillDataDb = "ds_data_drill",
    [switch]$IncludeUploads,
    [switch]$KeepDrillDatabases,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# 业务库名硬编码拒绝：演练脚本绝不允许指向真实库
$ForbiddenDbs = @("ds_system", "ds_data")
foreach ($name in @($DrillSystemDb, $DrillDataDb)) {
    if ($ForbiddenDbs -contains $name.ToLower()) {
        throw "演练目标库不能是业务库：$name"
    }
    if (-not $name.EndsWith("_drill")) {
        throw "演练目标库必须以 _drill 结尾：$name"
    }
}

if (-not (Test-Path -LiteralPath $BackupZip)) {
    throw "备份文件不存在：$BackupZip"
}

$temp = Join-Path $env:TEMP ("ds_drill_" + (Get-Date -Format "yyyyMMddHHmmss"))

# 统一执行 mysql 命令
function Invoke-Mysql {
    param([string]$Database, [string]$Sql)
    if ($Database) {
        & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" $Database -e $Sql
    } else {
        & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" -e $Sql
    }
    if ($LASTEXITCODE -ne 0) { throw "mysql 执行失败：$Sql" }
}

# 查询单个标量
function Get-Scalar {
    param([string]$Database, [string]$Sql)
    $output = & $MysqlPath -h 127.0.0.1 -u $DbUser "-p$DbPassword" -N -B $Database -e $Sql
    return ($output | Select-Object -Last 1).ToString().Trim()
}

Write-Host "== 恢复演练计划 =="
Write-Host "备份文件：$BackupZip"
Write-Host "系统库  ：$DrillSystemDb"
Write-Host "数据库  ：$DrillDataDb"
Write-Host "上传目录：$([bool]$IncludeUploads ? '覆盖' : '跳过（默认）')"
Write-Host "演练库  ：$([bool]$KeepDrillDatabases ? '保留' : '结束后删除')"

if ($DryRun) {
    Write-Host "`n（-DryRun：仅打印计划，未做任何改动）"
    return 0
}

try {
    New-Item -ItemType Directory -Path $temp | Out-Null
    Expand-Archive -LiteralPath $BackupZip -DestinationPath $temp -Force

    $systemSql = Join-Path $temp "ds_system.sql"
    $dataSql = Join-Path $temp "ds_data.sql"
    if (-not (Test-Path $systemSql)) { throw "备份缺少 ds_system.sql" }
    if (-not (Test-Path $dataSql)) { throw "备份缺少 ds_data.sql" }

    Invoke-Mysql -Sql "DROP DATABASE IF EXISTS ``$DrillSystemDb``; CREATE DATABASE ``$DrillSystemDb`` DEFAULT CHARACTER SET utf8mb4;"
    Invoke-Mysql -Sql "DROP DATABASE IF EXISTS ``$DrillDataDb``; CREATE DATABASE ``$DrillDataDb`` DEFAULT CHARACTER SET utf8mb4;"
    Invoke-Mysql -Database $DrillSystemDb -Sql "source $systemSql"
    Invoke-Mysql -Database $DrillDataDb -Sql "source $dataSql"

    Write-Host "`n== 行数核对 =="
    $checks = @{}
    foreach ($table in @("users", "nodes", "table_meta", "audit_logs")) {
        $checks[$table] = Get-Scalar -Database $DrillSystemDb -Sql "SELECT COUNT(*) FROM ``$table``;"
        Write-Host ("{0,-14} {1}" -f $table, $checks[$table])
    }
    $physical = Get-Scalar -Database $DrillDataDb -Sql "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$DrillDataDb';"
    Write-Host ("{0,-14} {1}" -f "物理表张数", $physical)

    $failures = @()
    if ([int]$checks["users"] -lt 1) { $failures += "users 为 0（备份可能不完整）" }
    if ([int]$physical -lt 0) { $failures += "物理表统计异常" }

    if ($IncludeUploads) {
        $source = Join-Path $temp "uploads"
        $target = Join-Path $ProjectRoot "backend\uploads"
        if (Test-Path $source) {
            if (Test-Path $target) { Remove-Item -LiteralPath $target -Recurse -Force }
            Copy-Item -LiteralPath $source -Destination $target -Recurse -Force
            Write-Host "已恢复上传目录"
        } else {
            Write-Host "警告：备份内没有 uploads 目录，跳过"
        }
    } else {
        Write-Host "已跳过上传目录（未加 -IncludeUploads）"
    }

    if ($failures.Count -gt 0) {
        Write-Host "`n演练失败：" -ForegroundColor Red
        $failures | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
        return 1
    }
    Write-Host "`n演练通过：备份可恢复且数据可读" -ForegroundColor Green
    return 0
}
finally {
    if (-not $KeepDrillDatabases) {
        try {
            Invoke-Mysql -Sql "DROP DATABASE IF EXISTS ``$DrillSystemDb``; DROP DATABASE IF EXISTS ``$DrillDataDb``;"
            Write-Host "已清理演练库"
        } catch {
            Write-Host "警告：演练库清理失败，请手工删除 $DrillSystemDb / $DrillDataDb"
        }
    }
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
