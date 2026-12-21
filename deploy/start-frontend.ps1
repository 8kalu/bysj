# 启动前端（plus-ui 6.X-Vue）
# 前提：后端已在 8080 运行
# 用法：.\start-frontend.ps1
#
$root = Split-Path -Parent $PSScriptRoot
$fe = Join-Path $root 'vendor\plus-ui'

Set-Location $fe

if (-not (Test-Path '.env') -and -not (Test-Path '.env.development')) {
    Copy-Item '.env.example' '.env'
}

if (-not (Test-Path 'node_modules')) {
    Write-Host "首次运行，安装依赖..." -ForegroundColor Yellow
    $store = Join-Path $root '.cache\pnpm-store'
    pnpm install --node-linker=hoisted --store-dir $store
}

Write-Host "启动前端: http://localhost:5173" -ForegroundColor Cyan
pnpm dev
