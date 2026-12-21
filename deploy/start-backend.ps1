# 启动后端（RuoYi-Vue-Plus 6.0.0 + ruoyi-erp）
# 前提：MySQL 已启动、Redis 已启动（见 start-redis.ps1）
# 用法：.\start-backend.ps1

$ErrorActionPreference = 'Stop'

if ($env:JAVA_HOME) {
    $env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
}
if (-not $env:ERP_JWT_SECRET) {
    throw '请先设置 ERP_JWT_SECRET，助理使用同一个值。'
}

$root = Split-Path -Parent $PSScriptRoot
$repo = Join-Path $root 'vendor\RuoYi-Vue-Plus'
$jar = Join-Path $repo 'ruoyi-admin\target\ruoyi-admin.jar'

if (-not (Test-Path $jar)) {
    Write-Host "首次运行，开始打包（约 30 秒）..." -ForegroundColor Yellow
    Push-Location $repo
    & .\mvnw.cmd -B -pl ruoyi-admin -am package -DskipTests
    if ($LASTEXITCODE -ne 0) { throw "后端打包失败" }
    Pop-Location
}

Write-Host "启动后端: http://127.0.0.1:8080" -ForegroundColor Cyan
Write-Host "  - api-decrypt 关闭（否则 /auth/login 需加密报文）" -ForegroundColor DarkGray
Write-Host "  - captcha 关闭（本地联调）" -ForegroundColor DarkGray

Set-Location $repo
java -jar $jar --server.address=127.0.0.1 --api-decrypt.enabled=false --captcha.enable=false
