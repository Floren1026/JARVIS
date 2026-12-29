# JARVIS · Personal agent for Windows

[简体中文](README.md) · English · [Install with an AI assistant](AI_INSTALL.md) · [Detailed guide in Chinese](GUIDE.zh-CN.md)

**0.2.0 Alpha · Windows x64 · Chinese-first voice and desktop controls**

JARVIS lives on your desktop. Talk or type to set reminders, ask questions and run a sequence of actions across Windows apps. [Hermes Agent](https://github.com/NousResearch/hermes-agent) handles model conversations and tools. Speech recognition, default speech synthesis and reminders run locally.

## Try a conversation

> **You**　帮我介绍一下多模态大模型的发展现状。 — Give me an overview of multimodal models.<br>
> **You**　再去 B 站找一个相关教程播放。 — Find a related tutorial on Bilibili and play it.<br>
> **You**　十分钟后提醒我做笔记。 — Remind me to take notes in ten minutes.

Connect a model for contextual follow-ups. Use the Chinese phrases above for local commands. Browser actions depend on permissions and page structure. You can review actions and answer follow-up questions in the chat panel. Keep the client running and the PC awake for timely reminders.

## What it can do

| Use case | How it works |
| --- | --- |
| Voice conversations | Continuous listening, sentence-by-sentence playback and interruption. Local SenseVoice recognition, Melo or Kokoro synthesis, and optional online Xiaoxiao speech |
| Reminders and briefings | One-time, daily, weekday and weekly reminders with replay, acknowledgement, advance alerts and optional daily briefings |
| Desktop control | Launch apps, open folders, switch windows and read a selected screen region. Restrict tools individually |
| Multi-step tasks | Plan the next action based on step results, ask for missing details and show progress. Try “自主执行，打开记事本，在新窗口写入明天上午讨论周报” to write a note in a new Notepad window |
| Memory and skills | Review, edit and delete saved preferences. Accept learning suggestions explicitly and save supported local workflows of two to five completed steps |
| Notification summaries | Opt in to local summaries of new Windows notification previews from selected apps, such as WeChat and Outlook. No full inbox access, chat history retrieval or automatic replies |
| Research | Ask for explanations in chat and optionally search arXiv abstracts. Check the freshness notice when live sources are unavailable |

## Install

Use Windows x64 with at least 3 GB free. The 678 MiB installer bundles Python and local speech models. Bring your own compatible model service for AI chat.

**With an AI assistant** — Give a desktop agent with GitHub access and local PowerShell execution the following instruction. See [AI_INSTALL.md](AI_INSTALL.md) for the full prompt and pinned hashes.

> Install and launch v0.2.0-alpha of https://github.com/Floren1026/JARVIS on this Windows PC. Read AI_INSTALL.md on main, use install.ps1 from the v0.2.0-alpha tag, verify the script and installer, and run the silent installation. Preserve existing installations. Stop and explain any verification or permission failure.

**Manual installation** — Download `JARVIS-0.2.0-alpha-win64.exe` from the [v0.2.0-alpha prerelease](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha), verify its [SHA-256](AI_INSTALL.md), then run it. This alpha is unsigned. Accept the repository invitation first. For automatic installation, sign in to GitHub CLI on the target PC with an account that has read access. Testers without repository access can request the offline ZIP and [offline prompt](AI_INSTALL_LOCAL.md) from the distributor.

### First run

1. Name your assistant or skip this step, preview a voice and keep step-by-step confirmation enabled. Ask “现在几点了” for the local time.
2. Click the model name below the chat box. Choose DeepSeek, OpenAI, a local server or a custom OpenAI-compatible endpoint. Enter credentials only in JARVIS. Tool use and planning depend on model support.
3. Select “连续对话” to start a voice conversation and grant microphone access when needed. Press `Ctrl+M` to interrupt speech or `Esc` to stop. Right-click the desktop companion to open Control Center.

## Privacy and maintenance

- The installed app stores user data in `%LOCALAPPDATA%\JARVIS\UserData`. Databases and logs can contain personal information. Credentials stay in memory by default. Saving an encrypted connection under your Windows account and reconnecting at startup are separate choices.
- Your model provider may receive prompts, transcripts, recent turns, enabled memories and background requests. Usage may incur charges. Online Xiaoxiao sends ordinary reply text to Microsoft. Optional paper searches send keywords to arXiv.
- Under Control Center → Maintenance (维护), check devices, copy a diagnostic summary or create an encrypted backup. Restore requires the original Windows account on the same PC. Backups are limited to 64 MB and exclude connection credentials, models and logs. Uninstalling preserves personal data.
- Before upgrading from 0.1.0, exit the companion and manually back up the entire user directory. The automatic script handles fresh installs only. Stopping a plan cannot undo actions already issued. Check the outcome of consequential tasks.

[Beta guide](packaging/内测指南.txt) · [Acceptance tests](packaging/验收记录-0.2.0.md) · [Source setup, architecture and credits](GUIDE.zh-CN.md)
