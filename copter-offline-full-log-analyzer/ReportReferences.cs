using System;
using System.IO;
using System.IO.Compression;
using Mono.Cecil;

internal static class ReportReferences
{
    static bool Matches(MethodReference method)
    {
        if (method == null) return false;
        var owner = method.DeclaringType.FullName;
        return (owner == "MissionPlanner.Controls.LogAnalyzer" && method.Name == ".ctor")
            || (owner == "MissionPlanner.Utilities.LogAnalyzer" &&
                (method.Name == "Results" || method.Name == "CheckLogFile"));
    }

    static void ReadMembers(string name, ModuleDefinition module)
    {
        if (name == "MissionPlanner.exe")
        {
            foreach (var type in module.GetTypes())
            foreach (var method in type.Methods)
            {
                if (!method.HasBody) continue;
                foreach (var instruction in method.Body.Instructions)
                {
                    if (Matches(instruction.Operand as MethodReference))
                        Console.WriteLine("{0} | {1} | IL_{2:x4} | {3}", name,
                            method.FullName, instruction.Offset, instruction.Operand);
                }
            }
            return;
        }
        foreach (var member in module.GetMemberReferences())
        {
            if (Matches(member as MethodReference))
                Console.WriteLine("{0} | external member reference | {1}", name, member.FullName);
        }
    }

    public static void Inspect(string archivePath)
    {
        int managed = 0, unreadable = 0;
        using (var archive = ZipFile.OpenRead(archivePath))
        foreach (var entry in archive.Entries)
        {
            var extension = Path.GetExtension(entry.FullName).ToLowerInvariant();
            if (extension != ".exe" && extension != ".dll") continue;
            using (var input = entry.Open())
            using (var bytes = new MemoryStream())
            {
                input.CopyTo(bytes);
                bytes.Position = 0;
                ModuleDefinition module;
                try { module = ModuleDefinition.ReadModule(bytes); }
                catch (BadImageFormatException) { unreadable++; continue; }
                using (module) { ReadMembers(entry.FullName, module); }
                managed++;
            }
        }
        Console.WriteLine("Managed archive entries: " + managed);
        Console.WriteLine("Entries without readable managed metadata: " + unreadable);
    }
}
