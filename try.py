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

SETUP_FLAGS = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LANG=ru"
APP = r"C:\Program Files\Sora"
# The user of the test server below, which lives as long as this run.
UUID = "5b0b9d5e-3c0f-4c59-9d0a-6d1b8f1f7a07"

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


def steps(machine):
    print(machine.run("(Get-WmiObject Win32_OperatingSystem | Select-Object Caption, CSDVersion, OSArchitecture |"
                      " Format-List | Out-String).Trim(); (Get-WmiObject Win32_VideoController).Name"))
    machine.fetch("setup.exe", r"C:\agent\setup.exe")

    machine.run(r"Start-Process C:\agent\setup.exe -ArgumentList '/LANG=ru'")
    time.sleep(12)
    machine.shot("01-installer")
    machine.run("Get-Process setup* | Stop-Process -Force")

    code = machine.run(rf"$p = Start-Process C:\agent\setup.exe -ArgumentList '{SETUP_FLAGS} /LOG=C:\agent\setup.log'"
                       " -PassThru; $p.WaitForExit(240000) | Out-Null; $p.ExitCode", 6)
    check("silent installation", code == "0", code)
    time.sleep(20)
    check("service", machine.run("(Get-Service SoraCore).Status") == "Running")
    check("app after installation", machine.run("@(Get-Process sora -ErrorAction SilentlyContinue).Count") == "1")
    machine.shot("02-first-start")
    (machine.shots / "setup.log").write_text(machine.run(r"Get-Content C:\agent\setup.log -Tail 60 | Out-String"))

    link = f"vless://{UUID}@10.0.2.2:8443?encryption=none&type=tcp#Windows7"
    machine.run(rf"& '{APP}\sora.exe' '{link}'")
    time.sleep(6)
    machine.shot("03-link")

    for engine in ("sing-box", "xray", "mihomo", "olcrtc", "byedpi"):
        flag = {"sing-box": "version", "xray": "version", "mihomo": "-v"}.get(engine, "--help")
        out = machine.run(rf"& '{APP}\core\engines\{engine}.exe' {flag} 2>&1 | Out-String; 'code ' + $LASTEXITCODE")
        crashed = re.search(r"code -\d{6,}", out)
        check(f"{engine} starts", bool(out) and not crashed, out.splitlines()[0][:90] if out else "")

    memory = machine.run("Get-Process sora, sora-core -ErrorAction SilentlyContinue |"
                         " ForEach-Object { $_.Name + ' ' + [int]($_.PrivateMemorySize64 / 1MB) + ' MB' }")
    print("memory:", " ".join(memory.split()))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
