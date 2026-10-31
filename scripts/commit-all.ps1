param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Message,
    [switch]$UpdateAnchor
)

# 一键提交三个仓库（项目资产 / 后端 / 前端）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\commit-all.ps1 "M2-03 T5 入库红冲"

$ErrorActionPreference = 'Continue'  # git 往 stderr 写警告是常态，不能当异常
$root = Split-Path -Parent $PSScriptRoot

$repos = @(
    @{ path = $root;                                    name = '项目资产' },
    @{ path = (Join-Path $root 'vendor\RuoYi-Vue-Plus'); name = '后端' },
    @{ path = (Join-Path $root 'vendor\plus-ui');        name = '前端' }
)

$result = @{}
foreach ($repo in $repos) {
    Push-Location $repo.path
    try {
        $changes = (git status --porcelain 2>&1 | Measure-Object).Count
        if ($changes -eq 0) {
            Write-Host ("[跳过] {0}：无变更" -f $repo.name)
        }
        else {
            git add -A 2>&1 | Out-Null
            git commit -q -m $Message 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "git commit 失败：$($repo.name)" }
            $hash = git rev-parse --short HEAD
            Write-Host ("[提交] {0}：{1}（{2} 项变更）" -f $repo.name, $hash, $changes)
        }
        $result[$repo.name] = git rev-parse --short HEAD
    }
    finally {
        Pop-Location
    }
}

# 需要记录版本锚点时，更新 docs/vendor-versions.md 的变更记录表
if ($UpdateAnchor) {
    $file = Join-Path $root 'docs\vendor-versions.md'
    $today = Get-Date -Format 'yyyy-MM-dd'
    $line = "| $today | ``$($result['后端'])`` | ``$($result['前端'])`` | $Message |"
    Add-Content -LiteralPath $file -Value $line -Encoding UTF8
    Write-Host "[锚点] 已追加到 docs/vendor-versions.md"
}

Write-Host ""
Write-Host "当前版本："
Write-Host ("  项目资产 {0}" -f $result['项目资产'])
Write-Host ("  后端     {0}" -f $result['后端'])
Write-Host ("  前端     {0}" -f $result['前端'])
