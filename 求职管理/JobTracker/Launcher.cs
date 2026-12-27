using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;

internal static class Launcher
{
    [STAThread]
    static void Main()
    {
        try
        {
            var folder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "JobTracker");
            if (!File.Exists(Path.Combine(folder, "app.py")))
                throw new Exception("请将启动器和 JobTracker 文件夹放在同一目录。");
            var user = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            var uv = Path.Combine(user, "Microsoft", "WinGet", "Links", "uv.exe");
            if (!File.Exists(uv)) {
                var packages = Path.Combine(user, "Microsoft", "WinGet", "Packages");
                if (Directory.Exists(packages))
                    foreach (var path in Directory.GetDirectories(packages,"astral-sh.uv_*")) {
                        var exe = Path.Combine(path, "uv.exe");
                        if (File.Exists(exe)) { uv = exe; break; }
                    }
            }
            if (!File.Exists(uv)) throw new Exception("未找到本机的 winget uv，请参阅使用说明。");
            var info = new ProcessStartInfo(uv, "run --offline --locked python -B app.py");
            info.WorkingDirectory = folder;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardError = true;
            info.StandardErrorEncoding = System.Text.Encoding.UTF8;
            info.EnvironmentVariables["PYTHONUTF8"] = "1";
            using (var proc = Process.Start(info)) {
                string error = proc.StandardError.ReadToEnd();
                proc.WaitForExit();
                if (proc.ExitCode != 0)
                    throw new Exception(error.Length > 1200 ? error.Substring(error.Length-1200) : error);
            }
        }
        catch (Exception ex) {
            MessageBox.Show(ex.Message, "Job Tracker", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
