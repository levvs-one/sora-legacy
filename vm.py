"""Drives the Windows 7 test machine: boots it in QEMU, runs commands in it, takes screenshots."""

import http.server
import json
import pathlib
import queue
import shutil
import socket
import subprocess
import threading
import time


# A processor of 2008, without AVX.
CPU = "Nehalem"
# Setup shows progress more often than this; a caret blinking is not progress.
STILL_MINUTES = 12
BLINK = 40


class Machine:
    def __init__(self, disk, share, shots, memory=2048, cores=2, extra=()):
        self.share, self.shots = pathlib.Path(share), pathlib.Path(shots)
        self.shots.mkdir(parents=True, exist_ok=True)
        self.commands, self.results, self.seen = queue.Queue(), queue.Queue(), threading.Event()
        machine = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *arguments):
                super().__init__(*arguments, directory=str(machine.share))

            def log_message(self, *_):
                pass

            def do_GET(self):
                if self.path != "/next":
                    return super().do_GET()
                machine.seen.set()
                try:
                    body = machine.commands.get_nowait().encode()
                except queue.Empty:
                    body = b""
                self.answer(body)

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/done":
                    machine.results.put(body.decode("utf-8", "replace"))
                else:
                    (machine.shots / pathlib.PurePosixPath(self.path).name).write_bytes(body)
                self.answer(b"")

            def answer(self, body):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        pathlib.Path("qmp.sock").unlink(missing_ok=True)
        self.process = subprocess.Popen([
            "qemu-system-x86_64", "-enable-kvm", "-cpu", CPU, "-machine", "q35", "-m", str(memory), "-smp", str(cores),
            "-drive", f"file={disk},if=ide,index=0,cache=unsafe", "-vga", "std", "-display", "none",
            "-netdev", "user,id=net", "-device", "e1000,netdev=net", "-usb", "-device", "usb-tablet",
            "-rtc", "base=utc", "-qmp", "unix:qmp.sock,server=on,wait=off", *extra])
        for _ in range(50):
            try:
                self.monitor = socket.socket(socket.AF_UNIX)
                self.monitor.connect("qmp.sock")
                break
            except OSError:
                time.sleep(0.2)
        self.lines = self.monitor.makefile("r")
        self.lines.readline()
        self.qmp("qmp_capabilities")

    def qmp(self, command, **arguments):
        self.monitor.sendall(json.dumps({"execute": command, "arguments": arguments}).encode() + b"\n")
        while True:
            answer = json.loads(self.lines.readline())
            if "return" in answer or "error" in answer:
                return answer

    def shot(self, name):
        self.qmp("screendump", filename=str((self.shots / f"{name}.png").resolve()), format="png")

    def wait(self, minutes, name, by_hand=True):
        """Until the agent of a freshly started Windows asks for work."""
        self.seen.clear()
        started = changed = time.time()
        last, frame = b"", 0
        while not self.seen.wait(30):
            if self.process.poll() is not None:
                raise SystemExit(f"{name}: the machine stopped")
            self.shot("current")
            picture = (self.shots / "current.png").read_bytes()
            if abs(len(picture) - len(last)) > BLINK:
                last, changed = picture, time.time()
                # Every fourth new picture, to follow the installation afterwards.
                if frame % 4 == 0:
                    self.shot(f"{name}-{frame:03}")
                frame += 1
            minute = (time.time() - started) / 60
            # A window waiting for an answer, such as the offer to restart after a
            # new device, holds back everything Windows starts by itself.
            if by_hand and minute >= 2:
                print(f"{name}: {minute:.1f} min, silent", flush=True)
                self.keys("esc")
                if minute >= 3:
                    self.start_agent()
            if minute > minutes or time.time() - changed > STILL_MINUTES * 60:
                raise SystemExit(f"{name}: no answer in {minute:.0f} minutes")
        print(f"{name}: Windows answers after {(time.time() - started) / 60:.0f} minutes", flush=True)

    def run(self, command, minutes=3):
        self.commands.put(command)
        try:
            return self.results.get(timeout=minutes * 60).strip()
        except queue.Empty:
            self.shot("stuck")
            raise SystemExit(f"no result in {minutes} minutes: {command[:200]}")

    def fetch(self, name, target):
        return self.run(f"(New-Object Net.WebClient).DownloadFile('http://10.0.2.2:8000/{name}', '{target}')", 10)

    def click(self, x, y, button="left"):
        """Coordinates of a 1024x768 screen."""
        scale = lambda value, size: int(value * 32767 / size)
        self.qmp("input-send-event", events=[
            {"type": "abs", "data": {"axis": "x", "value": scale(x, 1024)}},
            {"type": "abs", "data": {"axis": "y", "value": scale(y, 768)}}])
        for down in (True, False):
            self.qmp("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": button}}])
            time.sleep(0.1)

    def keys(self, *names):
        self.qmp("send-key", keys=[{"type": "qcode", "data": name} for name in names])
        time.sleep(0.15)

    def start_agent(self):
        """Through the Run window, for a Windows that did not start it itself."""
        self.keys("meta_l", "r")
        time.sleep(2)
        named = {" ": ("spc",), "-": ("minus",), ".": ("dot",), "\\": ("backslash",), ":": ("shift", "semicolon")}
        for letter in "powershell -windowstyle hidden -executionpolicy bypass -file c:\\agent\\agent.ps1":
            self.keys(*named.get(letter, (letter,)))
        self.keys("ret")

    def stop(self):
        self.commands.put("shutdown /s /t 0 /f")
        try:
            self.process.wait(300)
        except subprocess.TimeoutExpired:
            self.shot("stop")
            self.process.kill()
        self.server.shutdown()


def install(iso, service_pack, disk):
    """A bare Windows 7 SP1, without any later update: the hardest case."""
    here = pathlib.Path(__file__).parent
    share = pathlib.Path("share")
    share.mkdir(exist_ok=True)
    shutil.move(service_pack, share / "sp1.exe")
    config = pathlib.Path("config")
    config.mkdir(exist_ok=True)
    for name in ("autounattend.xml", "first.cmd", "agent.ps1"):
        # cmd.exe needs CRLF.
        (config / name).write_bytes((here / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    subprocess.run(["genisoimage", "-quiet", "-J", "-r", "-o", "config.iso", "config"], check=True)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "work.qcow2", "40G"], check=True)
    machine = Machine("work.qcow2", share, "shots", memory=4096, cores=2, extra=(
        "-drive", f"file={iso},if=ide,index=1,media=cdrom", "-drive", "file=config.iso,if=ide,index=2,media=cdrom",
        "-boot", "order=cd"))
    machine.wait(45, "setup", by_hand=False)
    print(machine.run("(Get-WmiObject Win32_OperatingSystem).Version"), flush=True)
    machine.fetch("sp1.exe", "C:\\agent\\sp1.exe")
    machine.commands.put("Start-Process C:\\agent\\sp1.exe -ArgumentList '/quiet','/forcerestart' -Wait")
    version, silent = "", 0
    started = time.time()
    while "7601" not in version:
        minute = int((time.time() - started) / 60)
        if minute > 110:
            machine.shot("sp1-stuck")
            raise SystemExit("the service pack did not install")
        time.sleep(30)
        silent = 0 if machine.seen.is_set() else silent + 1
        machine.seen.clear()
        if silent % 10 == 0:
            machine.shot(f"sp1-{minute:03}")
            print(f"{minute} min: {'silent' if silent else 'answers'}, Windows {version.strip()}", flush=True)
        # The service pack reports success in a window, and Windows starts
        # nothing else until somebody closes it. It has no focus, so no key does.
        if silent:
            machine.click(797, 591)
        if silent and silent % 10 == 0:
            machine.start_agent()
        if machine.commands.empty():
            machine.commands.put("(Get-WmiObject Win32_OperatingSystem).Version")
        while not machine.results.empty():
            version = machine.results.get()
    print("service pack installed:", version.strip(), flush=True)
    machine.run("Remove-Item C:\\agent\\sp1.exe; vsp1cln /quiet", 15)
    machine.shot("ready")
    machine.stop()
    subprocess.run(["qemu-img", "convert", "-c", "-O", "qcow2", "work.qcow2", disk], check=True)


if __name__ == "__main__":
    import sys
    install(*sys.argv[1:])
