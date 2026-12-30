# Component sources · 第三方组件

The JARVIS source tree and the bundled Windows installer have different contents. The installer includes dependencies and speech assets. The following links identify major upstream projects, not a license for JARVIS itself.

| Component | Usage and upstream source |
| --- | --- |
| Hermes Agent | [Pinned source](https://github.com/NousResearch/hermes-agent/tree/3470c4b9a7ad958cab67fdac4e20fc07449b2149) · MIT · agent runtime |
| Open-LLM-VTuber | [Original project](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber) · [included MIT notice](../jarvis/voice/LICENSE-Open-LLM-VTuber.txt) · sentence splitting adapted from v1.2.1 |
| Python | [CPython 3.14](https://www.python.org/downloads/source/) · see the packaged Python LICENSE.txt |
| PySide6 Essentials and Shiboken6 | [Qt for Python sources](https://code.qt.io/cgit/pyside/pyside-setup.git/) · [Qt source archives](https://download.qt.io/archive/qt/) · 6.12.1 in the alpha runtime · LGPL-3.0 option |
| SenseVoiceSmall | FunAudioLLM / FunASR, Alibaba Group · [original weights](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) · [model terms](https://github.com/QwenAudio/SenseVoice/blob/995f3f014d60436dd3f0272b1cad4daa6a46d35c/MODEL_LICENSE.md) · quantized ONNX model for local recognition |
| Silero VAD | [Silero models](https://github.com/snakers4/silero-vad) · v5 voice activity detection |
| sherpa-onnx | [Runtime and model packages](https://github.com/k2-fsa/sherpa-onnx) · local inference |
| MeloTTS and Kokoro | [MyShell MeloTTS](https://github.com/myshell-ai/MeloTTS) · [Kokoro v1.1 Chinese](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) · download identifiers and file digests in [install-voice.ps1](../install-voice.ps1) |
| edge-tts | [7.4.1 source](https://pypi.org/project/edge-tts/7.4.1/#files) · LGPL-3.0 and MIT · optional online synthesis |
| Python-SoXR | [1.2.0 source](https://pypi.org/project/soxr/1.2.0/#files) · LGPL-2.1 or later · audio resampling |

The installed runtime uses separate Python modules and shared libraries. Consult each component's license files under the installation directory, including package metadata in the respective .dist-info folders. The local database and saved connection are user data, separate from the software distribution.

主要第三方组件和模型的许可证见安装目录下各组件的许可文件。上表用于定位来源和版本，未对本项目另行指定开源许可证。
