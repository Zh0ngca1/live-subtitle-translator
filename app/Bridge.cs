// Native messaging on Windows. No shell, no open socket, no admin rights.
// Only the fixed extension origin is passed to the Python host.
using System;
using System.IO;
using System.Diagnostics;
using System.Threading;
class Bridge {
    static void Pump(Stream input, Stream output) {
        var buffer = new byte[16384];
        int length;
        while ((length = input.Read(buffer, 0, buffer.Length)) > 0) {
            output.Write(buffer, 0, length);
            output.Flush();
        }
    }
    public static int Main(string[] args) {
        const string Origin = "chrome-extension://ccmoabknaggkdaekphicedipnolfafkj/";
        if (args.Length == 0 || args[0] != Origin) return 2;
        var here = AppDomain.CurrentDomain.BaseDirectory;
        var exe = Path.Combine(here, @"..\.venv\Scripts\python.exe");
        var info = new ProcessStartInfo(exe, "-I -B -u -X utf8 service.py " + Origin) {
            WorkingDirectory = here, UseShellExecute = false,
            RedirectStandardInput = true, RedirectStandardOutput = true, CreateNoWindow = true
        };
        using (var worker = Process.Start(info)) {
            var stdin = worker.StandardInput.BaseStream;
            var thread = new Thread(delegate() {
                try { Pump(Console.OpenStandardInput(), stdin); }
                catch (IOException) {} catch (ObjectDisposedException) {}
                finally { try { stdin.Close(); } catch (IOException) {} }
            });
            thread.IsBackground=true;
            thread.Start();
            try { Pump(worker.StandardOutput.BaseStream,Console.OpenStandardOutput()); }
            catch (IOException) {}
            finally {
                try { stdin.Close(); } catch (IOException) {}
                if (!worker.WaitForExit(5000)) worker.Kill();
            }
            return worker.ExitCode;
        }
    }
}
