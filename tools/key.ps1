param([int]$Scan = 0x1C, [int]$Count = 1, [int]$HoldMs = 80)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class S {
  [StructLayout(LayoutKind.Sequential)] public struct KEYBDINPUT {
    public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo;
  }
  [StructLayout(LayoutKind.Explicit, Size=40)] public struct INPUT {
    [FieldOffset(0)] public uint type;
    [FieldOffset(8)] public KEYBDINPUT ki;
  }
  [DllImport("user32.dll", SetLastError=true)] public static extern uint SendInput(uint n, INPUT[] i, int cb);
}
"@
for ($i = 0; $i -lt $Count; $i++) {
  $down = New-Object S+INPUT
  $down.type = 1
  $down.ki.wScan = [uint16]$Scan
  $down.ki.dwFlags = 0x0008   # KEYEVENTF_SCANCODE
  $up = New-Object S+INPUT
  $up.type = 1
  $up.ki.wScan = [uint16]$Scan
  $up.ki.dwFlags = 0x0008 -bor 0x0002  # SCANCODE | KEYUP
  $arr = @($down, $up)
  $n = [S]::SendInput(2, $arr, [System.Runtime.InteropServices.Marshal]::SizeOf([Type][S+INPUT]))
  Write-Output "sent scan=$Scan inputs=$n"
  Start-Sleep -Milliseconds $HoldMs
}
