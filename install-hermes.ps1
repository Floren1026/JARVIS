$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:UV_CACHE_DIR="$PWD\.runtime\cache"
$env:UV_PYTHON_INSTALL_DIR="$PWD\.runtime\python"
$env:UV_PROJECT_ENVIRONMENT="$PWD\.runtime\hermes-runtime"
$env:UV_SYSTEM_CERTS='true'
$uv = if (Test-Path .runtime\bin\uv.exe) { "$PWD\.runtime\bin\uv.exe" } else { 'uv' }
$source = '.runtime/hermes-agent'
$revision = '3470c4b9a7ad958cab67fdac4e20fc07449b2149'
if (!(Test-Path $source)) {
    git init $source
    if ($LASTEXITCODE) { throw 'git init failed' }
    git -C $source fetch --depth 1 https://github.com/NousResearch/hermes-agent.git $revision
    if ($LASTEXITCODE) { throw 'Hermes download failed' }
    git -C $source checkout --detach FETCH_HEAD
}
if ((git -C $source rev-parse HEAD) -ne $revision) { throw 'Unexpected Hermes revision' }
& $uv sync --directory $source --python 3.14 --frozen --no-dev
if ($LASTEXITCODE) { throw 'Hermes installation failed' }
