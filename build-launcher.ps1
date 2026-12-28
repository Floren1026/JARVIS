# Rebuild the Windows GUI entry point in place. No administrator rights needed.
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if (!(Test-Path -LiteralPath $compiler)) {
        $compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
    }
    if (!(Test-Path -LiteralPath $compiler)) {
        throw 'Windows .NET Framework C# compiler not found.'
    }
    & .\.runtime\hermes-runtime\Scripts\python.exe -X utf8 -m jarvis.ui.launcher_icon
    if ($LASTEXITCODE) { throw 'Failed to export the JARVIS icon.' }
    & $compiler /nologo /target:winexe /optimize+ /codepage:65001 /reference:System.Windows.Forms.dll /win32icon:.runtime\jarvis.ico /out:JARVIS.exe jarvis\ui\Launcher.cs
    if ($LASTEXITCODE) { throw 'Could not build JARVIS.exe. Close the launcher and retry.' }
} finally {
    Pop-Location
}

