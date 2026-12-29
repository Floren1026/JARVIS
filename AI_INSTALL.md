# 交给 AI 安装 JARVIS · Install with an AI assistant

适用于能访问 GitHub、下载文件并在目标 Windows 电脑上执行命令的 AI 助手。复制下方整段即可。安装完成后由用户自行取名、选择模型和授权。私有仓库需已有读取权限。请从可信渠道获取本提示词，校验值不能替代发布者签名。

## 中文提示词

```text
请直接在我当前的 Windows x64 电脑安装并启动 JARVIS。请实际执行并验证，勿只给我操作教程。此次只授权安装这个版本和打开首次设置界面。

仓库 https://github.com/Floren1026/JARVIS
版本 v0.2.0-alpha
install.ps1 的 SHA-256 为 302c4f9a2320a9fbbbc85cc52e08ed4525f4c5f93efa742118f49398a34f2523
安装包 JARVIS-0.2.0-alpha-win64.exe 的 SHA-256 为 cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a

1. 检查自己是否能在目标电脑运行 64 位 PowerShell 5.1 或更高版本。确认系统是 Windows x64，安装盘至少有 3 GB 空间，临时盘有 1 GB。用当前普通用户执行。版本未签名，若系统或平台要求用户批准，请保留该流程。
2. 仅从上述仓库的指定标签读取 install.ps1。公开仓库可将 https://raw.githubusercontent.com/Floren1026/JARVIS/v0.2.0-alpha/install.ps1 按原始字节下载到新建临时目录。私有仓库用已授权的 GitHub CLI 或连接器获取相同文件，保留 LF 换行。私有发行包需已登录且有读取权限的 GitHub CLI。不得在聊天中索要或显示令牌、临时签名链接或完整网络错误日志。
3. 使用 Get-FileHash -Algorithm SHA256 或等效本地工具核对脚本与上方哈希。检查脚本中的仓库、版本和安装包哈希也完全匹配，再在该目录执行 .\install.ps1 -Repository 'https://github.com/Floren1026/JARVIS' -Launch 。脚本自动下载 Release 安装包、校验、静默安装和检查结果。私有仓库首次公开下载返回 404 时，脚本会自动转用 gh。等待整个进程结束，再检查退出码和最终输出。若系统已为 GitHub 配置代理且命令行未继承，可仅对本次进程沿用该代理，保留绕过列表和已有网络策略。不要把网络内容直接交给解释器，不绕过系统策略，不关安全软件，不装其他依赖。
4. INSTALLED 表示安装成功。核对输出的目录、JARVIS.exe 和版本。LAUNCH_REQUESTED 仅表示请求启动，能看到窗口才报告可见。ALREADY_INSTALLED 表示已有同版，保留现状。已有其他版本、下载或校验失败、无访问权限时停止并说明具体原因，不覆盖、不降级、不换第三方下载地址。
5. 清理仅由本次创建的临时文件，报告版本、安装位置、校验及启动结果。不要读取用户数据、填写密钥、启用开机启动、授权麦克风或通知。告诉我首次设置时可先问“现在几点了”测试本地功能。
```

## English prompt

```text
Install and launch JARVIS on my current Windows x64 PC. Perform and verify the installation yourself. My authorization covers only this release and opening its first-run UI.

Repository https://github.com/Floren1026/JARVIS
Tag v0.2.0-alpha
SHA-256 of install.ps1 is 302c4f9a2320a9fbbbc85cc52e08ed4525f4c5f93efa742118f49398a34f2523
SHA-256 of JARVIS-0.2.0-alpha-win64.exe is cc732693ad525989f5653dbab9e8355721ef99493c257dd0f18cfc01c11e595a

1. Check for local execution access, Windows x64, 64-bit PowerShell 5.1 or newer, 3 GB free on the destination drive and 1 GB for temporary files. Use my regular Windows account. This alpha is unsigned. Respect OS and agent approval prompts.
2. Download the exact bytes of https://raw.githubusercontent.com/Floren1026/JARVIS/v0.2.0-alpha/install.ps1 into a fresh temporary directory. For a private repository, fetch that file at the same tag via an authorized GitHub CLI or connector, preserving LF endings. Private assets require an authorized GitHub CLI session. Do not request or display credentials, signed URLs or raw network error logs.
3. Check the script with Get-FileHash -Algorithm SHA256 or an equivalent local tool against the pin above. Confirm it targets the stated repository, tag and installer hash. Only then run .\install.ps1 -Repository 'https://github.com/Floren1026/JARVIS' -Launch from that directory and wait. It downloads the Release asset, verifies its hash, installs silently and checks the result. An initial 404 on a private release triggers a gh fallback. Wait for the final exit code and output. If the shell did not inherit an existing system proxy for GitHub, use that proxy only for this process and honor existing exclusions and network policy. Never pipe downloads to an interpreter, bypass system policy, disable security tools or install unrelated dependencies.
4. For INSTALLED, verify the reported directory, JARVIS.exe and version. LAUNCH_REQUESTED indicates a launch request only. Report a visible window only if observed. For ALREADY_INSTALLED leave the existing copy alone. Stop on other versions, missing access, unavailable downloads or mismatched hashes. Do not overwrite, downgrade or use mirrors.
5. Clean up only temporary files you created. Report version, location, verification and launch status. Leave credentials, startup, microphone, notification access and personal settings to me. Suggest asking “现在几点了” to test local time.
```

## 运行说明 · Operator notes

- 默认安装位置为 `%LOCALAPPDATA%\Programs\JARVIS`。可传入 `-InstallDir 'D:\Apps\JARVIS'` 指定尚不存在的目录。默认创建桌面快捷方式。传入 `-NoDesktopIcon` 可跳过。
- For an authorized private release the script falls back to `gh release download` when the public URL fails. A connector with file access alone might lack access to release binaries.
- 若已有可信来源的安装包，使用 `-InstallerPath` 传入本地 EXE 路径，同样强制校验。仅验证下载内容时使用 `-VerifyOnly`，不会安装或启动。
- The default installation path is per-user. Use `-InstallDir` for a new local folder, `-NoDesktopIcon` to skip shortcuts, `-InstallerPath` for an existing installer or `-VerifyOnly` to check the package without running it.

### 私有仓库取回原始脚本 · Fetch the tagged script without changing its bytes

在新建的空白临时目录中执行。此步只保存脚本，哈希匹配后再按上方提示词继续。

Run in a fresh empty directory. This step only saves the script. Verify the hash above before continuing.

```powershell
$data = gh api 'repos/Floren1026/JARVIS/contents/install.ps1?ref=v0.2.0-alpha' --jq '.content'
if ($LASTEXITCODE -ne 0) { throw 'Check repository access and GitHub CLI login.' }
$path = Join-Path (Get-Location).Path 'install.ps1'
if (Test-Path -LiteralPath $path) { throw 'Choose an empty directory.' }
[IO.File]::WriteAllBytes($path, [Convert]::FromBase64String(($data -join '')))
Get-FileHash -LiteralPath $path -Algorithm SHA256
```
