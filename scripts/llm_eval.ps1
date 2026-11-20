# 一键真实联调：注入 Key → 起服务 → 跑 E 类 7 题 → 收尾
#
# 为什么用这个脚本：
#   本机的 AI 助手执行「带 Key 的联网命令」会触发安全审批，弹窗未授权时无法自动化。
#   这个脚本在**你自己的终端**里跑，Key 由你用 Read-Host 交互输入（不回显），
#   既不经聊天记录，也不落盘、不进 Git。
#
# 用法（在 erp-ai 根目录或任意目录均可）：
#   powershell -ExecutionPolicy Bypass -File scripts\llm_eval.ps1
#   加 -KeepRunning 保留服务实例，方便接着手测或开前端
#
# 跑完看：
#   控制台汇总 + scripts\eval\last_e2e.json
#   退出码 0 = 7 题全过

param(
    [int]$Port = 8000,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$root   = Split-Path -Parent $PSScriptRoot                 # 仓库根目录
$assist = Join-Path $root "assistant"
$py     = "C:\Users\zhanghan\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

if (-not (Test-Path $py))    { Write-Error "Python 不存在：$py" }
if (-not (Test-Path $assist)) { Write-Error "assistant 目录不存在：$assist" }

# ---------- 1. 交互输入 Key（不回显） ----------
Write-Host ""
Write-Host "=== 真实 LLM 联调 ===" -ForegroundColor Cyan
Write-Host "请粘贴 DeepSeek API Key（输入不回显，也不会写入任何文件）"
$secure = Read-Host "Key" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
if (-not $key -or $key.Trim().Length -lt 10) {
    Write-Host "未输入有效 Key，已退出。" -ForegroundColor Yellow
    exit 1
}
$key = $key.Trim()

# ---------- 2. 停掉占用端口的旧实例 ----------
$old = (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue).OwningProcess |
       Select-Object -Unique
if ($old) {
    Write-Host "停止端口 $Port 上的旧实例：$($old -join ', ')" -ForegroundColor DarkGray
    Stop-Process -Id $old -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

# ---------- 3. 注入环境变量并启动 ----------
$env:DEEPSEEK_API_KEY  = $key
$env:ENABLE_DEBUG_TOOLS = "1"
$env:PYTHONPATH         = "$(Join-Path $assist 'libs');$assist"
# 清掉代理，避免本机代理干扰 DeepSeek 出网
foreach ($v in "http_proxy","HTTP_PROXY","https_proxy","HTTPS_PROXY","ALL_PROXY") {
    Remove-Item "Env:$v" -ErrorAction SilentlyContinue
}

Write-Host "启动助理服务 :$Port …" -ForegroundColor DarkGray
$proc = Start-Process -FilePath $py `
    -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port",$Port `
    -WorkingDirectory $assist -PassThru -WindowStyle Hidden

$exit = 1
try {
    # ---------- 4. 等健康检查确认真的走到了 DeepSeek ----------
    $llm = ""
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Milliseconds 700
        try {
            $h = Invoke-RestMethod "http://127.0.0.1:$Port/health" -TimeoutSec 3
            $llm = [string]$h.llm
            if ($llm -like "deepseek*") { break }
        } catch { }
    }

    Write-Host "health.llm = $llm" -ForegroundColor DarkGray
    if ($llm -notlike "deepseek*") {
        Write-Host "服务没切到真实模型（仍是 mock），联调中止。" -ForegroundColor Red
        Write-Host "常见原因：Key 无效 / 服务未起 / 端口被占。可直接看 :$Port/docs。" -ForegroundColor Yellow
        exit 1
    }

    # ---------- 5. 跑 E 类 7 题 ----------
    Write-Host ""
    & $py (Join-Path $root "scripts\eval_e2e.py") --base "http://127.0.0.1:$Port"
    $exit = $LASTEXITCODE
}
finally {
    # ---------- 6. 收尾：清环境变量，按需停服务 ----------
    Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue

    if ($KeepRunning) {
        Write-Host ""
        Write-Host "服务保留在 http://127.0.0.1:$Port （PID $($proc.Id)），手动关闭：" -ForegroundColor Cyan
        Write-Host "  Stop-Process -Id $($proc.Id)" -ForegroundColor DarkGray
    } else {
        if ($proc -and -not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            Write-Host "已停止服务实例。" -ForegroundColor DarkGray
        }
    }
}

Write-Host ""
if ($exit -eq 0) {
    Write-Host "结论：7 题全部通过（工具选择 / 工具无报错 / 非 mock / 回答非空 / 数字与库内真值一致）" -ForegroundColor Green
} else {
    Write-Host "结论：有题未通过，明细见上面 FAIL 行与 scripts\eval\last_e2e.json" -ForegroundColor Yellow
}
exit $exit
