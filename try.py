"""Installs the Windows 7 package on the bare machine of vm.py and uses it.

    try.py <win7.qcow2> <Sora-Legacy-Setup-*-x64.exe> <xray>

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
TASKS = "desktopicon,startmenuicon,autostart,happlinks,driverupdates"
APP = r"C:\Program Files\Sora"
# The user of the test server below, which lives as long as this run.
UUID = "5b0b9d5e-3c0f-4c59-9d0a-6d1b8f1f7a07"
LINK = f"vless://{UUID}@10.0.2.2:8443?encryption=none&type=tcp#Windows7"

# Places in the 800x600 screen of the machine: UI Automation of Windows 7 sees
# only one Flutter view, without what is in it.
SWITCH = (432, 287)
MODES = {"TUN": (338, 427), "Proxy": (413, 427), "Zapret": (490, 427)}
RAIL = {"home": 126, "speed": 173, "extensions": 221, "traffic": 270, "notices": 318, "rules": 366, "log": 414, "settings": 462}
SKIP_TOUR, OWN_SERVER, PASTE_LINK, SAVE = (458, 359), (320, 489), (230, 176), (400, 498)
ENGINES = "Get-Process sing-box, xray, mihomo -ErrorAction SilentlyContinue"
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


def open_app(machine, wait):
    """Started by WMI: a child of PowerShell would hold its output open."""
    machine.run(rf'''([wmiclass]'Win32_Process').Create('"{APP}\sora.exe"').ReturnValue''')
    time.sleep(wait)


def click(machine, place, wait=2.0):
    machine.click(place[0] * 1024 / 800, place[1] * 768 / 600)
    time.sleep(wait)


def passed_the_server(host_part=""):
    log = pathlib.Path("shots/server.log")
    return len([line for line in log.read_text().splitlines() if "accepted" in line and host_part in line]) if log.exists() else 0


def steps(machine):
    install(machine)
    if "service" in failures:
        # Nothing to use; the log of the installer says why.
        return
    for step in (engines, server, proxy, tun, each_engine, survive, zapret, idle, restart, remove):
        print(f"== {step.__name__}", flush=True)
        try:
            step(machine)
        except (SystemExit, OSError) as error:
            check(step.__name__, False, str(error))


def install(machine):
    print(machine.run("(Get-WmiObject Win32_OperatingSystem | Select-Object Caption, CSDVersion, OSArchitecture |"
                      " Format-List | Out-String).Trim(); (Get-WmiObject Win32_VideoController).Name"))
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
    open_app(machine, 8)
    machine.shot("02-first-start")
    print("updates:", machine.run("Get-HotFix | ForEach-Object { $_.HotFixID }").split())
    reboot(machine, "updates")
    check("service after the updates", machine.run("(Get-Service SoraCore).Status") == "Running")


def reboot(machine, name):
    machine.run("shutdown /r /t 3 /f")
    time.sleep(25)
    machine.wait(20, name)
    time.sleep(40)


def server(machine):
    """Adds the server of this run the way a person does: by pasting its link."""
    open_app(machine, 6)
    click(machine, SKIP_TOUR)
    (machine.share / "link.txt").write_text(LINK)
    machine.fetch("link.txt", r"C:\agent\link.txt")
    machine.run(r"cmd /c 'clip < C:\agent\link.txt'")
    click(machine, OWN_SERVER, 3)
    machine.shot("03-own-server")
    click(machine, PASTE_LINK)
    machine.shot("04-pasted")
    click(machine, SAVE, 5)
    # A new window shows the top of the home screen, where the places are known.
    machine.run("Get-Process sora | Stop-Process -Force")
    open_app(machine, 10)
    machine.shot("05-added")


def engines(machine):
    for engine in ("sing-box", "xray", "mihomo", "olcrtc", "byedpi"):
        flag = {"sing-box": "version", "xray": "version", "mihomo": "-v"}.get(engine, "--help")
        out = machine.run(rf"& '{APP}\core\engines\{engine}.exe' {flag} 2>&1 | Out-String; 'code ' + $LASTEXITCODE")
        crashed = re.search(r"code -\d{6,}", out)
        check(f"{engine} starts", bool(out) and "is not recognized" not in " ".join(out.split()) and not crashed, out.splitlines()[0][:90] if out else "")


def traffic(machine, name):
    """Opens two sites and looks for them in the log of the server."""
    before = passed_the_server()
    answers = [machine.run(WEB % host) for host in ("example.com", "example.org")]
    passed = passed_the_server() - before
    running = machine.run(ENGINES + " | ForEach-Object { $_.Name }").split()
    check(f"traffic: {name}", passed > 0 and all(a.isdigit() for a in answers), f"{answers} {passed} {running}")


def no_proxy(machine, after):
    left = machine.run(r"(Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings').ProxyEnable")
    check(f"no system proxy after {after}", left in ("", "0"), left)


def proxy(machine):
    click(machine, MODES["Proxy"])
    click(machine, SWITCH, 12)
    machine.shot("06-proxy")
    before = passed_the_server()
    print(machine.run("$c = New-Object Net.WebClient; $c.Proxy = [Net.WebRequest]::GetSystemWebProxy();"
                      " try { $c.DownloadString('http://example.com/').Length } catch { $_.Exception.InnerException.Message }"))
    check("traffic: Proxy", passed_the_server() > before)
    click(machine, SWITCH, 5)
    no_proxy(machine, "disconnecting")


def tun(machine):
    click(machine, MODES["TUN"])
    click(machine, SWITCH, 20)
    machine.shot("07-tun")
    print(machine.run("(route print -4 | Select-String ' 0.0.0.0 | 128.0.0.0 ' | Out-String).Trim()"))
    traffic(machine, "TUN")
    print(machine.run("Get-Process sora, sora-core, sing-box, xray, mihomo -ErrorAction SilentlyContinue |"
                      " ForEach-Object { $_.Name + ' ' + [int]($_.PrivateMemorySize64 / 1MB) + ' MB' }"))
    click(machine, SWITCH, 6)
    web = machine.run(WEB % "example.com")
    check("network after disconnecting", web.isdigit(), web)


def pin(machine, engine):
    """The engine as the settings keep it; sing-box also needs its control port allowed."""
    keys = rf'"engine":"{engine}","controlPort":{str(engine == "sing-box").lower()},' if engine else ""
    machine.run(r"Get-Process sora | ForEach-Object { $_.Kill() }; Start-Sleep 2;"
                r" $file = $env:APPDATA + '\Sora\Sora\shared_preferences.json'; $text = [IO.File]::ReadAllText($file);"
                r""" $text = $text -replace '"(engine|controlPort)":("[^"]*"|true|false),?', '' -replace ',}$', '}';"""
                rf""" [IO.File]::WriteAllText($file, '{{{keys}' + $text.Substring(1))""")
    open_app(machine, 12)


def each_engine(machine):
    for engine in ("sing-box", "xray", "mihomo"):
        pin(machine, engine)
        click(machine, SWITCH, 20)
        machine.shot(f"08-{engine}")
        running = machine.run(ENGINES + " | ForEach-Object { $_.Name }").split()
        check(f"{engine} carries TUN", engine in running, str(running))
        traffic(machine, engine)
        click(machine, SWITCH, 6)
    pin(machine, "")
    click(machine, SWITCH, 20)


def zapret(machine):
    click(machine, SWITCH, 6)
    click(machine, MODES["Zapret"])
    click(machine, SWITCH, 15)
    machine.shot("11-zapret")
    running = machine.run("Get-Process byedpi -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }").split()
    check("Zapret runs", running == ["byedpi"], str(running))
    before = passed_the_server()
    answers = [machine.run(WEB % host) for host in ("example.com", "example.org", "example.net")]
    check("network under Zapret", all(a.isdigit() for a in answers) and passed_the_server() == before, str(answers))
    click(machine, SWITCH, 6)
    click(machine, MODES["TUN"])


def survive(machine):
    """An engine that dies must come back, and nothing may leave past the tunnel meanwhile."""
    print("killed:", machine.run("$names = 'sing-box', 'xray', 'mihomo'; foreach ($p in Get-Process $names"
                                 " -ErrorAction SilentlyContinue) { $p.Name; $p.Kill() }; " + WEB % "example.org"))
    time.sleep(12)
    before = passed_the_server()
    print("after:", machine.run(WEB % "example.net"))
    check("traffic returns after the engine dies", passed_the_server() > before)
    machine.shot("09-after-kill")
    print("core killed:", machine.run("Get-Process sora-core | ForEach-Object { $_.Kill() }; " + WEB % "example.org"))
    time.sleep(20)
    machine.shot("10-after-core-kill")
    check("service returns", machine.run("(Get-Service SoraCore).Status") == "Running")


def idle(machine):
    count = "(Get-Process sora, sora-core | Measure-Object CPU -Sum).Sum"
    print("processor seconds in 20:", machine.run(f"$a = {count}; Start-Sleep 20; {count} - $a"))
    for name, y in RAIL.items():
        click(machine, (40, y), 3)
        machine.shot(f"12-{name}")
    click(machine, (40, RAIL["home"]))


def restart(machine):
    reboot(machine, "restart")
    running = machine.run("@(Get-Process sora -ErrorAction SilentlyContinue).Count")
    check("starts with Windows", running == "1", running)
    check("service after a restart", machine.run("(Get-Service SoraCore).Status") == "Running")
    print("after a restart:", machine.run(WEB % "example.com"))
    machine.shot("13-restarted")
    open_app(machine, 5)
    machine.shot("14-opened-from-tray")


def remove(machine):
    """Removes Sora while it is the proxy of the system."""
    click(machine, MODES["Proxy"])
    click(machine, SWITCH, 12)
    machine.shot("15-before-removal")
    code = machine.run(rf"$p = Start-Process '{APP}\unins000.exe' -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'"
                       " -PassThru; $p.Handle | Out-Null; $p.WaitForExit(120000) | Out-Null; $p.ExitCode")
    time.sleep(5)
    left = machine.run(rf"@(Get-Service SoraCore -ErrorAction SilentlyContinue).Count; Test-Path '{APP}\sora.exe'")
    check("removal", code == "0" and left.split() == ["0", "False"], f"{code} {left.split()}")
    no_proxy(machine, "removal")
    web = machine.run(WEB % "example.com")
    check("network after removal", web.isdigit(), web)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
