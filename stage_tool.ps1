# Locate BBCF and install / restore the green training-stage texture.
# Usage: powershell -ExecutionPolicy Bypass -File stage_tool.ps1 install|restore
# NOTE: keep this file saved as UTF-8 *with BOM*, otherwise Windows PowerShell 5.1
# reads the Chinese text as ANSI and fails to parse.

param([string]$Action = "install")

$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$green = Join-Path $here "stage_mod\bg_training_2_img.pac"
$MIN_ORIGINAL = 100KB   # the real texture pac is ~2.4 MB; the green one is ~10 KB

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
$curSize = (Get-Item $dst).Length
$origSize = if (Test-Path $orig) { (Get-Item $orig).Length } else { 0 }

if ($Action -eq 'restore') {
    if ($origSize -lt $MIN_ORIGINAL) {
        Write-Host "没有有效的原始备份（.orig 不存在，或者是绿色版本）。"
        Write-Host "可以这样还原：Steam 库 → 游戏右键 → 属性 → 已安装文件 → 验证游戏文件完整性。"
        exit 1
    }
    Copy-Item $orig $dst -Force
    Write-Host "已还原训练场景贴图（$origSize 字节）。重启 BBCF 生效。"
    exit 0
}

# install
if (-not (Test-Path $green)) {
    Write-Host "缺少 stage_mod\bg_training_2_img.pac"
    exit 1
}
if ($curSize -lt $MIN_ORIGINAL) {
    # already green: never overwrite a valid backup with the green pac
    if ($origSize -lt $MIN_ORIGINAL) {
        Write-Host "当前已经是绿色场景，但没有原始备份，无法安全安装。"
        Write-Host "请先在 Steam 里对游戏执行「验证游戏文件完整性」还原，再运行本脚本。"
        exit 1
    }
    Write-Host "检测到已经是绿色场景，原始备份在（$origSize 字节）。"
} elseif ($origSize -lt $MIN_ORIGINAL) {
    Copy-Item $dst $orig -Force
    Write-Host "已备份原始贴图 -> bg_training_2_img.pac.orig（$curSize 字节）"
} else {
    Write-Host "原始备份已存在，跳过备份。"
}

Copy-Item $green $dst -Force
Write-Host "已安装绿色训练场景：$dst"
Write-Host "重启 BBCF 后生效。想还原请运行 restore_stage.bat。"
