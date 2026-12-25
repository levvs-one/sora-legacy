#!/usr/bin/env bash
# Starts Sora on an Android 7 emulator the size of an old phone: 1 GB of memory,
# two cores, no GPU. Leaves screenshots and the system log in shots/.
set -euo pipefail

apk=$1
sdk=${ANDROID_HOME:?}
package=io.github.levvs_one.sora
password=android7-test
export PATH="$sdk/cmdline-tools/latest/bin:$sdk/platform-tools:$sdk/emulator:$PATH"
export ANDROID_AVD_HOME="$PWD/avd"
mkdir -p shots "$ANDROID_AVD_HOME"

shot() { timeout 30 adb exec-out screencap -p >"shots/$1.png"; }
screen() { adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 && adb shell cat /sdcard/ui.xml | tr '>' '>\n' | grep -oE '(text|content-desc)="[^"]+"' | sort -u; }

(yes || true) | sdkmanager "system-images;android-24;google_apis;x86_64" emulator >/dev/null
echo no | avdmanager --silent create avd --name old --package "system-images;android-24;google_apis;x86_64" --device "Nexus 4" --force
printf 'hw.ramSize=1024\nhw.cpu.ncore=2\ndisk.dataPartition.size=3G\n' >>"$ANDROID_AVD_HOME/old.avd/config.ini"
emulator -avd old -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect >shots/emulator.log 2>&1 &
emulator=$!
finish() {
	timeout 20 adb logcat -d >shots/logcat.txt 2>/dev/null || true
	tail -n 40 shots/emulator.log
	kill "$emulator" 2>/dev/null || true
}
trap finish EXIT
for _ in $(seq 90); do
	kill -0 "$emulator" || { echo "the emulator stopped" >&2; exit 1; }
	[ "$(timeout 5 adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break
	sleep 2
done
timeout 5 adb devices
timeout 10 adb shell getprop ro.build.version.release
adb logcat -c

timeout 240 adb install -r "$apk"
adb shell appops set $package ACTIVATE_VPN allow || true
timeout 90 adb shell am start -W -n $package/.MainActivity
sleep 15
shot 1-start
screen || true

# A server of our own on the host, which the emulator sees as 10.0.2.2.
link="ss://$(printf 'aes-256-gcm:%s' "$password" | base64 -w0)@10.0.2.2:8388#Android7"
timeout 60 adb shell am start -W -a android.intent.action.VIEW -d "'$link'" $package || true
sleep 8
shot 2-link
screen || true

adb shell pidof $package
adb shell ps | grep -E "sora|u0_a" || true
adb shell dumpsys meminfo $package | grep -E "TOTAL|Java Heap|Native Heap" | head -5
if adb logcat -d | grep -E "FATAL EXCEPTION|Fatal signal|NoSuchMethodError|NoClassDefFoundError|UnsatisfiedLinkError"; then
	echo "Sora or its libraries failed" >&2
	exit 1
fi
