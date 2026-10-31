# 启动前端（plus-ui 6.X-Vue）
# 前提：后端已在 8080 运行
# 用法：.\start-frontend.ps1
#
# 说明：
#   - 本机 node_modules 用 hoisted 布局安装（pnpm 的符号链接方案在 Windows 上会栈溢出）
#   - .env.development 里 VITE_APP_ENCRYPT 已改为 false，与后端 --api-decrypt.enabled=false 对应

$root = Split-Path -Parent $PSScriptRoot
$fe = Join-Path $root 'vendor\plus-ui'

Set-Location $fe

$env:npm_config_registry = 'https://registry.npmmirror.com'

if (-not (Test-Path 'node_modules')) {
    Write-Host "首次运行，安装依赖..." -ForegroundColor Yellow
    $store = Join-Path $root '.cache\pnpm-store'
    pnpm install --node-linker=hoisted --store-dir $store
}

Write-Host "启动前端: http://localhost:80" -ForegroundColor Cyan
pnpm dev
