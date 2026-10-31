# 启动后端（RuoYi-Vue-Plus 6.0.0 + ruoyi-erp）
# 前提：MySQL 已启动、Redis 已启动（见 start-redis.ps1）
# 用法：.\start-backend.ps1

$ErrorActionPreference = 'Stop'

$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"

$root = Split-Path -Parent $PSScriptRoot
$repo = Join-Path $root 'vendor\RuoYi-Vue-Plus'
$jar = Join-Path $repo 'ruoyi-admin\target\ruoyi-admin.jar'

if (-not (Test-Path $jar)) {
    Write-Host "首次运行，开始打包（约 30 秒）..." -ForegroundColor Yellow
    Push-Location $repo
    & .\mvnw.cmd -B package -DskipTests
    Pop-Location
}

Write-Host "启动后端: http://127.0.0.1:8080" -ForegroundColor Cyan
Write-Host "  - api-decrypt 关闭（否则 /auth/login 需加密报文）" -ForegroundColor DarkGray
Write-Host "  - captcha 关闭（本地联调）" -ForegroundColor DarkGray

Set-Location $repo
java -jar $jar --api-decrypt.enabled=false --captcha.enable=false
