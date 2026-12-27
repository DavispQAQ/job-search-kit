# 首次设置：安装依赖、创建空数据库、生成启动器。可重复运行，不会覆盖已有数据。
$ErrorActionPreference = 'Stop'
$manage = Join-Path $PSScriptRoot '求职管理'
$app = Join-Path $manage 'JobTracker'

function Copy-IfMissing($from, $to) {
    if (Test-Path -LiteralPath $to) { Write-Host "保留已有文件：$to" }
    else { Copy-Item -LiteralPath $from -Destination $to; Write-Host "已创建：$to" }
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host '未找到 uv。请先运行：winget install --id astral-sh.uv -e' -ForegroundColor Yellow
    Write-Host '安装后重新打开终端，再运行本脚本。'
    exit 1
}

Push-Location $app
try {
    uv sync --locked
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请检查网络后重试。' }
    uv run --locked --offline python tracker.py init
    if ($LASTEXITCODE -ne 0) { throw '创建数据库失败。' }
} finally { Pop-Location }

Copy-IfMissing (Join-Path $manage '规则\个人档案.example.md') (Join-Path $manage '规则\个人档案.md')
Copy-IfMissing (Join-Path $manage '模板\主简历.example.html') (Join-Path $manage '模板\主简历.html')

$exe = Join-Path $manage 'Job Tracker.exe'
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (Test-Path -LiteralPath $exe) { Write-Host "保留已有启动器：$exe" }
elseif (Test-Path $csc) {
    & $csc /nologo /target:winexe /codepage:65001 "/out:$exe" "/win32icon:$app\jobtracker.ico" /reference:System.Windows.Forms.dll "$app\Launcher.cs"
    if ($LASTEXITCODE -ne 0) { throw '生成启动器失败。' }
    Write-Host "已生成启动器：$exe"
} else { Write-Host '未找到 C# 编译器。可在 JobTracker 目录运行 uv run --locked python app.py 打开程序。' }

Write-Host ''
Write-Host '设置完成。在本目录启动 Claude Code 或 Codex，然后说：帮我完成首次设置' -ForegroundColor Green
