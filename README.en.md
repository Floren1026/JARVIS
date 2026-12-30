# JARVIS

**Personal agent for Windows** · [简体中文](README.md) · [Download](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha) · [AI installation](AI_INSTALL.md) · [Development](docs/architecture.md)

JARVIS combines Chinese voice interaction, scheduled reminders and desktop tools in a resident Windows client. You can type or speak a request, supply missing details, review progress and stop pending steps. [Hermes Agent](https://github.com/NousResearch/hermes-agent) connects the client to a model service. Local commands and reminders work without a model connection.

| Version | Distribution |
| --- | --- |
| [v0.2.0-alpha](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha) | Windows x64 prerelease. The 678 MiB installer includes Python and local speech models |
| [main](https://github.com/Floren1026/JARVIS/tree/main) | Development branch. The screenshots show the redesigned client on this branch. The 0.2.0 installer retains the earlier interface |

<p align="center">
  <img src="docs/images/chat.png" alt="Chat window with local shortcuts" width="36%">
  <img src="docs/images/reminders.png" alt="Control Center with reminder creation and status filters" width="61%">
</p>

## Installation and first run

Use Windows x64 with at least 3 GB free on the destination drive. Allow another 1 GB for the temporary download. This prerelease is unsigned. Verify its digest and keep Windows security controls enabled.

**AI-assisted installation** — Give the following instruction to an assistant with permission to run PowerShell on the target PC. [AI_INSTALL.md](AI_INSTALL.md) contains the full procedure and script digest.

> Install and launch v0.2.0-alpha of https://github.com/Floren1026/JARVIS on this PC. Read AI_INSTALL.md on main, verify the tagged script and installer, run the silent installation and report the result. Preserve existing installations and personal data.

**Manual installation** — Download `JARVIS-0.2.0-alpha-win64.exe` from the [prerelease page](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha). Compare the SHA-256 output below before running the installer. To upgrade from 0.1.0, exit the desktop companion and back up the entire user directory first.

```powershell
Get-FileHash .\JARVIS-0.2.0-alpha-win64.exe -Algorithm SHA256
```

```text
cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a
```

1. Choose a name and voice, keep step-by-step confirmation enabled and type “现在几点了” to check the local clock. The interface and local commands are primarily Chinese.
2. Select the model below the input box. Configure DeepSeek, OpenAI, a local server or a custom OpenAI-compatible endpoint. Enter credentials only in the client. A successful text probe does not guarantee tool calling or structured planning support.
3. Select “连续对话” to start listening and grant microphone access when needed. Use `Ctrl+M` to interrupt playback and `Esc` to stop. Right-click the companion to manage tools, memory and notification permissions.

## Capabilities and limits

| Module | Supported behavior | Operational limits |
| --- | --- | --- |
| Speech | Continuous capture, pause detection, sentence playback and interruption | Local SenseVoiceSmall recognition and Melo or Kokoro synthesis. Xiaoxiao is optional and online. Speakers may cause echo |
| Research | Contextual follow-ups and optional arXiv abstract retrieval | Requires a model service. Answers without retrieval may be out of date |
| Desktop and browser | Open apps and folders, switch windows, read a screen region and search sites | Regular links can use your preferred browser. Web control automation uses a separate session that may require sign-in |
| Multi-step execution | Plan actions, check results, ask for clarification, show progress and stop | An accepted request does not prove the outcome. Stopping cannot undo actions already issued |
| Reminders | One-time, weekday, daily and weekly schedules, advance alerts, replay and acknowledgement | Keep the PC awake and client running. Playback does not establish task completion |
| Memory and skills | Manage preferences, accept learning suggestions and reuse completed local workflows | Skills support selected workflows of two to five steps. Recall and learning are separately configurable |
| Notification summaries | Summarize new Windows notification previews from selected apps locally | Requires permission. No full inbox access, historical chat retrieval or automatic replies |

For example, “自主执行，打开记事本，在新窗口写入明天上午讨论周报” requests a note in a new Notepad window. Ask “查看执行进度” to inspect the steps. If the new window cannot be identified unambiguously, JARVIS stops before typing. See the [Chinese user guide](GUIDE.zh-CN.md) for additional examples.

## Privacy and maintenance

- Installed profiles live in `%LOCALAPPDATA%\JARVIS\UserData`. Source builds default to `.runtime`. Databases and logs may contain private content. Uninstalling preserves user data.
- Credentials are session-only by default. Windows account encryption and automatic validation at startup are separate opt-ins.
- Your model provider may receive input, transcripts, recent context, enabled memories and background requests. Online Xiaoxiao sends ordinary reply text to Microsoft. Paper searches send keywords to arXiv. Third-party fees may apply.
- Control Center → Maintenance (维护) provides diagnostics and encrypted backups. Restore requires the original Windows account on the same PC. The 64 MB backup limit excludes models, credentials and logs. Keep databases, tokens and signed download links out of public reports.

## Development and testing

See [architecture, source setup and regression tests](docs/architecture.md), the [pilot guide](packaging/内测指南.txt) and the [0.2.0 acceptance report](packaging/验收记录-0.2.0.md). Sentence segmentation adapts code from [Open-LLM-VTuber](jarvis/voice/LICENSE-Open-LLM-VTuber.txt). See [third-party notices](docs/third-party.md) for component and model sources.
