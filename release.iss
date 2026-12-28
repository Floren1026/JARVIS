[Setup]
AppId=JARVIS.PersonalAgent.Alpha
AppName=JARVIS
AppVersion={#Version}
VersionInfoVersion={#Version}.0
DefaultDirName={localappdata}\Programs\JARVIS
DefaultGroupName=JARVIS
DisableProgramGroupPage=yes
AllowNoIcons=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=JARVIS-{#Version}-alpha-win64
SetupIconFile=.runtime\jarvis.ico
UninstallDisplayIcon={app}\JARVIS.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
RestartApplications=no
CloseApplications=no
DisableWelcomePage=no
DisableDirPage=no
UsePreviousAppDir=yes
SetupLogging=no

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"
Name: "autostart"; Description: "登录 Windows 时启动 JARVIS"; Flags: unchecked

[Files]
Source: "{#Stage}\.runtime\*"; DestDir: "{app}\.runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "jarvis\*.py"; DestDir: "{app}\jarvis"; Flags: ignoreversion recursesubdirs
Source: "jarvis\ui\tick.svg"; DestDir: "{app}\jarvis\ui"; Flags: ignoreversion
Source: "jarvis\tools\window_controls.ps1"; DestDir: "{app}\jarvis\tools"; Flags: ignoreversion
Source: "jarvis\voice\LICENSE-Open-LLM-VTuber.txt"; DestDir: "{app}\jarvis\voice"; Flags: ignoreversion
Source: "JARVIS.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "packaging\使用说明.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\JARVIS"; Filename: "{app}\JARVIS.exe"; WorkingDir: "{app}"
Name: "{group}\使用说明"; Filename: "{app}\使用说明.txt"
Name: "{userdesktop}\JARVIS"; Filename: "{app}\JARVIS.exe"; Tasks: desktopicon
Name: "{userstartup}\JARVIS"; Filename: "{app}\JARVIS.exe"; Tasks: autostart

[Run]
Filename: "{app}\JARVIS.exe"; Description: "启动 JARVIS"; Flags: postinstall nowait skipifsilent

[Messages]
SetupWindowTitle=安装 %1
WelcomeLabel1=欢迎安装 [name]
WelcomeLabel2=Windows 个人助手  ·  内测版 {#Version}%n%n本安装包含离线语音模型。使用 AI 聊天时需要连接自己的模型服务。%n%n请选择有足够空间的独立目录。升级前请先右键退出桌宠。
ButtonNext=下一步(&N) >
ButtonBack=< 上一步(&B)
ButtonCancel=取消
ButtonInstall=安装(&I)
ButtonFinish=完成
ButtonBrowse=浏览(&B)…
WizardSelectDir=安装位置
SelectDirDesc=选择 [name] 的安装目录。
SelectDirLabel3=程序与模型将安装在下方目录。请勿选择开发项目目录。
SelectDirBrowseLabel=单击「浏览」更改位置。
WizardSelectTasks=快捷方式
SelectTasksDesc=选择启动方式。
SelectTasksLabel2=可在安装后更改 Windows 启动设置。
WizardReady=准备安装
ReadyLabel1=现在可以安装 [name]。
ReadyLabel2a=单击「安装」开始，或返回检查设置。
WizardInstalling=正在安装
InstallingLabel=正在复制程序与本地语音模型，请稍候。
FinishedHeadingLabel=安装完成
FinishedLabelNoIcons=[name] 安装完成。
FinishedLabel=[name] 安装完成。右键桌宠打开控制中心。
[Code]
function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and (DirExists(WizardDirValue + '\.git') or FileExists(WizardDirValue + '\install-client.ps1')) then begin
    SuppressibleMsgBox('此处是源代码目录。请选择其他安装位置。', mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

