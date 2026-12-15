$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    python -m venv --without-pip .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}
python -m pip --python .venv\Scripts\python.exe install --index-url https://pypi.org/simple -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    if (-not (Test-Path -LiteralPath '.tools\node-path.txt')) {
        python scripts/install_node.py
        if ($LASTEXITCODE -ne 0) { throw 'Portable Node installation failed.' }
    }
    $nodeDirectory = Get-Content -LiteralPath '.tools\node-path.txt'
    $env:PATH = "$nodeDirectory;$env:PATH"
}
npm.cmd --prefix frontend ci --offline=false
if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
Write-Host 'Setup complete. Add your Azure key to .env, then run .\start.ps1'

