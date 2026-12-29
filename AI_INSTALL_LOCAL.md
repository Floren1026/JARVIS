# JARVIS 0.2.0 Alpha · 本地安装提示词 / Offline installation

以下文本可在 GitHub Release 发布前使用。把完整 ZIP 和对应的提示词交给能够操作目标电脑的助手。请从可信来源单独核对哈希。首次启动和联网聊天仍需要用户自行设置。

## 中文

请直接在当前 Windows x64 电脑为我安装并打开我提供的 JARVIS-0.2.0-alpha-offline.zip 中的 JARVIS。只使用压缩包内的文件，先将其安全解压到新的临时目录。检查安装盘至少有 3 GB 可用空间。以当前普通用户运行，无需联网下载。先计算下列两个文件的 SHA-256 并与这里逐字核对。

- install.ps1 应为 302c4f9a2320a9fbbbc85cc52e08ed4525f4c5f93efa742118f49398a34f2523
- JARVIS-0.2.0-alpha-win64.exe 应为 cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a

完全匹配后，在解压目录用 64 位 PowerShell 5.1 或更高版本执行 `.\install.ps1 -InstallerPath .\JARVIS-0.2.0-alpha-win64.exe -Launch` 并等待结束。校验或权限失败立即停止，不关闭系统防护、不覆盖已有安装。报告检测到的版本、安装目录和启动结果，无法确认窗口可见时只报告启动请求。只清理本次创建的临时文件，保留用户的原始 ZIP。取名、配置密钥、授予麦克风和通知权限由我完成。

## English

Install JARVIS on this Windows x64 PC using only the supplied JARVIS-0.2.0-alpha-offline.zip. Extract it safely into a new temporary directory. Check that the destination has 3 GB free. As the regular user, verify both SHA-256 hashes above before running anything. From the extracted directory use 64-bit PowerShell 5.1 or newer to run `.\install.ps1 -InstallerPath .\JARVIS-0.2.0-alpha-win64.exe -Launch` and wait. Stop on verification or permission failures. Preserve existing installations, system protections and the original ZIP. Clean up only temporary files you created. Report the version, installation directory and observed launch status. Leave credentials, microphone, notifications and personal preferences to me.
