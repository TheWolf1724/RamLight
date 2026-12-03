# R A M L I G H T  -  genera el exe y el instalador
# Autor: TheWolf1724
# Requiere PyInstaller (pip install -r requisitos-construccion.txt) e Inno Setup 6.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'

$version = (Select-String -Path ramlight.py -Pattern '^VERSION = "(.+)"').Matches[0].Groups[1].Value
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'No se encuentra Inno Setup 6 (winget install JRSoftware.InnoSetup).' }

$licencia = Join-Path (python -c "import sys; print(sys.base_prefix)") 'LICENSE.txt'
if (-not (Test-Path -LiteralPath $licencia)) { throw "No está la licencia de Python: $licencia" }

# PyInstaller escribe su progreso por stderr: se juzga por el código de salida.
$ErrorActionPreference = 'Continue'
python -m PyInstaller --noconfirm --clean --windowed --log-level WARN --name RamLight `
    --specpath build --icon "$PSScriptRoot\recursos\ramlight.ico" `
    --add-data "$PSScriptRoot\recursos;recursos" ramlight.py
if ($LASTEXITCODE) { throw "PyInstaller ha fallado ($LASTEXITCODE)." }
& $iscc /Qp "/DVersion=$version" "/DLicenciaPython=$licencia" instalador.iss
if ($LASTEXITCODE) { throw "Inno Setup ha fallado ($LASTEXITCODE)." }
Write-Host "Instalador: $PSScriptRoot\dist\RamLight-$version-instalador.exe"
