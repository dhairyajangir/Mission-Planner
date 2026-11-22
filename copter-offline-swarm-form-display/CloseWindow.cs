using System;
using System.Runtime.InteropServices;

class CloseWindow
{
    [StructLayout(LayoutKind.Sequential, Size=192)]
    struct ClientMessage {
        public int type;
        public UIntPtr serial;
        public int send_event;
        public IntPtr display;
        public UIntPtr window, message_type;
        public int format;
        public UIntPtr data0, data1, data2, data3, data4;
    }
    [DllImport("libX11.so.6")] static extern IntPtr XOpenDisplay(IntPtr name);
    [DllImport("libX11.so.6")] static extern UIntPtr XInternAtom(IntPtr display, string name, int exists);
    [DllImport("libX11.so.6")] static extern int XSendEvent(IntPtr display, UIntPtr window, int propagate, IntPtr mask, ref ClientMessage message);
    [DllImport("libX11.so.6")] static extern int XSync(IntPtr display, int discard);
    [DllImport("libX11.so.6")] static extern int XCloseDisplay(IntPtr display);
    static int Main(string[] args)
    {
        if (IntPtr.Size != 8 || args.Length != 1) return 2;
        var d=XOpenDisplay(IntPtr.Zero);
        if (d==IntPtr.Zero) return 3;
        var w=new UIntPtr(UInt64.Parse(args[0]));
        var protocol=XInternAtom(d,"WM_PROTOCOLS",1);
        var close=XInternAtom(d,"WM_DELETE_WINDOW",1);
        if (protocol==UIntPtr.Zero || close==UIntPtr.Zero) return 4;
        var msg=new ClientMessage { type=33, display=d, window=w, message_type=protocol, format=32, data0=close };
        int sent=XSendEvent(d,w,0,IntPtr.Zero,ref msg);
        XSync(d,0);
        XCloseDisplay(d);
        return sent==0 ? 5 : 0;
    }
}
