"""Installs the Windows 7 package on the bare machine of vm.py and uses it.

    try.py <win7.qcow2> <Sora-Setup-*-win7-x64.exe> <xray>

Screenshots and the guest's logs go to shots/. Every step runs even when an
earlier one failed, so one run shows everything there is to fix.
"""

import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

from vm import Machine

SETUP_FLAGS = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LANG=en"
TASKS = "desktopicon,startmenuicon,autostart,happlinks"
APP = r"C:\Program Files\Sora"
# The user of the test server below, which lives as long as this run.
UUID = "5b0b9d5e-3c0f-4c59-9d0a-6d1b8f1f7a07"
LINK = f"vless://{UUID}@10.0.2.2:8443?encryption=none&type=tcp#Windows7"

# Flutter tells UI Automation what is on the screen; prints the middle of the last match.
FIND = r"""
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms
$type = [Windows.Automation.AutomationElement]
$app = Get-Process sora | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $app) { 'Sora has no window'; exit }
$window = $type::FromHandle($app.MainWindowHandle)
$screen = [Windows.Forms.Screen]::PrimaryScreen.Bounds
foreach ($try in 1..6) {
    $all = @($window.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition))
    if ($all.Count -gt 12) { break }
    Start-Sleep -Milliseconds 700
}
"""
PRESS = FIND + r"""
$found = $all | Where-Object { $_.Current.Name -eq 'NAME' -and -not $_.Current.BoundingRectangle.IsEmpty } | Select-Object -Last 1
if ($found) { $box = $found.Current.BoundingRectangle
    '{0} {1}' -f [int](($box.X + $box.Width / 2) * 1024 / $screen.Width), [int](($box.Y + $box.Height / 2) * 768 / $screen.Height) }
"""
NAMES = FIND + "$all | ForEach-Object { $_.Current.Name } | Where-Object { $_ } | Select-Object -Unique"
SCREEN = r"""
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class Screen7 {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)] public struct Mode {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string name; public short a, b, size, extra; public int fields;
        public int x, y, orientation, output; public short c, d, e, f, g; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string form;
        public short pixels; public int bits, width, height, flags, rate, h, i, j, k, l, m, n, o; }
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] static extern int ChangeDisplaySettingsA(ref Mode mode, int flags);
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] static extern bool EnumDisplaySettingsA(string device, int index, ref Mode mode);
    public static int Set(int width, int height) { Mode mode = new Mode(); mode.size = (short)Marshal.SizeOf(typeof(Mode));
        EnumDisplaySettingsA(null, -1, ref mode);
        mode.width = width; mode.height = height; mode.fields = 0x180000; return ChangeDisplaySettingsA(ref mode, 0); }
}
'@
[Screen7]::Set(1024, 768)
"""
WEB = "try { (New-Object Net.WebClient).DownloadString('http://%s/').Length } catch { 'no answer: ' + $_.Exception.InnerException.Message }"

failures = []


def check(name, passed, detail=""):
    print(f"{'ok  ' if passed else 'FAIL'} {name} {detail}".rstrip(), flush=True)
    if not passed:
        failures.append(name)


def serve(xray):
    """A VLESS server on the runner; its access log shows what came through the tunnel."""
    config = {
        "log": {"access": str(pathlib.Path("shots/server.log").resolve()), "loglevel": "warning"},
        "inbounds": [{"port": 8443, "listen": "127.0.0.1", "protocol": "vless",
                      "settings": {"clients": [{"id": UUID}], "decryption": "none"},
                      "streamSettings": {"network": "tcp"}}],
        "outbounds": [{"protocol": "freedom"}],
    }
    pathlib.Path("server.json").write_text(json.dumps(config))
    return subprocess.Popen([xray, "run", "-c", "server.json"])


def main(image, setup, xray):
    share = pathlib.Path("share")
    share.mkdir(exist_ok=True)
    shutil.copy(setup, share / "setup.exe")
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-b", str(pathlib.Path(image).resolve()), "-F", "qcow2",
                    "try.qcow2"], check=True)
    machine = Machine("try.qcow2", share, "shots")
    server = serve(xray)
    try:
        machine.wait(10, "boot")
        steps(machine)
        (pathlib.Path("shots") / "events.txt").write_text(machine.run(
            "Get-EventLog Application -Newest 40 | Where-Object { $_.EntryType -ne 'Information' } |"
            " Format-List TimeGenerated, Source, Message; Get-EventLog System -Newest 60 |"
            " Where-Object { $_.EntryType -eq 'Error' } | Format-List TimeGenerated, Source, Message"))
        machine.stop()
    finally:
        server.terminate()
    print("failed:", ", ".join(failures) or "nothing")
    return bool(failures)


def press(machine, name, wait=3):
    place = machine.run(PRESS.replace("NAME", name)).split()
    if len(place) != 2 or not all(part.lstrip("-").isdigit() for part in place):
        check(f"press {name}", False, " ".join(place)[:200])
        return
    machine.click(*map(int, place))
    time.sleep(wait)


def names(machine):
    print("on screen:", " | ".join(machine.run(NAMES).split("\r\n"))[:900], flush=True)


def passed_the_server(host_part=""):
    log = pathlib.Path("shots/server.log")
    return len([line for line in log.read_text().splitlines() if "accepted" in line and host_part in line]) if log.exists() else 0


def steps(machine):
    install(machine)
    if "service" in failures:
        # Nothing to use; the log of the installer says why.
        return
    for step in (link, engines, connect, survive, idle, restart, remove):
        print(f"== {step.__name__}", flush=True)
        try:
            step(machine)
        except (SystemExit, OSError) as error:
            check(step.__name__, False, str(error))


def install(machine):
    print(machine.run("(Get-WmiObject Win32_OperatingSystem | Select-Object Caption, CSDVersion, OSArchitecture |"
                      " Format-List | Out-String).Trim(); (Get-WmiObject Win32_VideoController).Name"))
    print("screen:", machine.run(SCREEN))
    machine.fetch("setup.exe", r"C:\agent\setup.exe")
    machine.run(r"Start-Process C:\agent\setup.exe -ArgumentList '/LANG=en'")
    time.sleep(12)
    machine.shot("01-installer")
    machine.run("Get-Process setup* | Stop-Process -Force")
    code = machine.run(rf"$p = Start-Process C:\agent\setup.exe -ArgumentList '{SETUP_FLAGS} /TASKS={TASKS}"
                       r" /LOG=C:\agent\setup.log' -PassThru; $p.Handle | Out-Null; $p.WaitForExit(240000) | Out-Null; $p.ExitCode", 6)
    check("silent installation", code == "0", code)
    (machine.shots / "setup.log").write_text(machine.run(r"Get-Content C:\agent\setup.log | Select-Object -Last 80 | Out-String"))
    time.sleep(15)
    check("service", machine.run("(Get-Service SoraCore).Status") == "Running")
    running = machine.run("@(Get-Process sora -ErrorAction SilentlyContinue).Count")
    check("app after installation", running == "1", running)
    machine.run(rf"& '{APP}\sora.exe'")
    time.sleep(8)
    machine.shot("02-first-start")
    names(machine)


def link(machine):
    print(machine.run("dxdiag /t C:\\agent\\dx.txt; Start-Sleep 15; Select-String 'DDI Version|Feature Levels|Driver Model|Card name'"
                      " C:\\agent\\dx.txt | ForEach-Object { $_.Line.Trim() }"))
    print(machine.run("Get-Process sora | ForEach-Object { $_.Modules } | Where-Object { $_.ModuleName -match 'd3d|dxgi|warp|dcomp' } |"
                      " ForEach-Object { $_.FileName + ' ' + $_.FileVersion }"))
    machine.run(rf"& '{APP}\sora.exe' '{LINK}'")
    time.sleep(6)
    machine.shot("03-link")
    names(machine)
    press(machine, "Add", 5)
    machine.shot("04-added")
    names(machine)


def engines(machine):
    for engine in ("sing-box", "xray", "mihomo", "olcrtc", "byedpi"):
        flag = {"sing-box": "version", "xray": "version", "mihomo": "-v"}.get(engine, "--help")
        out = machine.run(rf"& '{APP}\core\engines\{engine}.exe' {flag} 2>&1 | Out-String; 'code ' + $LASTEXITCODE")
        crashed = re.search(r"code -\d{6,}", out)
        check(f"{engine} starts", bool(out) and "is not recognized" not in " ".join(out.split()) and not crashed, out.splitlines()[0][:90] if out else "")


def connect(machine):
    print("before:", machine.run(WEB % "example.com"))
    press(machine, "Not connected", 15)
    machine.shot("05-connected")
    names(machine)
    print(machine.run("Get-WmiObject Win32_NetworkAdapter | Where-Object { $_.NetEnabled } | ForEach-Object { $_.Name };"
                      " (route print -4 | Select-String ' 0.0.0.0 | 128.0.0.0 ' | Out-String).Trim()"))
    before = passed_the_server()
    for host in ("example.com", "www.wikipedia.org"):
        print(host, machine.run(WEB % host))
    check("traffic goes through the server", passed_the_server() > before)
    print(machine.run("Get-Process sora, sora-core, sing-box, xray, mihomo -ErrorAction SilentlyContinue |"
                      " ForEach-Object { $_.Name + ' ' + [int]($_.PrivateMemorySize64 / 1MB) + ' MB' }"))


def survive(machine):
    """An engine that dies must come back, and nothing may leave past the tunnel meanwhile."""
    print("killed:", machine.run("$names = 'sing-box', 'xray', 'mihomo'; foreach ($p in Get-Process $names"
                                 " -ErrorAction SilentlyContinue) { $p.Name; $p.Kill() }; " + WEB % "example.org"))
    time.sleep(12)
    before = passed_the_server()
    print("after:", machine.run(WEB % "example.net"))
    check("traffic returns after the engine dies", passed_the_server() > before)
    machine.shot("06-after-kill")
    print("core killed:", machine.run("Get-Process sora-core | ForEach-Object { $_.Kill() }; " + WEB % "example.org"))
    time.sleep(20)
    machine.shot("07-after-core-kill")
    names(machine)
    check("service returns", machine.run("(Get-Service SoraCore).Status") == "Running")


def idle(machine):
    count = "(Get-Process sora, sora-core | Measure-Object CPU -Sum).Sum"
    print("processor seconds in 20:", machine.run(f"$a = {count}; Start-Sleep 20; {count} - $a"))
    for name in ("Modes", "Speed", "Extensions", "Settings"):
        press(machine, name, 3)
        machine.shot(f"08-{name.lower()}")
    press(machine, "Home", 2)


def restart(machine):
    machine.run("Remove-Item C:\\agent\\setup.log; shutdown /r /t 3 /f")
    time.sleep(20)
    machine.wait(8, "restart")
    time.sleep(40)
    running = machine.run("@(Get-Process sora -ErrorAction SilentlyContinue).Count")
    check("starts with Windows", running == "1", running)
    check("service after a restart", machine.run("(Get-Service SoraCore).Status") == "Running")
    print("after a restart:", machine.run(WEB % "example.com"))
    machine.shot("09-restarted")
    machine.run(rf"& '{APP}\sora.exe'")
    time.sleep(5)
    machine.shot("10-opened-from-tray")


def remove(machine):
    code = machine.run(rf"$p = Start-Process '{APP}\unins000.exe' -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'"
                       " -PassThru; $p.Handle | Out-Null; $p.WaitForExit(120000) | Out-Null; $p.ExitCode")
    time.sleep(5)
    left = machine.run(rf"@(Get-Service SoraCore -ErrorAction SilentlyContinue).Count; Test-Path '{APP}\sora.exe'")
    check("removal", code == "0" and left.split() == ["0", "False"], f"{code} {left.split()}")
    web = machine.run(WEB % "example.com")
    check("network after removal", web.isdigit(), web)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
