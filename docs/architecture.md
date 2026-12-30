# Engineering guide · 工程指南

## Run from source

For the released client, use the [Windows installer](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha). To work on the UI in this branch, use Windows x64, Git, PowerShell, [uv](https://docs.astral.sh/uv/) and the Windows .NET Framework compiler. Run from the project root.

```powershell
.\install-client.ps1
.\JARVIS.exe
```

The bootstrap checks out the pinned Hermes revision in [install-hermes.ps1](../install-hermes.ps1), provisions Python 3.14 and installs the desktop dependencies. It downloads Melo and Kokoro by default. Microphone input also requires a compatible sherpa-onnx SenseVoiceSmall model and Silero VAD v5. Provide a directory containing `model.int8.onnx`, `tokens.txt`, `LICENSE` and `silero_vad_v5.onnx` with `.\install-client.ps1 -SpeechModel 'D:\Models\speech'`. The default installation directory of the released client also contains these files under `.runtime\speech`.

源码版的入口是项目根目录下生成的 JARVIS.exe。只修改 Python 代码时，退出桌宠后重新启动即可。修改启动器时再运行 build-launcher.ps1。安装版与源码版使用独立资料目录。请勿提交本地模型、用户配置、日志、API 凭据或打包缓存。

## Module map

| Directory | Responsibility | Extension point |
| --- | --- | --- |
| [core](../jarvis/core) | Local policy, data, reminders, learning | Put validation and durable state transitions here. Keep SQL inside this layer |
| [runtime](../jarvis/runtime) | Session, intent routing, plans and step outcomes | Route requests in session.py and keep execution state separate from view state |
| [engines](../jarvis/engines) | Model endpoints, Hermes, planning and vision adapters | Keep provider payloads and transport errors at the adapter boundary |
| [tools](../jarvis/tools) | Windows, browser, research and reminder operations | Register the tool in registry.py and map it to a capability in core/policy.py |
| [voice](../jarvis/voice) | Recognition, turn detection, synthesis and interruption | Check cancellation, late callbacks and private playback when changing backends |
| [ui/chat](../jarvis/ui/chat) | Header, tools, voice options, composer and welcome screen | Build the view in layout.py. Panel in ui/desktop.py owns the session, devices and callbacks |
| [ui/components](../jarvis/ui/components) | Stateless icons, press animations and segmented selection | No profile, service, networking or session dependencies |
| [ui/pages](../jarvis/ui/pages) | Control Center pages | Register a page with Center.add_page and add its icon. Notification polling lives in ui/inbox_monitor.py |
| [tests](../tests) | Isolated Python and Qt regression scenarios | Use temporary profiles, simulated services and explicit timeouts |
| [packaging](../packaging) | Offline installer assembly and installed-client checks | Build a separate release tag and verify each new binary before updating installer pins |

## Request lifecycle

```text
Keyboard / local ASR
        ↓
Desktop panel → session → local intent or model plan
                   ↓
            policy and confirmation
                   ↓
             tool → observation → next step or stop
                   ↓
             text output / optional speech
```

模型提出的操作仍需通过工具权限检查。新增工具时请覆盖拒绝、取消、目标不明确和失败后的行为。保持操作请求与已验证结果的区别。向控制中心增加页面时，先将数据逻辑放进 core，再通过界面事件调用。基础控件只负责展示和传递输入。

## Verification

```powershell
.\.runtime\hermes-runtime\Scripts\python.exe -X utf8 tests\run_desktop.py
.\.runtime\hermes-runtime\Scripts\python.exe -X utf8 -m tests.test_components
```

The first command runs 28 suites in separate processes with Qt offscreen. The second uses the current Qt platform to render synthetic previews into `.runtime`. Use Windows fonts for Chinese screenshots. Check minimum size, keyboard focus, IME composition and interrupted speech before release. Smoke tests do not validate real audio hardware or external model accounts.

构建、安装包校验和升级验收见[详细指南](../GUIDE.zh-CN.md)。重建发行包时请使用新的版本号并更新安装程序、启动器和提示词的哈希。不要覆盖已发布标签关联的二进制文件。
