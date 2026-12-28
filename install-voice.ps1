$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Force .runtime/speech | Out-Null
    function Install-SpeechModel($Name, $AssetId, $Hash) {
    $archive = ".runtime/speech/$Name.tar.bz2"
    if (!(Test-Path $archive) -or (Get-FileHash $archive).Hash -ne $hash) {
        Invoke-WebRequest -Uri "https://api.github.com/repos/k2-fsa/sherpa-onnx/releases/assets/$AssetId" -Headers @{Accept='application/octet-stream'} -OutFile $archive -TimeoutSec 600
    }
    if ((Get-FileHash $archive).Hash -ne $hash) { throw 'voice model archive checksum mismatch' }
    & .runtime/hermes-runtime/Scripts/python.exe -c "import tarfile,sys; tarfile.open(sys.argv[1]).extractall('.runtime/speech',filter='data')" $archive
    if ($LASTEXITCODE) { throw 'Cannot unpack voice model' }
    }
    Install-SpeechModel vits-melo-tts-zh_en 920487528 '826530766943389dad1512371db97997f51676922039268178105d79b5db8217'
    Install-SpeechModel kokoro-int8-multi-lang-v1_1 946901675 '6ea79a9e7384721688b715d0fd4075a057559ca98e82b17760ead993918c777c'
} finally { Pop-Location }
