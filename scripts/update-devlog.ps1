param(
    [string]$Title = "开发日志更新",
    [string[]]$Body,
    [string]$Date
)

$ErrorActionPreference = "Stop"

if (-not $Date) {
    $Date = Get-Date -Format "yyyy-MM-dd"
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $scriptDir
$devlogDir = Join-Path $root "devlog"
$file = Join-Path $devlogDir "$Date.md"

if (-not (Test-Path -LiteralPath $devlogDir)) {
    New-Item -ItemType Directory -Path $devlogDir | Out-Null
}

if (-not (Test-Path -LiteralPath $file)) {
    $header = @(
        "# $Date 开发日志",
        "",
        "## 今日完成",
        "",
        "## 进行中",
        "",
        "## 待办",
        "",
        "## 问题与风险",
        "",
        "## 验证结果"
    )
    Set-Content -LiteralPath $file -Value $header -Encoding UTF8
}

$time = Get-Date -Format "HH:mm"
$lines = @("", "## $time - $Title", "")
if ($Body) {
    foreach ($line in $Body) {
        $lines += "- $line"
    }
    $lines += ""
}

Add-Content -LiteralPath $file -Value $lines -Encoding UTF8
Write-Host "已更新开发日志: $file"
