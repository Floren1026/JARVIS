#requires -Version 5.1
# Fresh, per-user Windows install. Only the explicitly pinned binary can run.
[CmdletBinding()]
param(
    [string]$Repository = 'https://github.com/Floren1026/JARVIS',
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA 'Programs\JARVIS'),
    [string]$InstallerPath,
    [switch]$Launch,
    [switch]$NoDesktopIcon,
    [switch]$VerifyOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$version = '0.2.0'
$tag = "v$version-alpha"
$asset = "JARVIS-$version-alpha-win64.exe"
$expected = 'cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a'
$repo = $Repository.TrimEnd('/')
if ($repo -ne 'https://github.com/Floren1026/JARVIS') { throw 'Unexpected repository URL.' }
if ($env:OS -ne 'Windows_NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or ![Environment]::Is64BitProcess) {
    throw 'Run this script in 64-bit PowerShell on Windows x64.'
}
$registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.PersonalAgent.Alpha_is1'
function Get-JarvisDigest([string]$FileName) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($FileName)
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
        finally { $stream.Dispose() }
    } finally { $sha.Dispose() }
}
function Test-JarvisFiles([string]$Directory) {
    foreach ($relative in @('JARVIS.exe','.runtime\python\python.exe','jarvis\ui\desktop.py',
            '.runtime\speech\model.int8.onnx','.runtime\speech\silero_vad_v5.onnx')) {
        if (!(Test-Path -LiteralPath (Join-Path $Directory $relative) -PathType Leaf)) {
            throw "Incomplete installation. Missing $relative. No automatic repair attempted."
        }
    }
    $launcher = Join-Path $Directory 'JARVIS.exe'
    if ((Get-JarvisDigest $launcher) -ne 'FABBFF6F228AB810BECA376696BCF2BD873A3E3FFF089EC12822A3A521F51D5F') {
        throw 'Unexpected launcher. Do not launch until verified.'
    }
}
function Assert-JarvisSpace([string]$Directory, [long]$Required) {
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Directory))
    if ($drive.AvailableFreeSpace -lt $Required) { throw "Insufficient free space on $($drive.Name)" }
}
function Assert-JarvisDestination {
    if (Test-Path -LiteralPath $registry) { throw 'A registered installation already exists.' }
    if (Test-Path -LiteralPath $target) { throw "Destination already exists. Choose a new folder: $target" }
    $parent = [IO.DirectoryInfo]::new($target).Parent
    while ($null -ne $parent) {
        if ($parent.Exists -and (($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            (Test-Path -LiteralPath (Join-Path $parent.FullName '.git')))) {
            throw 'Choose a directory outside source trees and directory links.'
        }
        $parent = $parent.Parent
    }
}
if (!$VerifyOnly) {
    if (Test-Path -LiteralPath $registry) {
        $existing = Get-ItemProperty -LiteralPath $registry
        if ($existing.DisplayVersion -ne $version) {
            throw "Found version $($existing.DisplayVersion). Back up before changing versions. Nothing overwritten."
        }
        Test-JarvisFiles $existing.InstallLocation
        Write-Output "ALREADY_INSTALLED $version $($existing.InstallLocation)"
        return
    }
    if ($InstallDir -notmatch '^[A-Za-z]:\\[^":*?<>|/\x00-\x1f]+$' -or $InstallDir -match '[. ](\\|$)') {
        throw 'Use an absolute local Windows installation directory.'
    }
    $target = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
    if ($target.Length -lt 4) { throw 'Do not install at drive root.' }
    Assert-JarvisDestination
    Assert-JarvisSpace $target 3GB
}
$temp = $null
try {
    if ($InstallerPath) {
        $setup = (Get-Item -LiteralPath $InstallerPath).FullName
        if ([IO.Path]::GetExtension($setup) -ne '.exe') { throw 'Expected a local .exe installer.' }
    } else {
        Assert-JarvisSpace ([IO.Path]::GetTempPath()) 1GB
        $temp = Join-Path ([IO.Path]::GetTempPath()) ("jarvis-" + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $temp | Out-Null
        $setup = Join-Path $temp $asset
        $curl = Join-Path $env:SystemRoot 'System32\curl.exe'
        $downloaded = $false
        if (Test-Path -LiteralPath $curl) {
            & $curl -q --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 20 --retry 2 --max-time 1800 --output $setup "$repo/releases/download/$tag/$asset"
            $downloaded = ($LASTEXITCODE -eq 0)
        }
        if (!$downloaded) {
            $gh = Get-Command gh.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if (!$gh) { throw 'Release unavailable. Private repositories require an authorized GitHub CLI session.' }
            & $gh.Source release download $tag --repo $repo --pattern $asset --dir $temp --clobber
            if ($LASTEXITCODE) { throw 'Check release, GitHub permissions and network. Do not paste credentials into chat.' }
        }
    }
    $actual = Get-JarvisDigest $setup
    if ($actual -ne $expected) { throw 'Installer SHA-256 mismatch. Installation stopped.' }
    Write-Output "VERIFIED $asset $actual"
    if ($VerifyOnly) { return }
    Assert-JarvisDestination
    $options = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /TASKS="desktopicon" /DIR="' + $target + '"'
    if ($NoDesktopIcon) { $options = $options.Replace('/TASKS="desktopicon"','/TASKS="" /NOICONS') }
    $process = Start-Process -FilePath $setup -ArgumentList $options -WindowStyle Hidden -PassThru -Wait
    if ($process.ExitCode -ne 0) { throw "Installer failed with exit code $($process.ExitCode)." }
    $record = Get-ItemProperty -LiteralPath $registry
    if ($record.DisplayVersion -ne $version -or $record.InstallLocation.TrimEnd('\') -ne $target) {
        throw 'Installed version or location differs from requested values.'
    }
    Test-JarvisFiles $target
    Write-Output "INSTALLED $version $target"
    if ($Launch) {
        $app = Start-Process -FilePath (Join-Path $target 'JARVIS.exe') -WorkingDirectory $target -PassThru
        if ($app.WaitForExit(15000) -and $app.ExitCode -ne 0) { throw 'Launcher returned an error.' }
        Write-Output 'LAUNCH_REQUESTED'
    }
} finally {
    if ($temp) {
        $partial = Join-Path $temp $asset
        if (Test-Path -LiteralPath $partial -PathType Leaf) { Remove-Item -LiteralPath $partial -Force }
        [IO.Directory]::Delete($temp)
    }
}
