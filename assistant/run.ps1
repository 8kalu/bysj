# 请先用 Python 3.12 安装 requirements.txt，并填写 .env 或设置环境变量。
$ErrorActionPreference = 'Stop'

$libs = Join-Path $PSScriptRoot 'libs'
if (Test-Path $libs) {
    $env:PYTHONPATH = "$libs;$env:PYTHONPATH"
}
Push-Location $PSScriptRoot
try {
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
} finally {
    Pop-Location
}
