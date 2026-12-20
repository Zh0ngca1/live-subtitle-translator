// WASAPI output only. System playback uses the default render endpoint.
// Process loopback includes the chosen process tree, never the microphone.
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface Devices {
    void EnumAudioEndpoints(int flow, uint mask, out IntPtr list);
    void GetDefaultAudioEndpoint(int flow, int role, out Device device);
}
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface Device {
    void Activate(ref Guid iid, uint context, IntPtr parameters, [MarshalAs(UnmanagedType.IUnknown)] out object client);
}
[StructLayout(LayoutKind.Sequential, Pack=2)]
struct WaveFormat {
    public ushort tag, channels;
    public uint rate, bytes;
    public ushort align, bits, extra;
}
[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface Client {
    void Initialize(int share, uint flags, long buffer, long period, ref WaveFormat fmt, IntPtr session);
    void GetBufferSize(out uint n);
    void GetStreamLatency(out long time);
    void GetCurrentPadding(out uint n);
    void IsFormatSupported(int share, IntPtr format, IntPtr closest);
    void GetMixFormat(out IntPtr format);
    void GetDevicePeriod(out long normal, out long minimum);
    void Start();
    void Stop();
    void Reset();
    void SetEventHandle(IntPtr ev);
    void GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object service);
}
[ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface Capture {
    void GetBuffer(out IntPtr bytes, out uint frames, out uint flags, IntPtr position, IntPtr counter);
    void ReleaseBuffer(uint frames);
    void GetNextPacketSize(out uint count);
}
[ComImport, Guid("72A22D78-CDE4-431D-B8CC-843A71199B6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface Activation {
    void GetActivateResult(out int status, [MarshalAs(UnmanagedType.IUnknown)] out object result);
}
[ComVisible(true), Guid("41D949AB-9862-444A-80F6-C261334DA5EB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface Completed {
    [PreserveSig] int ActivateCompleted(Activation operation);
}
[ComVisible(true), Guid("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface Agile {}
[ComVisible(true), ClassInterface(ClassInterfaceType.None)]
public sealed class Handler: Completed, Agile {
    readonly ManualResetEvent done=new ManualResetEvent(false);
    internal object result;
    int code;
    public int ActivateCompleted(Activation op) {
        try { op.GetActivateResult(out code,out result); }
        catch(Exception e) {code=Marshal.GetHRForException(e);}
        finally {done.Set();}
        return 0;
    }
    // PROPVARIANT containing a VT_BLOB. This app is built for x64.
    [StructLayout(LayoutKind.Explicit,Size=24)]
    struct Variant {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public uint size;
        [FieldOffset(16)] public IntPtr data;
    }
    [DllImport("Mmdevapi.dll",ExactSpelling=true,CharSet=CharSet.Unicode)]
    static extern int ActivateAudioInterfaceAsync(string path,ref Guid iid,ref Variant arg,
        [MarshalAs(UnmanagedType.Interface)] Completed handler,out Activation op);
    internal Client Open(int pid) {
        var iid=typeof(Client).GUID;
        if(pid==0) {
            var devices=(Devices)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
            Device device=null;
            try {
                devices.GetDefaultAudioEndpoint(0,1,out device);
                device.Activate(ref iid,23,IntPtr.Zero,out result);
            } finally {
                if(device!=null)Marshal.ReleaseComObject(device);
                Marshal.ReleaseComObject(devices);
            }
        } else {
            var v=new Variant {vt=65,size=12,data=Marshal.AllocCoTaskMem(12)};
            Activation op=null;
            try {
                Marshal.Copy(new int[]{1,pid,0},0,v.data,3);
                Marshal.ThrowExceptionForHR(ActivateAudioInterfaceAsync(@"VAD\Process_Loopback",ref iid,ref v,this,out op));
                if(!done.WaitOne(8000))throw new TimeoutException();
                Marshal.ThrowExceptionForHR(code);
            } finally {
                Marshal.FreeCoTaskMem(v.data);
                if(op!=null)Marshal.ReleaseComObject(op);
            }
        }
        if(result==null)throw new InvalidOperationException();
        done.Dispose();
        return (Client)result;
    }
}

static class OutputAudio {
    internal static void Run(Stream sink,int pid,WaitHandle cancel,Action ready) {
        Client client=null;
        Capture stream=null;
        bool started=false;
        try {
            client=new Handler().Open(pid);
            var fmt=new WaveFormat {tag=1,channels=1,rate=16000,bytes=32000,align=2,bits=16};
            const uint loopback=0x20000, autoConvert=0x80000000, quality=0x08000000;
            client.Initialize(0,loopback|autoConvert|quality,2000000,0,ref fmt,IntPtr.Zero);
            var capId=typeof(Capture).GUID;
            object service;
            client.GetService(ref capId,out service);
            stream=(Capture)service;
            if(cancel.WaitOne(0))return;
            client.Start();started=true;
            ready();
            var timer=Stopwatch.StartNew();
            long lastSound=0, lastPacket=0;
            byte[] block=new byte[2048], data=new byte[32768];
            int used=0;
            uint n;
            while(!cancel.WaitOne(16)) {
                stream.GetNextPacketSize(out n);
                if(n==0 && lastPacket>0 && timer.ElapsedMilliseconds-lastPacket>110) {
                    // Flush the end of a sentence even if the endpoint stops returning packets.
                    if(used>0){Array.Clear(block,used,block.Length-used);sink.Write(block,0,block.Length);used=0;}
                    Array.Clear(block,0,block.Length);
                    for(int i=0;i<18 && !cancel.WaitOne(0);i++)sink.Write(block,0,block.Length);
                    lastPacket=0;
                }
                while(n>0 && !cancel.WaitOne(0)) {
                    IntPtr at;uint flags;
                    stream.GetBuffer(out at,out n,out flags,IntPtr.Zero,IntPtr.Zero);
                    int size=checked((int)n*2);
                    try {
                        if(size>data.Length)throw new InvalidDataException();
                        if((flags&2)!=0 || at==IntPtr.Zero)Array.Clear(data,0,size);
                        else Marshal.Copy(at,data,0,size);
                    } finally { if(n>0)stream.ReleaseBuffer(n); }
                    if(n==0)break;
                    lastPacket=timer.ElapsedMilliseconds;
                    for(int i=0;i<size;i++) {
                        byte b=data[i];
                        if(b!=0)lastSound=lastPacket;
                        block[used++]=b;
                        if(used==block.Length) {
                            if(lastPacket-lastSound<1500)sink.Write(block,0,block.Length);
                            used=0;
                        }
                    }
                    stream.GetNextPacketSize(out n);
                }
                if(timer.ElapsedMilliseconds-lastSound>(lastSound==0?45000:300000))
                    throw new TimeoutException("No sound");
            }
        } finally {
            if(started)try {client.Stop();}catch(COMException){}
            if(stream!=null)Marshal.ReleaseComObject(stream);
            if(client!=null)Marshal.ReleaseComObject(client);
        }
    }
}
