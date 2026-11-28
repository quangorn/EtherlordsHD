param(
  [int]$Wait = 22,
  [Parameter(Mandatory = $true)][string]$GameDir
)
# Acceptance probe for `compat-ignorealttab` (docs/PATCHES.md): after the GOG
# IgnoreAltTab compat database is removed, do Alt+Tab and Win work, does the
# game survive switching away and back?  Expected output:
#   alt-tab held: switcher=1                 (the switcher window appears)
#   after alt-tab: fg=<foreign window>        (focus left the game)
#   after alt-tab back: fg=<game window>
#   game alive=True responding=True
#   after win: fg=...Windows.UI.Core.CoreWindow (Start menu opened)
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File tools/measure/alttab_ok.ps1 -GameDir "<install>"
Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class V {
  public delegate bool E(IntPtr h, IntPtr p);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool keybd_event(byte vk, byte sc, uint flags, IntPtr extra);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, IntPtr l, uint f, uint t, out IntPtr r);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool EnumWindows(E cb, IntPtr p);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public static string Cls(IntPtr h){var sb=new StringBuilder(128);GetClassName(h,sb,128);return sb.ToString();}
  public static string Txt(IntPtr h){var sb=new StringBuilder(256);GetWindowText(h,sb,256);return sb.ToString();}
  public static string Fg(){IntPtr h=GetForegroundWindow();uint p=0;GetWindowThreadProcessId(h,out p);return string.Format("0x{0:x} pid={1} cls={2} '{3}'",(long)h,p,Cls(h),Txt(h));}
  public static int Switcher(){int n=0;EnumWindows((h,p)=>{if(IsWindowVisible(h)){string c=Cls(h);if(c=="MultitaskingViewFrame"||c=="#32768")n++;}return true;},IntPtr.Zero);return n;}
  public static string[] Start(){var l=new List<string>();EnumWindows((h,p)=>{if(IsWindowVisible(h)){uint q;GetWindowThreadProcessId(h,out q);string c=Cls(h);if(c=="Windows.UI.Core.CoreWindow"||c=="XamlExplorerHostIslandWindow"||c.StartsWith("Windows.UI"))l.Add(string.Format("pid={0} {1} '{2}'",q,c,Txt(h)));}return true;},IntPtr.Zero);return l.ToArray();}
  public static bool Responding(IntPtr h){IntPtr r;return SendMessageTimeout(h,0,IntPtr.Zero,IntPtr.Zero,2,1000,out r)!=IntPtr.Zero;}
}
"@
[V]::SetProcessDPIAware() | Out-Null
function Key([byte]$v,[uint32]$f){[V]::keybd_event($v,0,$f,[IntPtr]::Zero)|Out-Null;Start-Sleep -Milliseconds 110}
Get-Process Etherlords -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 1
$p = Start-Process -FilePath ($GameDir+"/Etherlords.exe") -WorkingDirectory $GameDir -PassThru
Start-Sleep $Wait
$p.Refresh(); $h = $p.MainWindowHandle
if ($h -eq [IntPtr]::Zero) { Start-Sleep 8; $p.Refresh(); $h = $p.MainWindowHandle }
Write-Host ("game pid={0} hwnd={1} fg={2}" -f $p.Id, $h, [V]::Fg())
Write-Host ("responding before: {0}" -f [V]::Responding($h))

# Alt+Tab away
Key 0x12 0; Key 0x09 0; Start-Sleep -Milliseconds 600
Write-Host ("alt-tab held: switcher={0}" -f [V]::Switcher())
Key 0x09 2; Key 0x12 2; Start-Sleep -Milliseconds 900
Write-Host ("after alt-tab: fg={0}" -f [V]::Fg())

# Alt+Tab back
Key 0x12 0; Key 0x09 0; Start-Sleep -Milliseconds 600; Key 0x09 2; Key 0x12 2
Start-Sleep -Milliseconds 900
Write-Host ("after alt-tab back: fg={0}" -f [V]::Fg())
Start-Sleep -Seconds 2
$p.Refresh()
Write-Host ("game alive={0} responding={1} hwnd={2}" -f (-not $p.HasExited), [V]::Responding($h), $p.MainWindowHandle)

# Win key
Key 0x5B 0; Key 0x5B 2; Start-Sleep -Milliseconds 900
Write-Host ("after win: fg={0}" -f [V]::Fg())
Write-Host ("  start-like windows: {0}" -f (([V]::Start()) -join "; "))
Key 0x1B 0; Key 0x1B 2 | Out-Null
Start-Sleep -Milliseconds 500
# back to the game
[V]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 500
Write-Host ("back in game: fg={0} responding={1}" -f [V]::Fg(), [V]::Responding($h))
$p.Refresh()
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
