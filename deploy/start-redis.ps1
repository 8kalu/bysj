# 启动本地 Redis（内嵌 redis-server 5.0.14.1）
# 用法：右键「使用 PowerShell 运行」，或 .\start-redis.ps1

$root = Split-Path -Parent $PSScriptRoot
$cache = Join-Path $root '.cache\redis'
$exe = Join-Path $cache 'redis-server.exe'

if (-not (Test-Path $exe)) {
    Write-Error "找不到 $exe，请先执行 docs\01-环境搭建.md 中的「准备 Redis」步骤"
    exit 1
}

Write-Host "启动 Redis: 127.0.0.1:6379 (密码 ruoyi123)" -ForegroundColor Cyan
Set-Location $cache
& $exe (Join-Path $cache 'redis.conf')
