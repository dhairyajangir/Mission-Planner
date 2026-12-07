    readonly string[] passes = {"original","repaint","h17","h18","h20","h24","restore","smaller","font-restore"};
    readonly Dictionary<Label,Font> originalFonts = new Dictionary<Label,Font>();

    void Adjust(string pass) {
        foreach(var h in Tree(page).OfType<Label>().Where(l => l.Name == "myLabel1")) {
            if (!originalFonts.ContainsKey(h)) originalFonts.Add(h,h.Font);
            if (pass.StartsWith("h")) h.Height = int.Parse(pass.Substring(1));
            if (pass == "restore") h.Height = 16;
            if (pass == "smaller") h.Font = new Font(originalFonts[h].FontFamily, 8.25f, originalFonts[h].Style);
            if (pass == "font-restore") h.Font = originalFonts[h];
            h.Refresh();
        }
    }

    void Snapshot(string pass) {
        File.Copy("/tmp/framebuffer/Xvfb_screen0",pass+".xwd",true);
        foreach(var l in Tree(page).OfType<Label>().Where(c => c.Parent.GetType().Name=="ValuesControl")) {
            var p=l.PointToScreen(Point.Empty);
            var preferred=l.GetPreferredSize(new Size(l.Width,0));
            records.Add(String.Join("\t",new object[]{"sample",pass,l.Parent.Name,l.Name,TextLine(l.Text),
                p.X,p.Y,l.Width,l.Height,l.Font.Name,l.Font.Size,l.Font.Style,l.Font.Height,preferred.Height,
                l.ForeColor.ToArgb().ToString("X8"),l.BackColor.ToArgb().ToString("X8"),l.Visible,l.Enabled,
                l.UseCompatibleTextRendering,memory.WriteCalls}));
        }
    }
