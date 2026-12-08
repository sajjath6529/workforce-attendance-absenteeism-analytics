<#
.SYNOPSIS
    Interactive PowerShell runner for MySQL 8.0 schema creation, CSV loading,
    analytical queries, and validation. Prompts securely for root password in
    the terminal (never stored on disk) and saves outputs to sql\outputs\.
#>

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$MysqlExe = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
if (-not (Test-Path $MysqlExe)) {
    throw "mysql.exe not found at: $MysqlExe"
}

$OutDir = Join-Path $ProjectRoot "sql\outputs"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$SecurePwd = Read-Host "Enter MySQL root password" -AsSecureString
$Bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePwd)
$PlainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($Bstr)
[System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)

try {
    $env:MYSQL_PWD = $PlainPwd

    Write-Host "[1/5] Enabling local_infile on MySQL Server 8.0..." -ForegroundColor Cyan
    & $MysqlExe -u root -e "SET GLOBAL local_infile = 1;"
    if ($LASTEXITCODE -ne 0) { throw "Failed to connect or enable local_infile." }

    Write-Host "[2/5] Running sql\01_schema.sql..." -ForegroundColor Cyan
    Get-Content "sql\01_schema.sql" -Raw | & $MysqlExe -u root
    if ($LASTEXITCODE -ne 0) { throw "01_schema.sql failed." }

    Write-Host "[3/5] Loading cleaned CSVs via sql\02_load_data.sql..." -ForegroundColor Cyan
    Get-Content "sql\02_load_data.sql" -Raw | & $MysqlExe --local-infile=1 -u root workforce_analytics
    if ($LASTEXITCODE -ne 0) { throw "02_load_data.sql failed." }

    Write-Host "[4/5] Running sql\03_analysis_queries.sql..." -ForegroundColor Cyan
    Get-Content "sql\03_analysis_queries.sql" -Raw | & $MysqlExe -u root --table workforce_analytics | Out-File -Encoding utf8 "sql\outputs\03_analysis_output.txt"
    if ($LASTEXITCODE -ne 0) { throw "03_analysis_queries.sql failed." }

    Write-Host "[5/5] Running sql\04_enhanced_analytics.sql and sql\05_validation.sql..." -ForegroundColor Cyan
    Get-Content "sql\04_enhanced_analytics.sql" -Raw | & $MysqlExe -u root --table workforce_analytics | Out-File -Encoding utf8 "sql\outputs\04_enhanced_output.txt"
    if ($LASTEXITCODE -ne 0) { throw "04_enhanced_analytics.sql failed." }

    Get-Content "sql\05_validation.sql" -Raw | & $MysqlExe -u root --table workforce_analytics | Out-File -Encoding utf8 "sql\outputs\05_validation_output.txt"
    if ($LASTEXITCODE -ne 0) { throw "05_validation.sql failed." }

    Write-Host "`nAll MySQL scripts executed successfully! Outputs saved in sql\outputs\:" -ForegroundColor Green
    Get-Content "sql\outputs\05_validation_output.txt"
}
finally {
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
    $PlainPwd = $null
}
