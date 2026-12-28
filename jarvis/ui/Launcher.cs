// A Windows GUI entry point. The desktop client and its console helpers share
// one windowless console. GUI programs opened by the user keep their own windows.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class JarvisLauncher
{
    [STAThread]
    private static int Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string runtime = Path.Combine(root, @".runtime\python\python.exe");
        bool packaged = File.Exists(runtime);
        var start = new ProcessStartInfo {
            FileName = packaged ? runtime : Path.Combine(root, @".runtime\hermes-runtime\Scripts\python.exe"),
            WorkingDirectory = root,
            Arguments = (packaged ? "-E -s -B " : "") + "-X utf8 -m jarvis.ui.desktop",
            UseShellExecute = false,
            CreateNoWindow = true
        };
        if (!File.Exists(start.FileName) ||
            !Directory.Exists(Path.Combine(root, @".runtime\client-libs\PySide6")) ||
            !File.Exists(Path.Combine(root, @"jarvis\ui\desktop.py")))
            return Report(packaged ? "桌面文件不完整，请重新安装 JARVIS。" : "找不到桌面客户端或运行环境。请将 JARVIS.exe 留在项目目录，并运行 install-client.ps1 完成安装。");

        try
        {
            using (Process client = Process.Start(start))
            {
                if (client == null || (client.WaitForExit(10000) && client.ExitCode != 0))
                    return Report(packaged ? "JARVIS 启动失败，请检查磁盘空间和用户目录权限，必要时重新安装。" : "客户端启动失败。请在项目目录运行 start-client.bat debug 查看错误详情。");
            }
            return 0;
        }
        catch (Exception error)
        {
            return Report("无法启动客户端。\n" + error.Message);
        }
    }

    private static int Report(string text)
    {
        MessageBox.Show(text, "JARVIS", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }
}

