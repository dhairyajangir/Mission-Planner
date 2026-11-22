
// Metadata version: v4.0.30319
.assembly extern mscorlib
{
  .publickeytoken = (B7 7A 5C 56 19 34 E0 89 )                         // .z\V.4..
  .ver 4:0:0:0
}
.assembly extern System
{
  .publickeytoken = (B7 7A 5C 56 19 34 E0 89 )                         // .z\V.4..
  .ver 4:0:0:0
}
.assembly Updater
{
  .custom instance void [mscorlib]System.Runtime.CompilerServices.ExtensionAttribute::.ctor() = ( 01 00 00 00 ) 
  .custom instance void [mscorlib]System.Runtime.CompilerServices.CompilationRelaxationsAttribute::.ctor(int32) = ( 01 00 08 00 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Runtime.CompilerServices.RuntimeCompatibilityAttribute::.ctor() = ( 01 00 01 00 54 02 16 57 72 61 70 4E 6F 6E 45 78   // ....T..WrapNonEx
                                                                                                             63 65 70 74 69 6F 6E 54 68 72 6F 77 73 01 )       // ceptionThrows.
  .custom instance void [mscorlib]System.Diagnostics.DebuggableAttribute::.ctor([mscorlib]System.Diagnostics.DebuggableAttribute/DebuggingModes) = ( 01 00 07 01 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Reflection.AssemblyTitleAttribute::.ctor(string) = ( 01 00 07 55 70 64 61 74 65 72 00 00 )             // ...Updater..
  .custom instance void [mscorlib]System.Reflection.AssemblyDescriptionAttribute::.ctor(string) = ( 01 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Reflection.AssemblyConfigurationAttribute::.ctor(string) = ( 01 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Reflection.AssemblyCompanyAttribute::.ctor(string) = ( 01 00 0E 4D 69 63 68 61 65 6C 20 4F 62 6F 72 6E   // ...Michael Oborn
                                                                                                65 00 00 )                                        // e..
  .custom instance void [mscorlib]System.Reflection.AssemblyProductAttribute::.ctor(string) = ( 01 00 07 55 70 64 61 74 65 72 00 00 )             // ...Updater..
  .custom instance void [mscorlib]System.Reflection.AssemblyCopyrightAttribute::.ctor(string) = ( 01 00 20 43 6F 70 79 72 69 67 68 74 20 C2 A9 20   // .. Copyright .. 
                                                                                                  4D 69 63 68 61 65 6C 20 4F 62 6F 72 6E 65 20 32   // Michael Oborne 2
                                                                                                  30 31 30 00 00 )                                  // 010..
  .custom instance void [mscorlib]System.Reflection.AssemblyTrademarkAttribute::.ctor(string) = ( 01 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Runtime.InteropServices.ComVisibleAttribute::.ctor(bool) = ( 01 00 00 00 00 ) 
  .custom instance void [mscorlib]System.Runtime.InteropServices.GuidAttribute::.ctor(string) = ( 01 00 24 63 37 37 62 37 32 61 32 2D 30 61 65 65   // ..$c77b72a2-0aee
                                                                                                  2D 34 35 30 33 2D 39 32 30 34 2D 65 63 31 61 38   // -4503-9204-ec1a8
                                                                                                  65 33 38 63 62 64 31 00 00 )                      // e38cbd1..
  .custom instance void [mscorlib]System.Reflection.AssemblyFileVersionAttribute::.ctor(string) = ( 01 00 07 31 2E 30 2E 30 2E 30 00 00 )             // ...1.0.0.0..
  .custom instance void [mscorlib]System.Runtime.Versioning.TargetFrameworkAttribute::.ctor(string) = ( 01 00 1C 2E 4E 45 54 46 72 61 6D 65 77 6F 72 6B   // ....NETFramework
                                                                                                        2C 56 65 72 73 69 6F 6E 3D 76 34 2E 37 2E 32 01   // ,Version=v4.7.2.
                                                                                                        00 54 0E 14 46 72 61 6D 65 77 6F 72 6B 44 69 73   // .T..FrameworkDis
                                                                                                        70 6C 61 79 4E 61 6D 65 14 2E 4E 45 54 20 46 72   // playName..NET Fr
                                                                                                        61 6D 65 77 6F 72 6B 20 34 2E 37 2E 32 )          // amework 4.7.2
  .hash algorithm 0x00008004
  .ver 1:0:8085:39025
}
.mresource public Updater.Properties.Resources.resources
{
  // Offset: 0x00000000 Length: 0x000000B4
  // WARNING: managed resource file Updater.Properties.Resources.resources created
}
.module Updater.exe
// MVID: {8EE78664-FCCD-44B5-BB63-A8F5D8CFEFBC}
.imagebase 0x00400000
.file alignment 0x00000200
.stackreserve 0x00100000
.subsystem 0x0003       // WINDOWS_CUI
.corflags 0x00000001    //  ILONLY


// =============== CLASS MEMBERS DECLARATION ===================

.class private abstract auto ansi sealed beforefieldinit Updater.Program
       extends [mscorlib]System.Object
{
  .custom instance void [mscorlib]System.Runtime.CompilerServices.ExtensionAttribute::.ctor() = ( 01 00 00 00 ) 
  .class auto ansi serializable sealed nested private beforefieldinit '<>c'
         extends [mscorlib]System.Object
  {
    .custom instance void [mscorlib]System.Runtime.CompilerServices.CompilerGeneratedAttribute::.ctor() = ( 01 00 00 00 ) 
    .field public static initonly class Updater.Program/'<>c' '<>9'
    .field public static [mscorlib]System.Action`1<string> '<>9__1_0'
    .method private hidebysig specialname rtspecialname static 
            void  .cctor() cil managed
    {
      // Code size       11 (0xb)
      .maxstack  8
      IL_0000:  newobj     instance void Updater.Program/'<>c'::.ctor()
      IL_0005:  stsfld     class Updater.Program/'<>c' Updater.Program/'<>c'::'<>9'
      IL_000a:  ret
    } // end of method '<>c'::.cctor

    .method public hidebysig specialname rtspecialname 
            instance void  .ctor() cil managed
    {
      // Code size       8 (0x8)
      .maxstack  8
      IL_0000:  ldarg.0
      IL_0001:  call       instance void [mscorlib]System.Object::.ctor()
      IL_0006:  nop
      IL_0007:  ret
    } // end of method '<>c'::.ctor

    .method assembly hidebysig instance void 
            '<Main>b__1_0'(string a) cil managed
    {
      // Code size       37 (0x25)
      .maxstack  2
      .locals init ([mscorlib]System.Exception V_0)
      IL_0000:  nop
      .try
      {
        IL_0001:  nop
        IL_0002:  ldarg.1
        IL_0003:  ldc.i4     0x80
        IL_0008:  call       void [mscorlib]System.IO.File::SetAttributes(string,
                                                                          [mscorlib]System.IO.FileAttributes)
        IL_000d:  nop
        IL_000e:  ldarg.1
        IL_000f:  call       void [mscorlib]System.IO.File::Delete(string)
        IL_0014:  nop
        IL_0015:  nop
        IL_0016:  leave.s    IL_0024

      }  // end .try
      catch [mscorlib]System.Exception 
      {
        IL_0018:  stloc.0
        IL_0019:  nop
        IL_001a:  ldloc.0
        IL_001b:  call       void [mscorlib]System.Console::WriteLine(object)
        IL_0020:  nop
        IL_0021:  nop
        IL_0022:  leave.s    IL_0024

      }  // end handler
      IL_0024:  ret
    } // end of method '<>c'::'<Main>b__1_0'

  } // end of class '<>c'

  .field private static bool MAC
  .method private hidebysig static void  Main() cil managed
  {
    .entrypoint
    .custom instance void [mscorlib]System.STAThreadAttribute::.ctor() = ( 01 00 00 00 ) 
    // Code size       447 (0x1bf)
    .maxstack  5
    .locals init ([mscorlib]System.OperatingSystem V_0,
             string V_1,
             bool V_2,
             bool V_3,
             [System]System.Diagnostics.Process V_4,
             bool V_5,
             char V_6)
    IL_0000:  nop
    IL_0001:  call       [mscorlib]System.OperatingSystem [mscorlib]System.Environment::get_OSVersion()
    IL_0006:  stloc.0
    IL_0007:  ldloc.0
    IL_0008:  callvirt   instance string [mscorlib]System.OperatingSystem::get_VersionString()
    IL_000d:  callvirt   instance string [mscorlib]System.Object::ToString()
    IL_0012:  call       void [mscorlib]System.Console::WriteLine(string)
    IL_0017:  nop
    IL_0018:  ldloc.0
    IL_0019:  callvirt   instance string [mscorlib]System.OperatingSystem::get_VersionString()
    IL_001e:  callvirt   instance string [mscorlib]System.Object::ToString()
    IL_0023:  callvirt   instance string [mscorlib]System.String::ToUpper()
    IL_0028:  ldstr      "UNIX"
    IL_002d:  callvirt   instance bool [mscorlib]System.String::Contains(string)
    IL_0032:  stloc.2
    IL_0033:  ldloc.2
    IL_0034:  brfalse.s  IL_003e

    IL_0036:  nop
    IL_0037:  ldc.i4.1
    IL_0038:  stsfld     bool Updater.Program::MAC
    IL_003d:  nop
    IL_003e:  call       [mscorlib]System.Reflection.Assembly [mscorlib]System.Reflection.Assembly::GetExecutingAssembly()
    IL_0043:  callvirt   instance string [mscorlib]System.Reflection.Assembly::get_Location()
    IL_0048:  call       string [mscorlib]System.IO.Path::GetDirectoryName(string)
    IL_004d:  stloc.1
    IL_004e:  ldc.i4     0x1388
    IL_0053:  call       void [mscorlib]System.Threading.Thread::Sleep(int32)
    IL_0058:  nop
    IL_0059:  ldloc.1
    IL_005a:  call       bool Updater.Program::UpdateFiles(string)
    IL_005f:  ldc.i4.0
    IL_0060:  ceq
    IL_0062:  stloc.3
    IL_0063:  ldloc.3
    IL_0064:  brfalse.s  IL_0089

    IL_0066:  nop
    IL_0067:  ldstr      "Update failed, please try it later."
    IL_006c:  call       void [mscorlib]System.Console::WriteLine(string)
    IL_0071:  nop
    IL_0072:  ldstr      "Press any key to continue."
    IL_0077:  call       void [mscorlib]System.Console::WriteLine(string)
    IL_007c:  nop
    IL_007d:  call       [mscorlib]System.ConsoleKeyInfo [mscorlib]System.Console::ReadKey()
    IL_0082:  pop
    IL_0083:  nop
    IL_0084:  br         IL_01be

    IL_0089:  nop
    .try
    {
      IL_008a:  nop
      IL_008b:  ldloc.1
      IL_008c:  ldstr      "*.old"
      IL_0091:  call       string[] [mscorlib]System.IO.Directory::GetFiles(string,
                                                                            string)
      IL_0096:  ldsfld     [mscorlib]System.Action`1<string> Updater.Program/'<>c'::'<>9__1_0'
      IL_009b:  dup
      IL_009c:  brtrue.s   IL_00b5

      IL_009e:  pop
      IL_009f:  ldsfld     class Updater.Program/'<>c' Updater.Program/'<>c'::'<>9'
      IL_00a4:  ldftn      instance void Updater.Program/'<>c'::'<Main>b__1_0'(string)
      IL_00aa:  newobj     instance void [mscorlib]System.Action`1<string>::.ctor(object,
                                                                                  native int)
      IL_00af:  dup
      IL_00b0:  stsfld     [mscorlib]System.Action`1<string> Updater.Program/'<>c'::'<>9__1_0'
      IL_00b5:  call       void Updater.Program::ForEach<string>([mscorlib]System.Collections.Generic.IEnumerable`1<!!0>,
                                                                 [mscorlib]System.Action`1<!!0>)
      IL_00ba:  nop
      IL_00bb:  newobj     instance void [System]System.Diagnostics.Process::.ctor()
      IL_00c0:  stloc.s    V_4
      IL_00c2:  ldsfld     bool Updater.Program::MAC
      IL_00c7:  stloc.s    V_5
      IL_00c9:  ldloc.s    V_5
      IL_00cb:  brfalse.s  IL_012a

      IL_00cd:  nop
      IL_00ce:  ldloc.s    V_4
      IL_00d0:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_00d5:  ldloc.1
      IL_00d6:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_WorkingDirectory(string)
      IL_00db:  nop
      IL_00dc:  ldloc.s    V_4
      IL_00de:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_00e3:  ldstr      "mono"
      IL_00e8:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_FileName(string)
      IL_00ed:  nop
      IL_00ee:  ldloc.s    V_4
      IL_00f0:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_00f5:  ldstr      " \""
      IL_00fa:  call       [mscorlib]System.Reflection.Assembly [mscorlib]System.Reflection.Assembly::GetExecutingAssembly()
      IL_00ff:  callvirt   instance string [mscorlib]System.Reflection.Assembly::get_Location()
      IL_0104:  call       string [mscorlib]System.IO.Path::GetDirectoryName(string)
      IL_0109:  ldsfld     char [mscorlib]System.IO.Path::DirectorySeparatorChar
      IL_010e:  stloc.s    V_6
      IL_0110:  ldloca.s   V_6
      IL_0112:  call       instance string [mscorlib]System.Char::ToString()
      IL_0117:  ldstr      "MissionPlanner.exe\""
      IL_011c:  call       string [mscorlib]System.String::Concat(string,
                                                                  string,
                                                                  string,
                                                                  string)
      IL_0121:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_Arguments(string)
      IL_0126:  nop
      IL_0127:  nop
      IL_0128:  br.s       IL_0180

      IL_012a:  nop
      IL_012b:  ldloc.s    V_4
      IL_012d:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_0132:  ldloc.1
      IL_0133:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_WorkingDirectory(string)
      IL_0138:  nop
      IL_0139:  ldloc.s    V_4
      IL_013b:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_0140:  call       [mscorlib]System.Reflection.Assembly [mscorlib]System.Reflection.Assembly::GetExecutingAssembly()
      IL_0145:  callvirt   instance string [mscorlib]System.Reflection.Assembly::get_Location()
      IL_014a:  call       string [mscorlib]System.IO.Path::GetDirectoryName(string)
      IL_014f:  ldsfld     char [mscorlib]System.IO.Path::DirectorySeparatorChar
      IL_0154:  stloc.s    V_6
      IL_0156:  ldloca.s   V_6
      IL_0158:  call       instance string [mscorlib]System.Char::ToString()
      IL_015d:  ldstr      "MissionPlanner.exe"
      IL_0162:  call       string [mscorlib]System.String::Concat(string,
                                                                  string,
                                                                  string)
      IL_0167:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_FileName(string)
      IL_016c:  nop
      IL_016d:  ldloc.s    V_4
      IL_016f:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_0174:  ldstr      ""
      IL_0179:  callvirt   instance void [System]System.Diagnostics.ProcessStartInfo::set_Arguments(string)
      IL_017e:  nop
      IL_017f:  nop
      IL_0180:  ldstr      "Start "
      IL_0185:  ldloc.s    V_4
      IL_0187:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_018c:  callvirt   instance string [System]System.Diagnostics.ProcessStartInfo::get_FileName()
      IL_0191:  ldstr      " with "
      IL_0196:  ldloc.s    V_4
      IL_0198:  callvirt   instance [System]System.Diagnostics.ProcessStartInfo [System]System.Diagnostics.Process::get_StartInfo()
      IL_019d:  callvirt   instance string [System]System.Diagnostics.ProcessStartInfo::get_Arguments()
      IL_01a2:  call       string [mscorlib]System.String::Concat(string,
                                                                  string,
                                                                  string,
                                                                  string)
      IL_01a7:  call       void [mscorlib]System.Console::WriteLine(string)
      IL_01ac:  nop
      IL_01ad:  ldloc.s    V_4
      IL_01af:  callvirt   instance bool [System]System.Diagnostics.Process::Start()
      IL_01b4:  pop
      IL_01b5:  nop
      IL_01b6:  leave.s    IL_01bd

    }  // end .try
    catch [mscorlib]System.Object 
    {
      IL_01b8:  pop
      IL_01b9:  nop
      IL_01ba:  nop
      IL_01bb:  leave.s    IL_01bd

    }  // end handler
    IL_01bd:  nop
    IL_01be:  ret
  } // end of method Program::Main

  .method private hidebysig static bool  UpdateFiles(string directory) cil managed
  {
    // Code size       584 (0x248)
    .maxstack  4
    .locals init (bool V_0,
             string[] V_1,
             string[] V_2,
             int32 V_3,
             string V_4,
             bool V_5,
             [mscorlib]System.Exception V_6,
             [mscorlib]System.Exception V_7,
             string[] V_8,
             int32 V_9,
             string V_10,
             bool V_11,
             bool V_12,
             int32 V_13,
             bool V_14,
             string V_15,
             string V_16,
             bool V_17,
             [mscorlib]System.Exception V_18,
             bool V_19,
             bool V_20,
             string[] V_21,
             int32 V_22,
             string V_23,
             bool V_24)
    IL_0000:  nop
    IL_0001:  ldc.i4.1
    IL_0002:  stloc.0
    .try
    {
      IL_0003:  nop
      IL_0004:  ldarg.0
      IL_0005:  call       string[] [mscorlib]System.IO.Directory::GetFiles(string)
      IL_000a:  stloc.1
      IL_000b:  ldstr      "dir: "
      IL_0010:  ldarg.0
      IL_0011:  call       string [mscorlib]System.String::Concat(string,
                                                                  string)
      IL_0016:  call       void [mscorlib]System.Console::WriteLine(string)
      IL_001b:  nop
      IL_001c:  nop
      IL_001d:  ldloc.1
      IL_001e:  stloc.2
      IL_001f:  ldc.i4.0
      IL_0020:  stloc.3
      IL_0021:  br.s       IL_0088

      IL_0023:  ldloc.2
      IL_0024:  ldloc.3
      IL_0025:  ldelem.ref
      IL_0026:  stloc.s    V_4
      IL_0028:  nop
      IL_0029:  ldloc.s    V_4
      IL_002b:  callvirt   instance string [mscorlib]System.String::ToLower()
      IL_0030:  ldstr      ".old"
      IL_0035:  callvirt   instance bool [mscorlib]System.String::EndsWith(string)
      IL_003a:  stloc.s    V_5
      IL_003c:  ldloc.s    V_5
      IL_003e:  brfalse.s  IL_0083

      IL_0040:  nop
      .try
      {
        IL_0041:  nop
        IL_0042:  ldloc.s    V_4
        IL_0044:  call       void [mscorlib]System.IO.File::Delete(string)
        IL_0049:  nop
        IL_004a:  nop
        IL_004b:  leave.s    IL_0082

      }  // end .try
      catch [mscorlib]System.Exception 
      {
        IL_004d:  stloc.s    V_6
        IL_004f:  nop
        IL_0050:  ldloc.s    V_6
        IL_0052:  call       void [mscorlib]System.Console::WriteLine(object)
        IL_0057:  nop
        .try
        {
          IL_0058:  nop
          IL_0059:  ldloc.s    V_4
          IL_005b:  ldc.i4     0x80
          IL_0060:  call       void [mscorlib]System.IO.File::SetAttributes(string,
                                                                            [mscorlib]System.IO.FileAttributes)
          IL_0065:  nop
          IL_0066:  ldloc.s    V_4
          IL_0068:  call       void [mscorlib]System.IO.File::Delete(string)
          IL_006d:  nop
          IL_006e:  nop
          IL_006f:  leave.s    IL_007f

        }  // end .try
        catch [mscorlib]System.Exception 
        {
          IL_0071:  stloc.s    V_7
          IL_0073:  nop
          IL_0074:  ldloc.s    V_7
          IL_0076:  call       void [mscorlib]System.Console::WriteLine(object)
          IL_007b:  nop
          IL_007c:  nop
          IL_007d:  leave.s    IL_007f

        }  // end handler
        IL_007f:  nop
        IL_0080:  leave.s    IL_0082

      }  // end handler
      IL_0082:  nop
      IL_0083:  nop
      IL_0084:  ldloc.3
      IL_0085:  ldc.i4.1
      IL_0086:  add
      IL_0087:  stloc.3
      IL_0088:  ldloc.3
      IL_0089:  ldloc.2
      IL_008a:  ldlen
      IL_008b:  conv.i4
      IL_008c:  blt.s      IL_0023

      IL_008e:  nop
      IL_008f:  ldloc.1
      IL_0090:  stloc.s    V_8
      IL_0092:  ldc.i4.0
      IL_0093:  stloc.s    V_9
      IL_0095:  br         IL_01fc

      IL_009a:  ldloc.s    V_8
      IL_009c:  ldloc.s    V_9
      IL_009e:  ldelem.ref
      IL_009f:  stloc.s    V_10
      IL_00a1:  nop
      IL_00a2:  ldloc.s    V_10
      IL_00a4:  callvirt   instance string [mscorlib]System.String::ToLower()
      IL_00a9:  ldstr      ".new"
      IL_00ae:  callvirt   instance bool [mscorlib]System.String::EndsWith(string)
      IL_00b3:  brfalse.s  IL_00c8

      IL_00b5:  ldloc.s    V_10
      IL_00b7:  callvirt   instance string [mscorlib]System.String::ToLower()
      IL_00bc:  ldstr      ".new"
      IL_00c1:  call       bool [mscorlib]System.String::op_Inequality(string,
                                                                       string)
      IL_00c6:  br.s       IL_00c9

      IL_00c8:  ldc.i4.0
      IL_00c9:  stloc.s    V_11
      IL_00cb:  ldloc.s    V_11
      IL_00cd:  brfalse    IL_01f5

      IL_00d2:  nop
      IL_00d3:  ldstr      "\t file: "
      IL_00d8:  ldloc.s    V_10
      IL_00da:  call       string [mscorlib]System.String::Concat(string,
                                                                  string)
      IL_00df:  call       void [mscorlib]System.Console::WriteLine(string)
      IL_00e4:  nop
      IL_00e5:  ldc.i4.0
      IL_00e6:  stloc.s    V_12
      IL_00e8:  ldc.i4.0
      IL_00e9:  stloc.s    V_13
      IL_00eb:  br         IL_01d8

      IL_00f0:  nop
      IL_00f1:  ldloc.s    V_10
      IL_00f3:  callvirt   instance string [mscorlib]System.String::ToLower()
      IL_00f8:  ldstr      "updater.exe"
      IL_00fd:  callvirt   instance bool [mscorlib]System.String::Contains(string)
      IL_0102:  stloc.s    V_14
      IL_0104:  ldloc.s    V_14
      IL_0106:  brfalse.s  IL_0111

      IL_0108:  nop
      IL_0109:  ldc.i4.1
      IL_010a:  stloc.s    V_12
      IL_010c:  br         IL_01ef

      IL_0111:  nop
      .try
      {
        IL_0112:  nop
        IL_0113:  ldloc.s    V_10
        IL_0115:  ldloc.s    V_10
        IL_0117:  callvirt   instance int32 [mscorlib]System.String::get_Length()
        IL_011c:  ldc.i4.4
        IL_011d:  sub
        IL_011e:  callvirt   instance string [mscorlib]System.String::Remove(int32)
        IL_0123:  ldstr      ".old"
        IL_0128:  call       string [mscorlib]System.String::Concat(string,
                                                                    string)
        IL_012d:  stloc.s    V_15
        IL_012f:  ldloc.s    V_10
        IL_0131:  ldloc.s    V_10
        IL_0133:  callvirt   instance int32 [mscorlib]System.String::get_Length()
        IL_0138:  ldc.i4.4
        IL_0139:  sub
        IL_013a:  callvirt   instance string [mscorlib]System.String::Remove(int32)
        IL_013f:  stloc.s    V_16
        IL_0141:  ldstr      "Move: "
        IL_0146:  ldloc.s    V_10
        IL_0148:  ldstr      " TO "
        IL_014d:  ldloc.s    V_16
        IL_014f:  call       string [mscorlib]System.String::Concat(string,
                                                                    string,
                                                                    string,
                                                                    string)
        IL_0154:  call       void [mscorlib]System.Console::Write(string)
        IL_0159:  nop
        IL_015a:  ldloc.s    V_16
        IL_015c:  call       bool [mscorlib]System.IO.File::Exists(string)
        IL_0161:  stloc.s    V_17
        IL_0163:  ldloc.s    V_17
        IL_0165:  brfalse.s  IL_0171

        IL_0167:  ldloc.s    V_16
        IL_0169:  ldloc.s    V_15
        IL_016b:  call       void [mscorlib]System.IO.File::Move(string,
                                                                 string)
        IL_0170:  nop
        IL_0171:  ldloc.s    V_10
        IL_0173:  ldloc.s    V_16
        IL_0175:  call       void [mscorlib]System.IO.File::Move(string,
                                                                 string)
        IL_017a:  nop
        IL_017b:  ldc.i4.1
        IL_017c:  stloc.s    V_12
        IL_017e:  ldstr      " Done."
        IL_0183:  call       void [mscorlib]System.Console::WriteLine(string)
        IL_0188:  nop
        IL_0189:  nop
        IL_018a:  leave.s    IL_01d1

      }  // end .try
      catch [mscorlib]System.Exception 
      {
        IL_018c:  stloc.s    V_18
        IL_018e:  nop
        IL_018f:  ldloc.s    V_10
        IL_0191:  ldstr      " Failed."
        IL_0196:  call       string [mscorlib]System.String::Concat(string,
                                                                    string)
        IL_019b:  call       void [mscorlib]System.Console::WriteLine(string)
        IL_01a0:  nop
        IL_01a1:  ldloc.s    V_18
        IL_01a3:  call       void [mscorlib]System.Console::WriteLine(object)
        IL_01a8:  nop
        IL_01a9:  ldc.i4     0x1f4
        IL_01ae:  call       void [mscorlib]System.Threading.Thread::Sleep(int32)
        IL_01b3:  nop
        IL_01b4:  ldloc.s    V_10
        IL_01b6:  callvirt   instance string [mscorlib]System.String::ToLower()
        IL_01bb:  ldstr      "tlogthumbnailhandler"
        IL_01c0:  callvirt   instance bool [mscorlib]System.String::Contains(string)
        IL_01c5:  stloc.s    V_19
        IL_01c7:  ldloc.s    V_19
        IL_01c9:  brfalse.s  IL_01ce

        IL_01cb:  ldc.i4.1
        IL_01cc:  stloc.s    V_12
        IL_01ce:  nop
        IL_01cf:  leave.s    IL_01d1

      }  // end handler
      IL_01d1:  nop
      IL_01d2:  ldloc.s    V_13
      IL_01d4:  ldc.i4.1
      IL_01d5:  add
      IL_01d6:  stloc.s    V_13
      IL_01d8:  ldloc.s    V_13
      IL_01da:  ldc.i4.s   10
      IL_01dc:  bge.s      IL_01e5

      IL_01de:  ldloc.s    V_12
      IL_01e0:  ldc.i4.0
      IL_01e1:  ceq
      IL_01e3:  br.s       IL_01e6

      IL_01e5:  ldc.i4.0
      IL_01e6:  stloc.s    V_20
      IL_01e8:  ldloc.s    V_20
      IL_01ea:  brtrue     IL_00f0

      IL_01ef:  ldloc.0
      IL_01f0:  ldloc.s    V_12
      IL_01f2:  and
      IL_01f3:  stloc.0
      IL_01f4:  nop
      IL_01f5:  nop
      IL_01f6:  ldloc.s    V_9
      IL_01f8:  ldc.i4.1
      IL_01f9:  add
      IL_01fa:  stloc.s    V_9
      IL_01fc:  ldloc.s    V_9
      IL_01fe:  ldloc.s    V_8
      IL_0200:  ldlen
      IL_0201:  conv.i4
      IL_0202:  blt        IL_009a

      IL_0207:  nop
      IL_0208:  leave.s    IL_020f

    }  // end .try
    catch [mscorlib]System.Object 
    {
      IL_020a:  pop
      IL_020b:  nop
      IL_020c:  nop
      IL_020d:  leave.s    IL_020f

    }  // end handler
    IL_020f:  nop
    IL_0210:  ldarg.0
    IL_0211:  call       string[] [mscorlib]System.IO.Directory::GetDirectories(string)
    IL_0216:  stloc.s    V_21
    IL_0218:  ldc.i4.0
    IL_0219:  stloc.s    V_22
    IL_021b:  br.s       IL_0238

    IL_021d:  ldloc.s    V_21
    IL_021f:  ldloc.s    V_22
    IL_0221:  ldelem.ref
    IL_0222:  stloc.s    V_23
    IL_0224:  ldloc.0
    IL_0225:  brfalse.s  IL_0230

    IL_0227:  ldloc.s    V_23
    IL_0229:  call       bool Updater.Program::UpdateFiles(string)
    IL_022e:  br.s       IL_0231

    IL_0230:  ldc.i4.0
    IL_0231:  stloc.0
    IL_0232:  ldloc.s    V_22
    IL_0234:  ldc.i4.1
    IL_0235:  add
    IL_0236:  stloc.s    V_22
    IL_0238:  ldloc.s    V_22
    IL_023a:  ldloc.s    V_21
    IL_023c:  ldlen
    IL_023d:  conv.i4
    IL_023e:  blt.s      IL_021d

    IL_0240:  ldloc.0
    IL_0241:  stloc.s    V_24
    IL_0243:  br.s       IL_0245

    IL_0245:  ldloc.s    V_24
    IL_0247:  ret
  } // end of method Program::UpdateFiles

  .method public hidebysig static void  ForEach<T>([mscorlib]System.Collections.Generic.IEnumerable`1<!!T> enumerable,
                                                   [mscorlib]System.Action`1<!!T> action) cil managed
  {
    .custom instance void [mscorlib]System.Runtime.CompilerServices.ExtensionAttribute::.ctor() = ( 01 00 00 00 ) 
    // Code size       48 (0x30)
    .maxstack  2
    .locals init ([mscorlib]System.Collections.Generic.IEnumerator`1<!!T> V_0,
             !!T V_1)
    IL_0000:  nop
    IL_0001:  nop
    IL_0002:  ldarg.0
    IL_0003:  callvirt   instance [mscorlib]System.Collections.Generic.IEnumerator`1<!0> [mscorlib]System.Collections.Generic.IEnumerable`1<!!T>::GetEnumerator()
    IL_0008:  stloc.0
    .try
    {
      IL_0009:  br.s       IL_001a

      IL_000b:  ldloc.0
      IL_000c:  callvirt   instance !0 [mscorlib]System.Collections.Generic.IEnumerator`1<!!T>::get_Current()
      IL_0011:  stloc.1
      IL_0012:  ldarg.1
      IL_0013:  ldloc.1
      IL_0014:  callvirt   instance void [mscorlib]System.Action`1<!!T>::Invoke(!0)
      IL_0019:  nop
      IL_001a:  ldloc.0
      IL_001b:  callvirt   instance bool [mscorlib]System.Collections.IEnumerator::MoveNext()
      IL_0020:  brtrue.s   IL_000b

      IL_0022:  leave.s    IL_002f

    }  // end .try
    finally
    {
      IL_0024:  ldloc.0
      IL_0025:  brfalse.s  IL_002e

      IL_0027:  ldloc.0
      IL_0028:  callvirt   instance void [mscorlib]System.IDisposable::Dispose()
      IL_002d:  nop
      IL_002e:  endfinally
    }  // end handler
    IL_002f:  ret
  } // end of method Program::ForEach

} // end of class Updater.Program

.class private auto ansi beforefieldinit Updater.Properties.Resources
       extends [mscorlib]System.Object
{
  .custom instance void [System]System.CodeDom.Compiler.GeneratedCodeAttribute::.ctor(string,
                                                                                      string) = ( 01 00 33 53 79 73 74 65 6D 2E 52 65 73 6F 75 72   // ..3System.Resour
                                                                                                  63 65 73 2E 54 6F 6F 6C 73 2E 53 74 72 6F 6E 67   // ces.Tools.Strong
                                                                                                  6C 79 54 79 70 65 64 52 65 73 6F 75 72 63 65 42   // lyTypedResourceB
                                                                                                  75 69 6C 64 65 72 08 31 37 2E 30 2E 30 2E 30 00   // uilder.17.0.0.0.
                                                                                                  00 ) 
  .custom instance void [mscorlib]System.Diagnostics.DebuggerNonUserCodeAttribute::.ctor() = ( 01 00 00 00 ) 
  .custom instance void [mscorlib]System.Runtime.CompilerServices.CompilerGeneratedAttribute::.ctor() = ( 01 00 00 00 ) 
  .field private static [mscorlib]System.Resources.ResourceManager resourceMan
  .field private static [mscorlib]System.Globalization.CultureInfo resourceCulture
  .method assembly hidebysig specialname rtspecialname 
          instance void  .ctor() cil managed
  {
    // Code size       9 (0x9)
    .maxstack  8
    IL_0000:  ldarg.0
    IL_0001:  call       instance void [mscorlib]System.Object::.ctor()
    IL_0006:  nop
    IL_0007:  nop
    IL_0008:  ret
  } // end of method Resources::.ctor

  .method assembly hidebysig specialname static 
          [mscorlib]System.Resources.ResourceManager 
          get_ResourceManager() cil managed
  {
    // Code size       57 (0x39)
    .maxstack  2
    .locals init (bool V_0,
             [mscorlib]System.Resources.ResourceManager V_1,
             [mscorlib]System.Resources.ResourceManager V_2)
    IL_0000:  nop
    IL_0001:  ldsfld     [mscorlib]System.Resources.ResourceManager Updater.Properties.Resources::resourceMan
    IL_0006:  ldnull
    IL_0007:  ceq
    IL_0009:  stloc.0
    IL_000a:  ldloc.0
    IL_000b:  brfalse.s  IL_002f

    IL_000d:  nop
    IL_000e:  ldstr      "Updater.Properties.Resources"
    IL_0013:  ldtoken    Updater.Properties.Resources
    IL_0018:  call       [mscorlib]System.Type [mscorlib]System.Type::GetTypeFromHandle([mscorlib]System.RuntimeTypeHandle)
    IL_001d:  callvirt   instance [mscorlib]System.Reflection.Assembly [mscorlib]System.Type::get_Assembly()
    IL_0022:  newobj     instance void [mscorlib]System.Resources.ResourceManager::.ctor(string,
                                                                                         [mscorlib]System.Reflection.Assembly)
    IL_0027:  stloc.1
    IL_0028:  ldloc.1
    IL_0029:  stsfld     [mscorlib]System.Resources.ResourceManager Updater.Properties.Resources::resourceMan
    IL_002e:  nop
    IL_002f:  ldsfld     [mscorlib]System.Resources.ResourceManager Updater.Properties.Resources::resourceMan
    IL_0034:  stloc.2
    IL_0035:  br.s       IL_0037

    IL_0037:  ldloc.2
    IL_0038:  ret
  } // end of method Resources::get_ResourceManager

  .method assembly hidebysig specialname static 
          [mscorlib]System.Globalization.CultureInfo 
          get_Culture() cil managed
  {
    // Code size       11 (0xb)
    .maxstack  1
    .locals init ([mscorlib]System.Globalization.CultureInfo V_0)
    IL_0000:  nop
    IL_0001:  ldsfld     [mscorlib]System.Globalization.CultureInfo Updater.Properties.Resources::resourceCulture
    IL_0006:  stloc.0
    IL_0007:  br.s       IL_0009

    IL_0009:  ldloc.0
    IL_000a:  ret
  } // end of method Resources::get_Culture

  .method assembly hidebysig specialname static 
          void  set_Culture([mscorlib]System.Globalization.CultureInfo 'value') cil managed
  {
    // Code size       8 (0x8)
    .maxstack  8
    IL_0000:  nop
    IL_0001:  ldarg.0
    IL_0002:  stsfld     [mscorlib]System.Globalization.CultureInfo Updater.Properties.Resources::resourceCulture
    IL_0007:  ret
  } // end of method Resources::set_Culture

  .property [mscorlib]System.Resources.ResourceManager
          ResourceManager()
  {
    .custom instance void [System]System.ComponentModel.EditorBrowsableAttribute::.ctor([System]System.ComponentModel.EditorBrowsableState) = ( 01 00 02 00 00 00 00 00 ) 
    .get [mscorlib]System.Resources.ResourceManager Updater.Properties.Resources::get_ResourceManager()
  } // end of property Resources::ResourceManager
  .property [mscorlib]System.Globalization.CultureInfo
          Culture()
  {
    .custom instance void [System]System.ComponentModel.EditorBrowsableAttribute::.ctor([System]System.ComponentModel.EditorBrowsableState) = ( 01 00 02 00 00 00 00 00 ) 
    .get [mscorlib]System.Globalization.CultureInfo Updater.Properties.Resources::get_Culture()
    .set void Updater.Properties.Resources::set_Culture([mscorlib]System.Globalization.CultureInfo)
  } // end of property Resources::Culture
} // end of class Updater.Properties.Resources


// =============================================================

// *********** DISASSEMBLY COMPLETE ***********************
