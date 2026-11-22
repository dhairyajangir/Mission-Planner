using System;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using RFDLib.GUI.Settings;

class ProbeRadioRegister
{
    static object State(Label label, ComboBox editor, ToolTip tip)
    {
        return new { label = label.Text, editor = editor.Name, labelVisible = label.Visible,
            editorVisible = editor.Visible, tooltip = tip.GetToolTip(editor) };
    }

    [STAThread]
    static void Main()
    {
        using (var label = new Label())
        using (var editor = new ComboBox())
        using (var tip = new ToolTip())
        {
            label.Text = "Net ID";
            label.SetBounds(0, 0, 45, 18);
            editor.SetBounds(120, 30, 100, 20);
            editor.Name = "NETID";
            editor.Visible = false;
            tip.SetToolTip(editor, "Original help");
            var before = State(label, editor, tip);
            var reg = new TLabelEditorPairRegister();
            reg.Add(label, editor, tip);
            reg.SetUp(new List<string> { "NETID" });
            bool presentReserved = reg.GetSpareComboBox("ALT", "Alternate label") == null;
            reg.SetUp(new List<string>());
            bool incompatibleReturnedNull = reg.GetSpareCheckbox("ALT", "Alternate label") == null;
            bool sameEditor = Object.ReferenceEquals(editor, reg.GetSpareComboBox("ALT", "Alternate label"));
            var reused = State(label, editor, tip);
            bool depleted = reg.GetSpareComboBox("SECOND", "Other label") == null;
            reg.SetUp(new List<string>());
            bool repopulated = Object.ReferenceEquals(editor, reg.GetSpareComboBox("ALT", "Alternate label"));
            reg.SetUp(new List<string>());
            reg.Reset();
            var restored = State(label, editor, tip);
            bool resetClearedPool = reg.GetSpareComboBox("SECOND", "Other label") == null;
            reg.SetUp(new List<string>());
            bool availableAgain = Object.ReferenceEquals(editor, reg.GetSpareComboBox("SECOND", "Other label"));
            Console.WriteLine(new JavaScriptSerializer().Serialize(new {
                assembly = typeof(TLabelEditorPairRegister).Assembly.GetName().Name,
                moduleId = typeof(TLabelEditorPairRegister).Module.ModuleVersionId.ToString(),
                register = reg.GetType().FullName, before, presentReserved, incompatibleReturnedNull,
                sameEditor, reused, depleted, repopulated, restored, resetClearedPool, availableAgain,
                openForms = Application.OpenForms.Count
            }));
        }
    }
}
