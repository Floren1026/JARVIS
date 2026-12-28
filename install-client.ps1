param([string]$SpeechModel, [switch]$SkipLocalTts)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .runtime\hermes-runtime\Scripts\python.exe)) { & .\install-hermes.ps1 }
$uv = if (Test-Path .runtime\bin\uv.exe) { "$PWD\.runtime\bin\uv.exe" } else { 'uv' }
$env:UV_SYSTEM_CERTS='true'
$env:UV_CACHE_DIR="$PWD\.runtime\cache"
& $uv pip install --python .runtime/hermes-runtime/Scripts/python.exe --target .runtime/client-libs PySide6-Essentials==6.12.1 sounddevice==0.5.6 sherpa-onnx==2.0.4 numpy==2.5.5
if($LASTEXITCODE){throw 'Client installation failed'}
& (Join-Path $PSScriptRoot 'build-launcher.ps1')
if ($SpeechModel) {
    New-Item -ItemType Directory -Force .runtime\speech | Out-Null
    foreach ($name in 'model.int8.onnx','tokens.txt','LICENSE') {
        Copy-Item -LiteralPath (Join-Path $SpeechModel $name) -Destination .runtime\speech
    }
}

& $uv pip install --python .runtime/hermes-runtime/Scripts/python.exe --target .runtime/automation playwright==1.66.0 winrt-Windows.Media.Ocr winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams winrt-Windows.Globalization winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.UI.Notifications.Management winrt-Windows.UI.Notifications winrt-Windows.ApplicationModel
if ($LASTEXITCODE) {throw 'Browser and OCR installation failed'}

& $uv pip install --python .runtime/hermes-runtime/Scripts/python.exe --target .runtime/voice-libs edge-tts==7.4.1 soundfile==0.14.0 soxr==1.2.0
if ($LASTEXITCODE) {throw 'Voice installation failed'}
if (!$SkipLocalTts) { & (Join-Path $PSScriptRoot 'install-voice.ps1') }
if ($SpeechModel -and (Test-Path (Join-Path $SpeechModel 'silero_vad_v5.onnx'))) {
    Copy-Item -LiteralPath (Join-Path $SpeechModel 'silero_vad_v5.onnx') -Destination .runtime\speech
}
if (!(Test-Path .runtime\speech\silero_vad_v5.onnx)) { Write-Warning 'Continuous voice requires .runtime\speech\silero_vad_v5.onnx' }
