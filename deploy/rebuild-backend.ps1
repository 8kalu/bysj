# 一键重建后端：停旧进程 → 打包 → 启动
#
# 用法：.\deploy\rebuild-backend.ps1
#       .\deploy\rebuild-backend.ps1 -SkipPackage    # 只重启，不重新打包
#
# 说明：
#   1. 只有改了 Java 才需要跑这个；改前端(Vite HMR)、改 Python(uvicorn) 都不用重启后端
#   2. 打包耗时约 20 秒，其中大头是重新生成 250MB 的胖 jar，不是编译
#   3. 启动约 19 秒，慢在 Spring 容器创建 Bean，删业务模块基本省不下来

param(
    [switch]$SkipPackage
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$repo = Join-Path $root 'vendor\RuoYi-Vue-Plus'
$jar = Join-Path $repo 'ruoyi-admin\target\ruoyi-admin.jar'
$log = Join-Path $root '.cache\backend.log'

$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"

# 1) 停掉占用 8080 的进程
$conn = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($conn) {
    $procId = $conn.OwningProcess
    Write-Host "停止旧进程 PID=$procId" -ForegroundColor Yellow
    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
}

# 2) 打包
if (-not $SkipPackage) {
    Write-Host "开始打包（约 20 秒）..." -ForegroundColor Cyan
    $sw = [Diagnostics.Stopwatch]::StartNew()
    Push-Location $repo
    $out = & .\mvnw.cmd -B package -DskipTests 2>&1
    $code = $LASTEXITCODE
    Pop-Location
    $sw.Stop()
    if ($code -ne 0) {
        $out | Select-String -Pattern 'ERROR' | Select-Object -First 8 | ForEach-Object { $_.Line }
        throw "打包失败"
    }
    Write-Host ("打包完成 {0:N1} s" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Green
}

if (-not (Test-Path $jar)) { throw "找不到 jar：$jar" }

# 3) 启动
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null
Write-Host "启动后端（约 19 秒，日志 $log）..." -ForegroundColor Cyan
$sw2 = [Diagnostics.Stopwatch]::StartNew()

$psi = @{
    FilePath               = 'java'
    ArgumentList           = @(
        '-jar', $jar,
        '--api-decrypt.enabled=false',
        '--captcha.enable=false'
    )
    WorkingDirectory       = $repo
    RedirectStandardOutput = $log
    RedirectStandardError  = "$log.err"
    PassThru               = $true
}
$proc = Start-Process @psi

# 4) 等就绪
while ($sw2.Elapsed.TotalSeconds -lt 60) {
    Start-Sleep -Seconds 2
    $txt = Get-Content $log -Raw -ErrorAction SilentlyContinue
    if ($txt -and $txt -match 'Started DromaraApplication') {
        Write-Host ("后端已就绪 {0:N1} s  http://127.0.0.1:8080" -f $sw2.Elapsed.TotalSeconds) -ForegroundColor Green
        break
    }
    if ($proc.HasExited) { throw "进程已退出，查看日志：$log" }
}
