# EnjoyRead PyInstaller 打包脚本
# 用法: 在 PowerShell 中执行 .\build.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "==> 准备虚拟环境 .venv-pack"
if (-not (Test-Path ".venv-pack")) {
    python -m venv .venv-pack
}

$pip = Join-Path $Root ".venv-pack\Scripts\pip.exe"
$pyinstaller = Join-Path $Root ".venv-pack\Scripts\pyinstaller.exe"

Write-Host "==> 安装依赖"
& $pip install "requests>=2.32.0" "curl_cffi>=0.13.0" "beautifulsoup4>=4.14.0" "pillow>=10.0.0" "pycryptodome>=3.20.0" "zhconv>=1.4.0" pyinstaller -q

Write-Host "==> 执行 PyInstaller 打包"
& $pyinstaller EnjoyRead.spec --noconfirm

$dist = Join-Path $Root "dist\EnjoyRead"
Write-Host "==> 创建运行时目录"
New-Item -ItemType Directory -Force -Path (Join-Path $dist "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $dist "resource\cookie") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $dist "resource\cache") | Out-Null
$pyExe = Join-Path $Root ".venv-pack\Scripts\python.exe"
Write-Host "==> 初始化默认 cookies.json（全部数据源，cookie 为空）"
& $pyExe -c "import os, sys; sys.path.insert(0, r'$Root'); from store.cookie_manager import CookieManager; CookieManager(os.path.join(r'$dist', 'resource', 'cookie'))"

$sizeMb = [math]::Round((Get-ChildItem -Recurse $dist | Measure-Object -Property Length -Sum).Sum / 1MB, 1)
Write-Host ""
Write-Host "打包完成!"
Write-Host "  输出目录: $dist"
Write-Host "  总体积:   ${sizeMb} MB"
Write-Host "  启动方式: 双击 EnjoyRead.exe"
