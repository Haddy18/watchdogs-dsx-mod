param([int]$X = 2560, [int]$Y = 720)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class M {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, System.Text.StringBuilder s, int n);
}
"@
[M]::SetCursorPos($X, $Y) | Out-Null
Start-Sleep -Milliseconds 200
[M]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
Start-Sleep -Milliseconds 80
[M]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
$sb = New-Object System.Text.StringBuilder 256
[M]::GetWindowText([M]::GetForegroundWindow(), $sb, 256) | Out-Null
Write-Output "clicked $X,$Y  foreground=$($sb.ToString())"
