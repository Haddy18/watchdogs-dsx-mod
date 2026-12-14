param([int]$Vk = 0x0D, [int]$Count = 1)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class K {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool f);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
}
"@
$p = Get-Process Watch_Dogs -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { Write-Output "no process"; exit 1 }
$h = $p.MainWindowHandle
[K]::ShowWindow($h, 9) | Out-Null
$fg = [K]::GetForegroundWindow()
$t1 = [K]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
$t2 = [K]::GetCurrentThreadId()
[K]::AttachThreadInput($t1, $t2, $true) | Out-Null
[K]::SetForegroundWindow($h) | Out-Null
[K]::AttachThreadInput($t1, $t2, $false) | Out-Null
Start-Sleep -Milliseconds 400
for ($i = 0; $i -lt $Count; $i++) {
  [K]::keybd_event([byte]$Vk, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 60
  [K]::keybd_event([byte]$Vk, 0, 2, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 400
}
Write-Output "sent vk=$Vk x$Count to $h"
