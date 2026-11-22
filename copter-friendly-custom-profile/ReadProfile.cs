using System;
using System.IO;
using MissionPlanner.Utilities;

internal static class ReadProfile
{
    private static void Show(string fixture, DisplayView view)
    {
        Console.WriteLine("{0},{1},{2},{3},{4},{5}", fixture, view.displayName,
            view.isAdvancedMode, view.displayStandardParams, view.displayAdvancedParams,
            view.displayFullParamList);
    }

    public static void Main()
    {
        string file = DisplayViewExtensions.custompath;
        if (Path.GetFullPath(file) != Path.Combine(Environment.CurrentDirectory, "custom.displayview"))
            throw new InvalidOperationException("The release resolved a profile outside the disposable directory.");
        var view = new DisplayView();
        Console.WriteLine("fixture,name,advanced,standard_params,advanced_params,full_list");
        Show("constructor", view);
        Show("basic", view.Basic());
        Show("advanced", view.Advanced());
        Show("custom-absent", view.Custom());
        File.WriteAllText(file, "<DisplayView><displayStandardParams>true</displayStandardParams><displayAdvancedParams>true</displayAdvancedParams><isAdvancedMode>true</isAdvancedMode></DisplayView>");
        Show("custom-xml", view.Custom());
        File.WriteAllText(file, "<DisplayView>");
        Show("custom-incomplete-xml", view.Custom());
    }
}
