# Locate BBCF and install / restore the green training-stage texture.
# Usage: powershell -ExecutionPolicy Bypass -File stage_tool.ps1 install|restore
# NOTE: keep this file saved as UTF-8 *with BOM*, otherwise Windows PowerShell 5.1
# reads the Chinese text as ANSI and fails to parse.

param([string]$Action = "install")

$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$green = Join-Path $here "stage_mod\bg_training_2_img.pac"

$roots = @()
try {
    $steam = (Get-ItemProperty -Path 'HKCU:\Software\Valve\Steam' -ErrorAction Stop).SteamPath
    if ($steam) {
        $roots += $steam
        $vdf = Join-Path $steam 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) {
            foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) {
                $roots += $m.Groups[1].Value.Replace('\\', '\')
            }
        }
    }
} catch {}
foreach ($d in 'C','D','E','F','G','H') {
    $roots += "$d`:\Steam"
    $roots += "$d`:\SteamLibrary"
    $roots += "$d`:\Games\Steam"
}

$target = $null
foreach ($r in ($roots | Select-Object -Unique)) {
    $p = Join-Path $r 'steamapps\common\BlazBlue Centralfiction\data\BG\main_cf'
    if ((Test-Path $p) -and (Test-Path (Join-Path $p 'bg_training_2_img.pac'))) {
        $target = $p; break
    }
}

if (-not $target) {
    Write-Host "找不到 BBCF 安装目录（data\BG\main_cf）。"
    Write-Host "请确认游戏已安装，或把本工具放到游戏目录旁边再运行。"
    exit 1
}

$dst = Join-Path $target 'bg_training_2_img.pac'
$orig = Join-Path $target 'bg_training_2_img.pac.orig'

if ($Action -eq 'restore') {
    if (Test-Path $orig) {
        Copy-Item $orig $dst -Force
        Write-Host "已还原训练场景贴图。重启 BBCF 生效。"
    } else {
        Write-Host "没有找到备份（$orig），无法还原。"
        exit 1
    }
    exit 0
}

if (-not (Test-Path $green)) {
    Write-Host "缺少 stage_mod\bg_training_2_img.pac"
    exit 1
}
if (-not (Test-Path $orig)) {
    Copy-Item $dst $orig -Force
    Write-Host "已备份原始贴图 -> bg_training_2_img.pac.orig"
}
Copy-Item $green $dst -Force
Write-Host "已安装绿色训练场景：$dst"
Write-Host "重启 BBCF 后生效。想还原请运行 restore_stage.bat。"
