# 启动智能助理服务
#
# 依赖说明：依赖 vendored 在本文件同级的 libs/ 目录（见 requirements.txt）。
# 重新安装依赖（离线可用）：
#   python -m pip install --target .\libs -r requirements.txt
#
# LLM Key：默认不落盘。启动前在当前会话注入，例如
#   $env:DEEPSEEK_API_KEY="sk-..."     # 关掉窗口即失效
# 换机器/长期开发可复制 .env.example 为 .env（已在 .gitignore 中），启动时自动加载。
#
# 注意：旧版脚本把 libs 写死在 C:\Users\zhanghan\erp-assistant\libs，
#       那个目录缺 redis，按旧脚本启动会 import redis 失败，已改为相对路径。

$ErrorActionPreference = "Stop"

$lib = Join-Path $PSScriptRoot "libs"
$py  = "C:\Users\zhanghan\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

if (-not (Test-Path $lib)) {
    Write-Error "依赖目录不存在：$lib（见本文件顶部注释）"
}

if ($env:DEEPSEEK_API_KEY) {
    Write-Host "LLM: DeepSeek（已配置 Key）" -ForegroundColor Green
} else {
    Write-Host "LLM: mock 模式（未配置 DEEPSEEK_API_KEY，仅验证链路）" -ForegroundColor Yellow
}

$env:PYTHONPATH = "$lib;$PSScriptRoot"
Write-Host "启动: http://127.0.0.1:8000/docs" -ForegroundColor Cyan
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
