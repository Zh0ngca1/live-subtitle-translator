// Windows x64, .NET Framework 4.8. Menu-only app. Never start capture on launch.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

sealed class PanelWindow : Form {
    readonly Label text=new Label();
    readonly List<string> rows=new List<string>();
    readonly List<long> ends=new List<long>();
    readonly Stopwatch time=Stopwatch.StartNew();
    readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
    string tip="";
    long until;
    bool important;
    public bool AtTop;
    public int SizeInPoints=19;
    public Rectangle Area=Screen.PrimaryScreen.WorkingArea;
    protected override bool ShowWithoutActivation {get{return true;}}
    protected override CreateParams CreateParams {
        get { var p=base.CreateParams; p.ExStyle|=0x080800A0;return p; }
    }
    public PanelWindow() {
        FormBorderStyle=FormBorderStyle.None; StartPosition=FormStartPosition.Manual;
        TopMost=true;ShowInTaskbar=false;Opacity=.91;BackColor=Color.FromArgb(19,26,30);
        text.ForeColor=Color.White;text.TextAlign=ContentAlignment.MiddleCenter;
        text.Dock=DockStyle.Fill; text.UseMnemonic=false;Controls.Add(text);
        timer.Tick+=delegate{DrawRows();};
    }
    public void ClearRows() {
        timer.Stop();rows.Clear();ends.Clear();tip="";until=0;Hide();text.Text="";
    }
    public void Notice(string s,bool keep) {
        tip=s;important=keep;until=time.ElapsedMilliseconds+(keep?3000:2000);DrawRows();
    }
    public void AddLine(string s) {
        if(String.IsNullOrWhiteSpace(s))return;
        if(!important)tip="";
        if(rows.Count>=6){rows.RemoveAt(2);ends.RemoveAt(2);}
        rows.Add(s);ends.Add(0);DrawRows();
    }
    Font custom;
    public void DrawRows() {
        timer.Stop();
        long now=time.ElapsedMilliseconds;
        var lines=new List<string>();
        if(now<until && tip!="")lines.Add(tip);
        for(int i=ends.Count-1;i>=0;i--)if(ends[i]!=0 && ends[i]<=now) {
            rows.RemoveAt(i);ends.RemoveAt(i);
        }
        long next=lines.Count>0?until:long.MaxValue;
        for(int i=0;i<Math.Min(2,rows.Count);i++) {
            if(ends[i]==0)ends[i]=now+Math.Min(9000,Math.Max(2300,1550+185*rows[i].Length));
            lines.Add(rows[i]);next=Math.Min(next,ends[i]);
        }
        if(lines.Count==0){Hide();text.Text="";return;}
        int size=rows.Count>0?SizeInPoints:13;
        if(custom==null || custom.Size!=size) {
            Font old=custom;custom=new Font("Microsoft YaHei UI",size,FontStyle.Bold);
            text.Font=custom;if(old!=null)old.Dispose();
        }
        text.Text=String.Join("\n",lines);
        int limit=(int)(Area.Width*.84);
        Size box=TextRenderer.MeasureText(text.Text,text.Font,new Size(limit,2400),TextFormatFlags.WordBreak|TextFormatFlags.NoPrefix);
        int width=Math.Min(limit+32,box.Width+32), height=box.Height+24;
        int y=AtTop?Area.Top+Area.Height/14:Area.Bottom-Area.Height/14-height;
        Bounds=new Rectangle(Area.Left+(Area.Width-width)/2,y,width,height);
        if(!Visible)Show();
        timer.Interval=Math.Max(10,(int)(next-now));timer.Start();
    }
    protected override void Dispose(bool disposing) {
        if(disposing){timer.Dispose();if(custom!=null)custom.Dispose();}
        base.Dispose(disposing);
    }
}

sealed class Listen {
    public readonly int Pid;
    public readonly string Name;
    readonly ManualResetEvent cancel=new ManualResetEvent(false);
    public Action<string,string> Deliver;
    public Listen(int pid,string name) {Pid=pid;Name=name;}
    public void Stop(){cancel.Set();}
    public void Start(){
        var thread=new Thread(Run){IsBackground=true};
        thread.SetApartmentState(ApartmentState.MTA);thread.Start();
    }
    static ProcessStartInfo Bridge(bool check) {
        string home=AppDomain.CurrentDomain.BaseDirectory;
        return new ProcessStartInfo(Path.GetFullPath(Path.Combine(home,@"..\.venv\Scripts\python.exe")),
           "-I -B -u -X utf8 Source\\bridge.py"+(check?" --check-pipe":"")) {
           WorkingDirectory=home,UseShellExecute=false,CreateNoWindow=true,
           RedirectStandardOutput=true,RedirectStandardInput=true,StandardOutputEncoding=Encoding.UTF8
        };
    }
    // Mark the byte boundary before any PCM. Some .NET Framework versions
    // write an encoding preamble even when using the underlying stream.
    static Stream BeginAudio(Process child) {
        var sink=child.StandardInput.BaseStream;
        byte[] header=Encoding.ASCII.GetBytes("S16L");
        sink.Write(header,0,header.Length);
        sink.Flush();
        return sink;
    }
    public static bool CheckPipe() {
        using(var child=Process.Start(Bridge(true))) {
            var sink=BeginAudio(child);
            byte[] block=new byte[2048];
            for(int i=0;i<block.Length;i++)block[i]=(byte)(i&255);
            sink.Write(block,0,block.Length);
            child.StandardInput.Close();
            if(!child.WaitForExit(10000)){child.Kill();return false;}
            return child.ExitCode==0;
        }
    }
    void Run() {
        var child=new Process {StartInfo=Bridge(false)};
        var ready=new ManualResetEvent(false);
        bool launched=false;
        var json=new JavaScriptSerializer();
        child.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e) {
            if(e.Data==null){cancel.Set();return;}
            try {
                var data=json.Deserialize<Dictionary<string,object>>(e.Data);
                string kind=(string)data["type"];
                if(kind=="ready")ready.Set();
                else Deliver(kind,(string)data["text"]);
            } catch(Exception){cancel.Set();}
        };
        try {
            child.Start();launched=true;child.BeginOutputReadLine();
            int index=WaitHandle.WaitAny(new WaitHandle[]{cancel,ready},30000);
            if(index==1) {
                if(Pid!=0)using(var target=Process.GetProcessById(Pid)) {
                    if(!String.Equals(target.ProcessName,Name,StringComparison.OrdinalIgnoreCase))
                        throw new InvalidOperationException();
                }
                OutputAudio.Run(BeginAudio(child),Pid,cancel,delegate{Deliver("ready","");});
            } else if(index==WaitHandle.WaitTimeout)Deliver("error","启动超时，请检查本机模型");
        } catch(TimeoutException){Deliver("error","没有收到声音，已停止");}
        catch(Exception) {Deliver("error",Pid==0?"启动失败，请检查播放设备和本机安装":"无法接收该应用的声音，已停止");}
        finally {
            if(launched) {
                try {child.StandardInput.Close();} catch(Exception){}
                try {if(!child.WaitForExit(6000))child.Kill();child.WaitForExit();}catch(Exception){}
            }
            child.Dispose();ready.Dispose();
            Deliver("exit","听译已结束");
        }
    }
}

sealed class Tray : ApplicationContext {
    const string All="全部系统声音", LoginKey=@"Software\Microsoft\Windows\CurrentVersion\Run";
    const string LoginName="LiveSubtitleTranslator";
    readonly string prefs=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"preferences.json");
    readonly PanelWindow panel=new PanelWindow();
    readonly NotifyIcon icon=new NotifyIcon();
    readonly ContextMenuStrip menu=new ContextMenuStrip();
    readonly Icon idle=MakeIcon(false), active=MakeIcon(true);
    readonly bool single=SupportsProcess();
    Listen session;
    bool remember=true;
    string saved="";
    [DllImport("user32.dll")]static extern bool DestroyIcon(IntPtr handle);
    [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
    static Icon MakeIcon(bool on) {
        using(var bitmap=new Bitmap(32,32))
        using(var g=Graphics.FromImage(bitmap))
        using(var f=new Font("Microsoft YaHei UI",15,FontStyle.Bold)) {
            g.Clear(on?Color.Teal:Color.FromArgb(61,75,89));
            TextRenderer.DrawText(g,"译",f,new Rectangle(0,0,32,32),Color.White,
                 TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
            var ptr=bitmap.GetHicon();
            try {using(var i=Icon.FromHandle(ptr))return (Icon)i.Clone();} finally {DestroyIcon(ptr);}
        }
    }
    static bool SupportsProcess() {
        int build;
        return Int32.TryParse(Convert.ToString(Registry.GetValue(
            @"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion","CurrentBuildNumber","0")),out build)
            && build>=20348;
    }
    static Dictionary<string,int> Windows() {
        var hosts=new Dictionary<string,int>(StringComparer.OrdinalIgnoreCase);
        int me=Process.GetCurrentProcess().Id;
        foreach(var p in Process.GetProcesses())using(p) {
            try {
                if(p.MainWindowHandle!=IntPtr.Zero && p.Id!=me)
                    hosts[p.ProcessName]=p.Id;
            } catch(Exception){}
        }
        return hosts;
    }
    void Save() {
        try {
            var config=new Dictionary<string,object>{{"remember",remember},{"app",remember?saved:""}};
            File.WriteAllText(prefs,new JavaScriptSerializer().Serialize(config),Encoding.UTF8);
        } catch(IOException) {panel.Notice("应用偏好无法保存",false);}
        catch(UnauthorizedAccessException) {panel.Notice("应用偏好无法保存",false);}
    }
    void Stop() {
        var old=session;session=null;
        if(old!=null)old.Stop();
        panel.ClearRows();icon.Icon=idle;icon.Text="随声字幕 · 左键开始，右键设置";
    }
    void Start(int pid,string name,string missing) {
        Stop();panel.Area=Screen.FromPoint(Cursor.Position).WorkingArea;
        saved=remember && pid!=0?name:"";Save();
        var run=new Listen(pid,name);
        session=run;icon.Icon=active;icon.Text="随声字幕 · 正在准备，点一下取消";
        run.Deliver=delegate(string kind,string message) {
            try {panel.BeginInvoke((Action)delegate {
                if(session!=run)return;
                if(kind=="ready") {
                    string hint="听译中 · "+name+" · 点击停止";
                    icon.Text=hint.Substring(0,Math.Min(62,hint.Length));
                    panel.Notice(missing==""?"已开启 · "+name:"未找到「"+missing+"」，已切换为默认的全部系统声音",missing!="");
                } else if(kind=="cue")panel.AddLine(message);
                else if(kind=="warning")panel.Notice(message,false);
                else {Stop();panel.Notice(message,false);}
            });} catch(InvalidOperationException){}
        };
        run.Start();
    }
    void Toggle() {
        if(session!=null){Stop();return;}
        string missing="";
        if(remember && saved!="") {
            if(!single){panel.Notice("这台电脑不支持单应用听译，请手动选择全部系统声音",false);return;}
            int pid;
            if(Windows().TryGetValue(saved,out pid)){Start(pid,saved,"");return;}
            // A background player may not have a visible window. Do not widen scope if it exists.
            var candidates=Process.GetProcessesByName(saved);
            try {
                if(candidates.Length>0){Start(candidates[0].Id,saved,"");return;}
            } finally {foreach(var p in candidates)p.Dispose();}
            missing=saved;
        }
        Start(0,All,missing);
    }
    ToolStripMenuItem Item(string label,Action action) {
        var item=new ToolStripMenuItem(label);
        item.Click+=delegate{action();};menu.Items.Add(item);return item;
    }
    static void Login(bool enabled) {
        using(var reg=Registry.CurrentUser.CreateSubKey(LoginKey)) {
            if(enabled)reg.SetValue(LoginName,"\""+Application.ExecutablePath+"\"");
            else reg.DeleteValue(LoginName,false);
        }
    }
    void Populate() {
        while(menu.Items.Count>0) {var old=menu.Items[0];menu.Items.RemoveAt(0);old.Dispose();}
        Item(session!=null?"停止听译":"开始听译 · "+(saved!=""?saved:All),Toggle);
        if(saved!="" || (session!=null && session.Pid!=0))
            Item("切回全部系统声音",delegate{Start(0,All,"");});
        var apps=new ToolStripMenuItem(single?"只听某个应用":"只听某个应用（需 Windows 11 或更新版本）");
        apps.Enabled=single;menu.Items.Add(apps);
        if(single) {
            foreach(var pair in Windows()) {
                var win=pair;
                apps.DropDownItems.Add(win.Key.Replace("&","&&"),null,delegate{Start(win.Value,win.Key,"");});
            }
            if(apps.DropDownItems.Count==0)apps.Enabled=false;
        }
        Item("记住这次选择",delegate {
            remember=!remember;
            saved=remember && session!=null && session.Pid!=0?session.Name:"";Save();
        }).Checked=remember;
        menu.Items.Add(new ToolStripSeparator());
        var sizes=new ToolStripMenuItem("字幕字号");menu.Items.Add(sizes);
        foreach(int n in new int[]{15,19,24,30}) {
            int size=n;
            sizes.DropDownItems.Add(size.ToString(),null,delegate{panel.SizeInPoints=size;panel.DrawRows();});
        }
        Item(panel.AtTop?"移到屏幕下方":"移到屏幕上方",delegate{panel.AtTop=!panel.AtTop;panel.DrawRows();});
        string command="\""+Application.ExecutablePath+"\"";
        bool enabled=(string)Registry.GetValue(@"HKEY_CURRENT_USER\"+LoginKey,LoginName,"")==command;
        Item("登录时启动",delegate {
            try {Login(!enabled);} catch(Exception){panel.Notice("无法设置登录项",false);}
        }).Checked=enabled;
        Item("使用说明",delegate{Process.Start("notepad.exe","\""+Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Guide.txt")+"\"");});
        Item("退出随声字幕",delegate{Stop();ExitThread();});
    }
    Tray() {
        if(File.Exists(prefs))try{
            var config=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(File.ReadAllText(prefs));
            remember=(bool)config["remember"];
            if(remember && config["app"] is string)saved=(string)config["app"];
        }catch(Exception){saved="";}
        var h=panel.Handle;
        icon.ContextMenuStrip=menu;
        menu.Opening+=delegate{Populate();};
        menu.Items.Add("随声字幕");
        icon.MouseClick+=delegate(object sender,MouseEventArgs e){if(e.Button==MouseButtons.Left)Toggle();};
        Stop();icon.Visible=true;
        SystemEvents.PowerModeChanged+=Power;
    }
    void Power(object sender,PowerModeChangedEventArgs e) {
        if(e.Mode==PowerModes.Suspend && !panel.IsDisposed)panel.BeginInvoke((Action)Stop);
    }
    protected override void ExitThreadCore() {
        Stop(); SystemEvents.PowerModeChanged-=Power;
        icon.Visible=false;icon.Dispose();menu.Dispose();panel.Dispose();idle.Dispose();active.Dispose();
        base.ExitThreadCore();
    }
    [STAThread] static void Main(string[] args) {
        if(args.Length==1 && args[0]=="--check") {
            if(IntPtr.Size!=8 || Marshal.SizeOf(typeof(WaveFormat))!=18)Environment.Exit(2);
            using(var preview=MakeIcon(false)){}
            if(!Listen.CheckPipe())Environment.Exit(3);
            return;
        }
        if(args.Length==1 && args[0]=="--enable-login") {
            try {Login(true);} catch(Exception){MessageBox.Show("无法启用登录时启动，可稍后在托盘菜单中重试。");}
        }
        bool first;
        using(var instance=new Mutex(true,@"Local\LiveSubtitleTranslator.Tray",out first)){
            if(!first)return;
            SetProcessDPIAware();Application.EnableVisualStyles();Application.Run(new Tray());
        }
    }
}
