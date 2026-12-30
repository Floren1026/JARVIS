# JARVIS

**面向 Windows 的个人智能助手** · [English](README.en.md) · [下载](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha) · [AI 安装指令](AI_INSTALL.md) · [开发指南](docs/architecture.md)

JARVIS 把中文语音对话、日程提醒和桌面工具放在同一个常驻客户端中。用户可以通过键盘或麦克风发出请求，在执行过程中补充信息、核对步骤或停止后续操作。应用通过 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 接入模型服务，本地命令和提醒可以独立运行。

| 版本 | 使用方式 |
| --- | --- |
| [v0.2.0-alpha](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha) | Windows x64 预发行安装包，含 Python 运行环境和本地语音模型，约 678 MiB |
| [main](https://github.com/Floren1026/JARVIS/tree/main) | 开发分支，包含下图中的新版界面与组件结构。已发布的 0.2.0 安装包仍使用原版界面 |

<p align="center">
  <img src="docs/images/chat.png" alt="桌面会话窗口与快捷操作" width="36%">
  <img src="docs/images/reminders.png" alt="控制中心的提醒创建、筛选与管理界面" width="61%">
</p>

## 安装与首次使用

准备一台 Windows x64 电脑，安装盘预留至少 3 GB。自动下载另需约 1 GB 临时空间。当前安装包未签名，请先核对散列值，保留系统安全提示。

**自动安装**　将下面的指令交给能在目标电脑运行 PowerShell 的 AI 助手。完整步骤和脚本校验值见 [AI_INSTALL.md](AI_INSTALL.md)。

> 请在本机安装并启动 https://github.com/Floren1026/JARVIS 的 v0.2.0-alpha。读取 main 分支的 AI_INSTALL.md，核验指定标签的脚本和安装包，执行静默安装并报告结果。保留已有安装和个人资料。

**手动安装**　从[预发行页面](https://github.com/Floren1026/JARVIS/releases/tag/v0.2.0-alpha) 下载 `JARVIS-0.2.0-alpha-win64.exe`，用 PowerShell 计算 SHA-256，与下方值核对后运行。升级 0.1.0 前请退出桌宠，手动备份整个用户目录。

```powershell
Get-FileHash .\JARVIS-0.2.0-alpha-win64.exe -Algorithm SHA256
```

```text
cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a
```

1. 启动后选择助手名称和声音，保留逐步确认。输入“现在几点了”验证本地命令。
2. 点击输入框下方的模型名称，配置 DeepSeek、OpenAI、本机服务或自定义 OpenAI 兼容接口。只在客户端输入凭据。文本连接成功后，工具调用与结构化规划仍取决于模型能力。
3. 点击“连续对话”并按需授权麦克风。按 `Ctrl+M` 可打断朗读，按 `Esc` 停止。右键桌宠打开控制中心，管理工具、记忆和通知权限。

## 功能与边界

| 模块 | 支持的操作 | 运行条件 |
| --- | --- | --- |
| 语音 | 连续收音、停顿检测、分句朗读、手动打断 | SenseVoiceSmall 本地识别，Melo 或 Kokoro 本地合成。可选在线晓晓，外放时可能产生回声 |
| 问答与调研 | 结合近期对话回答追问，可选检索 arXiv 摘要 | 需要模型服务。未检索时，回答可能缺少最新进展 |
| 桌面与浏览器 | 启动应用、打开文件夹、切换窗口、框选读屏、网页搜索 | 普通链接可用常用浏览器。网页控件自动化使用独立会话，可能需要重新登录 |
| 多步执行 | 分步规划、检查结果、请求补充、查看进度和停止 | 提交操作不代表目标已达成。停止后续步骤无法撤销已执行的操作 |
| 提醒与简报 | 单次、工作日、每日或每周提醒，支持提前通知、重播和确认收到 | 电脑需保持唤醒，客户端需运行。播报完成不代表用户已完成事项 |
| 记忆与技能 | 管理偏好、采纳学习建议、复用已完成的本地操作 | 支持特定的 2 至 5 步流程。记忆召回和学习可单独控制 |
| 消息汇总 | 在本机汇总所选应用的新 Windows 通知预览 | 需要系统授权。无法获取完整信箱和历史聊天，不会自动回复 |

例如，先说“自主执行，打开记事本，在新窗口写入明天上午讨论周报”，再说“查看执行进度”。如果系统无法唯一确定新窗口，助手会停止写入。更多示例见[操作手册](GUIDE.zh-CN.md)。

## 隐私与维护

- 安装版数据保存在 `%LOCALAPPDATA%\JARVIS\UserData`，源码版默认使用项目的 `.runtime`。数据库与日志可能包含私人内容，卸载保留用户资料。
- 连接凭据默认仅在本次运行中使用。用户可选用 Windows 账户加密保存，启动时自动验证需另行开启。
- 模型请求可能包含输入、语音转写、近期上下文、已启用的记忆和后台任务。在线晓晓会将普通回复文本发送给微软，论文检索会向 arXiv 发送关键词。第三方服务可能收费。
- “控制中心 → 维护”提供运行检查和加密备份。备份限 64 MB，需在本机原 Windows 账户恢复，不包含模型、密钥或日志。请勿在公开反馈中附上个人数据库、令牌或下载签名链接。

## 开发与验收

参阅[模块边界、源码启动与回归测试](docs/architecture.md)、[内测步骤](packaging/内测指南.txt)和 [0.2.0 验收记录](packaging/验收记录-0.2.0.md)。语音分句改编自 [Open-LLM-VTuber](jarvis/voice/LICENSE-Open-LLM-VTuber.txt)。相关组件和模型的来源见[第三方说明](docs/third-party.md)。
