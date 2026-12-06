<#
  Acxon installer for Windows 10/11 (PowerShell 5.1 or newer).

  Everything is installed inside this folder, except Ollama (optional, installed for the current user).
  Run it again at any time: finished steps are skipped.

    powershell -ExecutionPolicy Bypass -File scripts\install.ps1
    options: -SkipQwen (no local chat AI)  -SkipVoices (no starter voices)  -NoShortcuts  -Yes (no questions)

  Downloads (all from the official sources, pinned versions, checksums verified where the source publishes them):
    uv (Astral)  ->  Python 3.12 + packages (PyPI, PyTorch)  ->  FFmpeg LGPL build (BtbN)
    VoxCPM2 voice model (Hugging Face, about 4.6 GB)  ->  Ollama + qwen3.5:9b (about 6.6 GB, optional)
#>
param([switch]$SkipQwen, [switch]$SkipVoices, [switch]$NoShortcuts, [switch]$Yes)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$UvVersion = '0.11.29'
$UvUrl = "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip"
$UvSha = 'a047d55651bc3e0ca24595b25ec4cfcb10f9dca9fb56514e661269b37d4fae68'
$FfmpegUrl = 'https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-12-03-12-48/ffmpeg-n8.1.4-win64-lgpl-shared-8.1.zip'
$FfmpegSha = '9b5b520180e6b356a4b8d56ec350fb48d6bb648caaedc5a156dfdbba8a0b5f1f'
$TorchIndex = 'https://download.pytorch.org/whl/cu128'
$QwenModel = 'qwen3.5:9b'

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Fail($text) { Write-Host "`nERROR: $text" -ForegroundColor Red; exit 1 }
function Ask($question) {
    if ($Yes) { return $true }
    $answer = Read-Host "$question [Y/n]"
    return ($answer -eq '' -or $answer -match '^[Yy]')
}
function Run($exe, $arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { Fail "command failed ($LASTEXITCODE): $exe $($arguments -join ' ')" }
}
function Download($url, $target, $sha) {
    Write-Host "downloading $url"
    Invoke-WebRequest -Uri $url -OutFile $target -UseBasicParsing
    if ($sha) {
        $actual = (Get-FileHash $target -Algorithm SHA256).Hash
        if ($actual -ne $sha.ToUpper()) { Remove-Item $target -Force; Fail "checksum mismatch for $url" }
    }
}

New-Item -ItemType Directory -Force -Path (Join-Path $Root 'data\logs') | Out-Null
Start-Transcript -Path (Join-Path $Root 'data\logs\install.log') -Append | Out-Null

# ---- 1. this computer -----------------------------------------------------------------------
Step 'Checking this computer'
if (-not [Environment]::Is64BitOperatingSystem) { Fail 'A 64-bit Windows is required.' }
if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
    Fail 'No NVIDIA driver found (nvidia-smi is missing). Acxon needs an NVIDIA GPU with a current driver.'
}
$gpu = ((& nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits) | Select-Object -First 1) -split ',\s*'
$vramMb = [int]$gpu[1]
$driverMajor = [int](($gpu[2] -split '\.')[0])
Write-Host ("GPU: {0}, {1:N1} GB memory, driver {2}" -f $gpu[0], ($vramMb / 1024), $gpu[2])
if ($vramMb -lt 8000) { Fail 'The voice model needs a GPU with at least 8 GB of memory.' }
if ($vramMb -lt 12000) { Write-Warning 'Less than 12 GB of GPU memory: voice generation is untested on this size, and the local chat AI cannot stay loaded together with it.' }
if ($driverMajor -lt 570) { Write-Warning 'NVIDIA driver is older than 570. The CUDA 12.8 build of PyTorch may not start; update the driver if generation fails.' }
$needGb = if ($SkipQwen) { 15 } else { 30 }
$freeGb = (Get-PSDrive -Name ((Get-Item $Root).PSDrive.Name)).Free / 1GB
Write-Host ("Free disk space here: {0:N0} GB (about {1} GB needed)" -f $freeGb, $needGb)
if ($freeGb -lt $needGb) { Fail "Not enough free disk space: about $needGb GB are needed." }

$env:UV_CACHE_DIR = Join-Path $Root 'cache\uv'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Root 'tools\python'
$env:UV_PYTHON_INSTALL_BIN = '0'
$env:UV_PYTHON_INSTALL_REGISTRY = '0'
$env:HF_HOME = Join-Path $Root 'cache\huggingface'
$env:MODELSCOPE_CACHE = Join-Path $Root 'cache\modelscope'
$env:TORCH_HOME = Join-Path $Root 'cache\torch'
$env:NUMBA_CACHE_DIR = Join-Path $Root 'cache\numba'
$env:MPLCONFIGDIR = Join-Path $Root 'cache\matplotlib'
$env:PYTHONUTF8 = '1'
$temp = Join-Path $Root 'cache\download'
New-Item -ItemType Directory -Force -Path $temp | Out-Null

# ---- 2. uv, Python and packages -------------------------------------------------------------
Step 'Python environment'
$uv = Join-Path $Root 'tools\uv\uv.exe'
if (-not (Test-Path $uv)) {
    $zip = Join-Path $temp 'uv.zip'
    Download $UvUrl $zip $UvSha
    Expand-Archive -Path $zip -DestinationPath (Join-Path $Root 'tools\uv') -Force
    Remove-Item $zip -Force
    if (-not (Test-Path $uv)) { Fail 'uv.exe was not found after unpacking.' }
}
$python = Join-Path $Root 'venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Run $uv @('python', 'install', '3.12')
    Run $uv @('venv', 'venv', '--python', '3.12')
}
$marker = Join-Path $Root 'venv\.acxon-packages'
$lockHash = (Get-FileHash (Join-Path $Root 'requirements.lock.txt') -Algorithm SHA256).Hash
if (-not ((Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $lockHash))) {
    Write-Host 'installing packages (PyTorch is large, this takes a while)'
    # --no-deps: the lock file lists every package. funasr and kaldiio (evaluation-only license) are
    # declared by voxcpm but never imported by it, so they are deliberately not installed.
    Run $uv @('pip', 'install', '--python', $python, '-r', 'requirements.lock.txt', '--no-deps',
              '--extra-index-url', $TorchIndex, '--index-strategy', 'unsafe-best-match')
    Set-Content -Path $marker -Value $lockHash -Encoding ascii
}
& $python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"
if ($LASTEXITCODE -ne 0) { Fail 'PyTorch cannot see the GPU. Update the NVIDIA driver and run this installer again.' }

# ---- 3. FFmpeg ------------------------------------------------------------------------------
Step 'FFmpeg (LGPL build, used for MP3 export and loudness)'
$ffmpeg = Join-Path $Root 'tools\ffmpeg\bin\ffmpeg.exe'
if (-not (Test-Path $ffmpeg)) {
    $zip = Join-Path $temp 'ffmpeg.zip'
    $unpack = Join-Path $temp 'ffmpeg'
    Download $FfmpegUrl $zip $FfmpegSha
    if (Test-Path $unpack) { Remove-Item $unpack -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $unpack -Force
    $inner = Get-ChildItem $unpack -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force -Path (Join-Path $Root 'tools') | Out-Null
    Move-Item $inner.FullName (Join-Path $Root 'tools\ffmpeg')
    Remove-Item $zip, $unpack -Recurse -Force
}

# ---- 4. voice model -------------------------------------------------------------------------
Step 'VoxCPM2 voice model (about 4.6 GB)'
Run $python @('scripts\download_model.py')

# ---- 5. local chat AI -----------------------------------------------------------------------
if ($SkipQwen) {
    Write-Host 'Skipping the local chat AI (-SkipQwen). Voice generation works without it.'
} else {
    Step "Local chat AI: Ollama + $QwenModel (about 6.6 GB)"
    $ollama = (Get-Command ollama -ErrorAction SilentlyContinue).Source
    if (-not $ollama) {
        $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
        if (Test-Path $candidate) { $ollama = $candidate }
    }
    if (-not $ollama) {
        if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Ask 'Ollama (MIT license) is not installed. Install it now with winget?')) {
            & winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
            $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
            if (Test-Path $candidate) { $ollama = $candidate }
        }
        if (-not $ollama) {
            Write-Warning 'Ollama is not installed. Get it from https://ollama.com/download , then run this installer again (or use -SkipQwen).'
        }
    }
    if ($ollama) {
        & $ollama list *> $null
        if ($LASTEXITCODE -ne 0) {
            Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden
            Start-Sleep -Seconds 5
        }
        Run $ollama @('pull', $QwenModel)
    }
}

# ---- 6. starter voices ----------------------------------------------------------------------
if ($SkipVoices) {
    Write-Host 'Skipping starter voices (-SkipVoices).'
} else {
    Step 'Creating six starter voices on this computer (about 5 to 10 minutes)'
    & $python 'scripts\create_starter_voices.py'
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Starter voices were not created. Close programs that use the GPU and run scripts\create_starter_voices.py later.' }
}

# ---- 7. shortcuts ---------------------------------------------------------------------------
if (-not $NoShortcuts) {
    Step 'Shortcuts'
    $shell = New-Object -ComObject WScript.Shell
    $places = @([Environment]::GetFolderPath('Desktop'),
                (Join-Path ([Environment]::GetFolderPath('StartMenu')) 'Programs'))
    foreach ($place in $places) {
        if (-not (Test-Path $place)) { continue }
        $path = Join-Path $place 'Acxon.lnk'
        $wanted = Join-Path $Root 'venv\Scripts\pythonw.exe'
        if ((Test-Path $path) -and ($shell.CreateShortcut($path).TargetPath -ne $wanted)) {
            Write-Warning "$path already exists and starts a different Acxon; it was left unchanged."
            continue
        }
        $link = $shell.CreateShortcut($path)
        $link.TargetPath = $wanted
        $link.Arguments = '"' + (Join-Path $Root 'launcher.pyw') + '"'
        $link.WorkingDirectory = $Root
        $link.IconLocation = Join-Path $Root 'app\static\acxon-wave.ico'
        $link.Description = 'Acxon'
        $link.Save()
        Write-Host "created $($link.FullName)"
    }
}

Write-Host "`nDone. Start Acxon from the desktop or Start menu shortcut, or run:" -ForegroundColor Green
Write-Host "  `"$python`" launcher.pyw"
Stop-Transcript | Out-Null
