# 启动智能助理服务
#
# 依赖说明：本项目的 Python 依赖装在 C:\Users\zhanghan\erp-assistant\libs
# 原因：工作区目录有一条「Everyone 拒绝删除子目录」的 ACL，pip 的安装流程
#       需要删除临时子目录，装在工作区里必然失败。
# 重新安装依赖：
#   python -m pip install --target C:\Users\zhanghan\erp-assistant\libs fastapi uvicorn httpx pymysql python-dotenv

$ErrorActionPreference = "Stop"

$lib = "C:\Users\zhanghan\erp-assistant\libs"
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
