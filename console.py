"""Keeps the machine of vm.py running and does what in-<n>.py of the release says.

Answers with out-<n>.zip: the output and the screenshots. Ends after "stop" or
when the job runs out of time.
"""

import contextlib
import io
import os
import pathlib
import subprocess
import sys
import time
import traceback
import zipfile

import vm
import try_ as steps

REPO = os.environ["GITHUB_REPOSITORY"]


def gh(*arguments):
    return subprocess.run(["gh", "release", *arguments, "-R", REPO], capture_output=True, text=True)


def main(image, setup, xray):
    share, shots = pathlib.Path("share"), pathlib.Path("shots")
    share.mkdir()
    subprocess.run(["mv", setup, share / "setup.exe"], check=True)
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-b", str(pathlib.Path(image).resolve()), "-F", "qcow2",
                    "try.qcow2"], check=True)
    machine = vm.Machine("try.qcow2", share, shots)
    server = steps.serve(xray)
    space = {**vars(steps), "m": machine, "run": machine.run, "shot": machine.shot, "share": share, "vm": vm}
    number, end = 1, time.time() + 5.5 * 3600
    while time.time() < end:
        if gh("download", "packages", "-p", f"in-{number}.py", "-D", "in", "--clobber").returncode:
            time.sleep(4)
            continue
        code = pathlib.Path(f"in/in-{number}.py").read_text()
        if code.strip() == "stop":
            break
        for old in shots.glob("*.png"):
            old.unlink()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            try:
                exec(compile(code, f"in-{number}.py", "exec"), space)
            except (Exception, SystemExit):
                print(traceback.format_exc())
        with zipfile.ZipFile(f"out-{number}.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("out.txt", output.getvalue())
            for path in shots.glob("*.*"):
                archive.write(path, path.name)
        print(number, gh("upload", "packages", f"out-{number}.zip", "--clobber").stderr, flush=True)
        number += 1
    machine.process.kill()
    server.terminate()


main(*sys.argv[1:])
