using System;
using System.Collections.Generic;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

class ReadRadioFields
{
    static void Main(string[] args)
    {
        using (var module = ModuleDefinition.ReadModule(args[0]))
        {
            var page = module.GetType("MissionPlanner.Radio.Sikradio");
            Console.WriteLine("page\t{0}\t{1}\t{2}", page.FullName, page.BaseType.FullName,
                String.Join("|", page.Interfaces.Select(i => i.InterfaceType.FullName)));
            const string space = "RFDLib.GUI.Settings.";
            var register = module.GetType(space + "TLabelEditorPairRegister");
            var pair = module.GetType(space + "TOrigLabelEditorPair");
            Console.WriteLine("helper\t{0}\t{1}", register.FullName, register.BaseType.FullName);
            var constructor = page.Methods.Single(m => m.IsConstructor && !m.IsStatic);
            var instructions = constructor.Body.Instructions;
            var branchTargets = new List<int>();
            for (int i = 0; i < instructions.Count; i++)
            {
                var instruction = instructions[i];
                var target = instruction.Operand as Instruction;
                if (target != null) branchTargets.Add(target.Offset);
                var call = instruction.Operand as MethodReference;
                if (call == null || call.DeclaringType.FullName != register.FullName ||
                    call.Name != "Add" || call.Parameters.Count != 3) continue;
                var fields = instructions.Skip(i - 8).Take(8)
                    .Where(x => x.OpCode.Code == Code.Ldfld)
                    .Select(x => ((FieldReference)x.Operand).Name).ToArray();
                if (fields.Length != 4) throw new InvalidOperationException("Unexpected Add operands");
                Console.WriteLine("pair\tIL_{0:x4}\t{1}", instruction.Offset, String.Join("\t", fields));
            }
            Console.WriteLine("last_branch_target\tIL_{0:x4}", branchTargets.Max());
            var lastBranch = instructions.Where(i => i.OpCode.FlowControl == FlowControl.Branch ||
                i.OpCode.FlowControl == FlowControl.Cond_Branch).Last();
            Console.WriteLine("last_branch\tIL_{0:x4}", lastBranch.Offset);
            var overload = register.Methods.Single(m => m.Name == "Add" && m.Parameters.Count == 3);
            foreach (var ins in overload.Body.Instructions)
                Console.WriteLine("add\t" + ins);
            var remember = pair.Methods.Single(m => m.IsConstructor && !m.IsStatic);
            foreach (var ins in remember.Body.Instructions)
            {
                var method = ins.Operand as MethodReference;
                if (method != null) Console.WriteLine("remember\t" + method.FullName);
            }
        }
    }
}
