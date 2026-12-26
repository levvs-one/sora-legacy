# Walks through the installer as a person does and photographs each page.
Add-Type -AssemblyName System.Drawing, System.Windows.Forms, UIAutomationClient, UIAutomationTypes
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class Win {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int s);
  public struct RECT { public int L, T, R, B; }
}
'@
mkdir shots -Force | Out-Null
$ui = [Windows.Automation.AutomationElement]
function Find-Setup {
  for ($i = 0; $i -lt 60; $i++) {
    $c = New-Object Windows.Automation.PropertyCondition($ui::ClassNameProperty, 'TWizardForm')
    $w = $ui::RootElement.FindFirst('Children', $c); if ($w) { return $w }; Start-Sleep -Milliseconds 500
  }
  throw 'no installer window'
}
function Texts($w) { ($w.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | Where-Object { -not $_.Current.IsOffscreen -and $_.Current.Name } | ForEach-Object { $_.Current.Name }) -join ' | ' }
function Shoot($w, $name) {
  $h = [IntPtr]$w.Current.NativeWindowHandle; [void][Win]::SetForegroundWindow($h); Start-Sleep -Milliseconds 500
  $r = New-Object Win+RECT; [void][Win]::DwmGetWindowAttribute($h, 9, [ref]$r, 16)
  $b = New-Object Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T); $g = [Drawing.Graphics]::FromImage($b)
  $g.CopyFromScreen($r.L, $r.T, 0, 0, $b.Size); $b.Save("$pwd\shots\$name.png"); "$name : $(Texts $w)"
}
function Press($w, $text) {
  $b = $w.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($ui::NameProperty, $text))) | Select-Object -First 1
  if (-not $b) { throw "no button $text in $(Texts $w)" }
  [void][Win]::PostMessage([IntPtr]$b.Current.NativeWindowHandle, 0xF5, 0, 0)
}
function Wait-Text($text) { for ($i = 0; $i -lt 120; $i++) { $w = Find-Setup; if ((Texts $w) -match $text) { return $w }; Start-Sleep -Milliseconds 250 }; throw "never saw $text, saw $(Texts $w)" }
function Links { "desktop: $(Test-Path "$env:PUBLIC\Desktop\Sora.lnk"), start: $(Test-Path "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Sora.lnk"), running: $((Get-Process sora -ErrorAction SilentlyContinue | Measure-Object).Count), ran: $(Test-Path $env:PUBLIC\sora-ran.txt)" }

foreach ($light in 1, 0) {
  Set-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize AppsUseLightTheme $light
  $t = if ($light) { 'light' } else { 'dark' }
  Start-Process .\files\old.exe '/LANG=ru /LOG=old.log'
  $w = Find-Setup; Start-Sleep 1; Shoot $w "$t-1-choices"
  if ($light) { $i = $w.FindAll('Descendants', [Windows.Automation.Condition]::TrueCondition) | Where-Object { $_.Current.Name -eq 'Ярлык на рабочем столе' }; "desktop choice: $($i.Current.ControlType.ProgrammaticName)" }
  Press $w 'Установить'; Start-Sleep -Milliseconds 700; try { Shoot (Find-Setup) "$t-2-copying" } catch { "$_" }
  $w = Wait-Text 'Открыть Sora'; Shoot $w "$t-3-done"; Press $w 'Закрыть'; Start-Sleep 3; "closed: $(Links)"
  Remove-Item "$env:PUBLIC\Desktop\Sora.lnk" -ErrorAction SilentlyContinue
  Start-Process .\files\new.exe '/LANG=ru /LOG=new.log'
  $w = Wait-Text 'Открыть Sora'; Shoot $w "$t-4-updated"; Press $w 'Открыть Sora'; Start-Sleep 3; "opened: $(Links)"
  Start-Process .\files\old.exe '/LANG=ru'; $w = Find-Setup; Start-Sleep 1; Shoot $w "$t-5-older"; Press $w 'Отмена'; Start-Sleep 1
  [Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep 2
  Get-Process old*, new*, sora -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Process -Wait 'C:\Program Files\Sora\unins000.exe' '/VERYSILENT /DELETEDATA'; Start-Sleep 2; "removed: $(Links), folder $(Test-Path 'C:\Program Files\Sora')"
}
Select-String 'Exception|error' old.log, new.log | Select-Object -First 10
