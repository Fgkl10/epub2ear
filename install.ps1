# Installs or updates epub2ear in .venv (D-064). In this folder, with the server stopped:
#   powershell -ExecutionPolicy Bypass -File install.ps1
# Options: -CheckOnly checks this PC and changes nothing. -Cpu installs the CPU build of PyTorch.
# Safe to run again. It never stops a program, deletes a .venv, or installs anything outside .venv.
# Windows PowerShell 5.1. Keep this file ASCII: 5.1 reads a file without a BOM in the PC's own encoding.
param(
    [switch]$CheckOnly,
    [switch]$Cpu
)
$ErrorActionPreference = 'Stop'

$TorchVersion = '2.6.0'          # the same as in requirements-ocr.txt
$TorchvisionVersion = '0.21.0'
$CudaBuild = 'cu124'
$TorchIndex = 'https://download.pytorch.org/whl'

$Root = $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
$Problems = New-Object System.Collections.Generic.List[string]

# A command's output, or $null if it can't run or fails. Never shows its errors.
function Get-Output([string]$Exe, [string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'  # in 5.1, hiding stderr while this is 'Stop' ends the script
    try { $out = & $Exe @Arguments 2>$null } catch { return $null }
    if ($LASTEXITCODE -ne 0) { return $null }
    return ($out | Out-String).Trim()
}

function Find-Command([string]$Name) {
    $found = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.Source }
    return $null
}

# '3.10' for a 64-bit Python 3.10, 3.11 or 3.12, else $null. It runs that Python, so a wrong name, the Microsoft
# Store's placeholder and a broken .venv don't count.
function Get-SupportedVersion([string]$Exe) {
    $code = 'import sys; print(sys.version_info[0], sys.version_info[1], sys.maxsize > 2**32, sep=chr(46))'
    $out = Get-Output $Exe @('-I', '-c', $code)
    if ($out -match '^3\.(10|11|12)\.True$') { return "3.$($Matches[1])" }
    return $null
}

# Newest supported Python first. "py -0p" only lists what is installed: newer versions of "py" can install the
# version they are asked to start, and this script must not.
function Find-Python {
    $candidates = @()
    $py = Find-Command 'py'
    if ($py) {
        $list = Get-Output $py @('-0p')
        if ($list) {
            foreach ($line in ($list -split "`r?`n")) {
                if ($line -match '([A-Za-z]:\\.+\.exe)\s*$') { $candidates += $Matches[1] }
            }
        }
    }
    $python = Find-Command 'python'
    if ($python) { $candidates += $python }
    $best = $null
    foreach ($exe in $candidates) {
        $version = Get-SupportedVersion $exe
        if ($version -and (-not $best -or [version]$version -gt [version]$best.Version)) {
            $best = @{ Exe = $exe; Version = $version }
        }
    }
    return $best
}

# The version of a package in .venv, or '' if it isn't installed
function Get-PackageVersion([string]$Name) {
    $code = "import importlib.metadata as m; print(next((d.version for d in m.distributions(name='$Name')), ''))"
    return [string](Get-Output $VenvPython @('-I', '-c', $code))
}

function Stop-Install([string]$Message) {
    Write-Host ''
    Write-Host "Stopped: $Message" -ForegroundColor Red
    exit 1
}

function Invoke-Step([string]$Title, [string]$Exe, [string[]]$Arguments) {
    Write-Host ''
    Write-Host "== $Title" -ForegroundColor Cyan
    & $Exe @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Stop-Install "this step failed: $Title. The reason is above. Fix it and run install.ps1 again."
    }
}

# ---- 1. Check everything before changing anything

Write-Host 'Checking this PC...'
$hasVenv = Test-Path -LiteralPath $VenvPython
$python = $null
if ($hasVenv) {
    $version = Get-SupportedVersion $VenvPython
    if ($version) {
        Write-Host "  Python:  $version, in the existing .venv"
    } else {
        $Problems.Add("The existing .venv doesn't work, or its Python isn't a 64-bit 3.10, 3.11 or 3.12. Rename or " +
            'delete the .venv folder yourself, then run this again.')
    }
} elseif (Test-Path -LiteralPath $Venv) {
    $Problems.Add('There is a .venv without Scripts\python.exe. Rename or delete that folder yourself, then run ' +
        'this again.')
} else {
    $python = Find-Python
    if ($python) {
        Write-Host "  Python:  $($python.Version), $($python.Exe)"
    } else {
        $Problems.Add('No 64-bit Python 3.10, 3.11 or 3.12 found (newer ones are not supported yet). Install one ' +
            'from https://www.python.org/downloads/windows/ or with: winget install Python.Python.3.12')
    }
}

if (Find-Command 'ffmpeg') {
    Write-Host '  ffmpeg:  found'
} else {
    $Problems.Add('ffmpeg is missing. Install it with: winget install Gyan.FFmpeg   Then open a new terminal.')
}

# The same rule as gpu_found() in desktop/ocr/zh_install.py
$gpu = $false
$smi = Find-Command 'nvidia-smi'
if ($smi) { $gpu = $null -ne (Get-Output $smi @('-L')) }

$torchBefore = ''
$visionBefore = ''
if ($hasVenv) {
    $torchBefore = Get-PackageVersion 'torch'
    $visionBefore = Get-PackageVersion 'torchvision'
}
$hasCuda = $torchBefore -like '*+cu*'
if ($Cpu -and $hasCuda) {
    $Problems.Add("-Cpu: this .venv already has the CUDA build of PyTorch ($torchBefore). Run this without -Cpu.")
}
$useCuda = $gpu -and -not $Cpu
# Without a GPU, pip keeps only a CUDA build of this same version: another one is replaced by the CPU build
$keepCuda = -not $useCuda -and $torchBefore -like "$TorchVersion+cu*"
if ($useCuda) {
    Write-Host '  GPU:     NVIDIA, so PyTorch with CUDA (a download of about 2.5 GB if it is not installed yet)'
} elseif ($keepCuda) {
    Write-Host '  GPU:     not found or not used. The CUDA build of PyTorch that is installed stays'
} else {
    Write-Host '  GPU:     not found or not used, so PyTorch for the CPU. Converting is much slower'
}

# torchvision (from requirements-ocr.txt) works only with its own build of torch
if ($visionBefore) {
    if ($useCuda) {
        $visionFits = $visionBefore -eq "$TorchvisionVersion+$CudaBuild"
    } elseif ($keepCuda) {
        $visionFits = $visionBefore -eq ("$TorchvisionVersion+" + $torchBefore.Split('+')[1])
    } else {
        $visionFits = @($TorchvisionVersion, "$TorchvisionVersion+cpu") -contains $visionBefore
    }
    if (-not $visionFits) {
        $Problems.Add("torchvision $visionBefore doesn't fit the PyTorch this would install. Remove it with: " +
            '.venv\Scripts\python -m pip uninstall torchvision   For OCR, install requirements-ocr.txt again ' +
            'afterwards.')
    }
}

# pip can't replace files that are in use. This only looks, and never stops a process.
if ($hasVenv) {
    $prefix = $Venv + '\'
    $running = @(Get-CimInstance Win32_Process | Where-Object {
        $_.ExecutablePath -and $_.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
    })
    if ($running.Count -gt 0) {
        $names = ($running | ForEach-Object { "$($_.Name) (process $($_.ProcessId))" }) -join ', '
        $Problems.Add("Running from this .venv: $names. Stop the server (Ctrl+C in its window), then run this again.")
    }
}

if ($Problems.Count -gt 0) {
    Write-Host ''
    Write-Host 'Nothing was changed. Fix this first:' -ForegroundColor Red
    foreach ($problem in $Problems) { Write-Host "  - $problem" }
    exit 1
}
if ($CheckOnly) {
    Write-Host ''
    Write-Host 'Everything is ready to install. Nothing was changed (-CheckOnly).' -ForegroundColor Green
    exit 0
}

# ---- 2. Install

if (-not $hasVenv) {
    Invoke-Step 'Create .venv' $python.Exe @('-m', 'venv', $Venv)
}
if ($useCuda) {
    $torch = @("torch==$TorchVersion+$CudaBuild", '--index-url', "$TorchIndex/$CudaBuild")
} else {
    # A CUDA build that is already installed satisfies this, so it stays
    $torch = @("torch==$TorchVersion", '--index-url', "$TorchIndex/cpu")
}
Invoke-Step 'Install PyTorch' $VenvPython (@('-m', 'pip', 'install') + $torch)
$torchInstalled = Get-PackageVersion 'torch'

Invoke-Step 'Install the packages' $VenvPython @('-m', 'pip', 'install', '-r', (Join-Path $Root 'requirements.txt'))
Invoke-Step 'Install the epub2ear commands' $VenvPython @('-m', 'pip', 'install', '-e', $Root)

# ---- 3. Check the result

$torchAfter = Get-PackageVersion 'torch'
if (-not $torchAfter -or $torchAfter -ne $torchInstalled) {
    Stop-Install "installing the packages changed PyTorch from '$torchInstalled' to '$torchAfter'."
}
if ($useCuda -and $torchAfter -ne "$TorchVersion+$CudaBuild") {
    Stop-Install "PyTorch is '$torchAfter', not $TorchVersion+$CudaBuild."
}
Invoke-Step 'Check that the packages fit together' $VenvPython @('-m', 'pip', 'check')
Invoke-Step 'Check the server command' (Join-Path $Venv 'Scripts\epub2ear-server.exe') @('--help')

$cuda = Get-Output $VenvPython @('-I', '-c', 'import torch; print(torch.cuda.is_available())')
Write-Host ''
if ($cuda -ne 'True' -and $cuda -ne 'False') {
    Stop-Install ("PyTorch $torchAfter is installed but can't be loaded. To see why, run: " +
        '.venv\Scripts\python -c "import torch"')
}
Write-Host "Installed, with PyTorch $torchAfter." -ForegroundColor Green
if ($cuda -eq 'True') {
    Write-Host 'PyTorch can use the GPU.' -ForegroundColor Green
} elseif ($useCuda) {
    Write-Host ("Warning: PyTorch can't use this PC's NVIDIA GPU, so converting will be slow. Update the NVIDIA " +
        "driver. A GPU that is too old or too new for $CudaBuild won't work either.") -ForegroundColor Yellow
} else {
    Write-Host 'PyTorch runs on the CPU.'
}
Write-Host 'To start epub2ear, double-click start.bat.'
exit 0
