$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
python -m PyInstaller --noconfirm --onefile --windowed --name MSFS2020-Nav nav.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Get-FileHash -Algorithm SHA256 -LiteralPath .\dist\MSFS2020-Nav.exe
