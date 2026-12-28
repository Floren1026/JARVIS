param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference='Stop'
$target=(Resolve-Path -LiteralPath $InstallDir).Path
$testRoot=$PSScriptRoot
$project=Split-Path -Parent $testRoot
$hermes=Join-Path $project 'tests\check_hermes_stream.py'
if (!(Test-Path -LiteralPath "$target\.runtime\python\python.exe") -or !(Test-Path -LiteralPath "$target\JARVIS.exe")) {
    throw 'Select an installed JARVIS copy, not the development checkout'
}
Push-Location -LiteralPath $target
try {
    foreach ($script in 'check_install.py','check_launcher.py','check_upgrade.py') {
        $test=Join-Path $testRoot $script
        & '.runtime\python\python.exe' -E -s -B -X utf8 -c "import sys;exec(compile(open(sys.argv[1],encoding='utf8').read(),sys.argv[1],'exec'))" $test $hermes
        if ($LASTEXITCODE) { throw "Failed: $script" }
    }
} finally {
    Pop-Location
}
