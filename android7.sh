#!/usr/bin/env bash
# Starts Sora on an Android 7 emulator the size of an old phone: 1 GB of memory,
# two cores, no GPU. Leaves screenshots and the system log in shots/.
set -euo pipefail

apk=$1
sdk=${ANDROID_HOME:?}
package=io.github.levvs_one.sora.legacy
password=android7-test
export PATH="$sdk/cmdline-tools/latest/bin:$sdk/platform-tools:$sdk/emulator:$PATH"
export ANDROID_AVD_HOME="$PWD/avd"
mkdir -p shots "$ANDROID_AVD_HOME"

shot() { timeout 30 adb exec-out screencap -p >"shots/$1.png"; }
# Presses what has this name or text; uiautomator also turns Flutter's semantics on.
press() {
	local bounds
	adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true
	bounds=$(adb shell cat /sdcard/ui.xml | sed 's/>/>\n/g' | grep -E "(text|content-desc)=\"$1\"" | tail -1 | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | tr -c '0-9\n' ' ')
	[ -n "$bounds" ] || { echo "nothing is named $1"; return 1; }
	set -- $bounds
	adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2))
}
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
cat >server.json <<CONFIG
{"log": {"access": "$PWD/shots/server.log", "loglevel": "warning"},
 "inbounds": [{"port": 8388, "listen": "127.0.0.1", "protocol": "shadowsocks",
   "settings": {"method": "aes-256-gcm", "password": "$password", "network": "tcp,udp"}}],
 "outbounds": [{"protocol": "freedom"}]}
CONFIG
./xray run -c server.json >shots/xray.log 2>&1 &

timeout 240 adb install -r "$apk"
adb shell appops set $package ACTIVATE_VPN allow || true
timeout 90 adb shell am start -W -n $package/io.github.levvs_one.sora.MainActivity
sleep 15
shot 1-start
screen || true

press Skip || true
sleep 1

# A server of our own on the host, which the emulator sees as 10.0.2.2.
link="ss://$(printf 'aes-256-gcm:%s' "$password" | base64 -w0)@10.0.2.2:8388#Android7"
timeout 60 adb shell am start -W -a android.intent.action.VIEW -d "'$link'" $package || true
sleep 8
shot 2-link
screen || true

press Add || true
sleep 6
shot 3-added
screen || true
press "Not connected" || true
sleep 4
shot 3-connecting
sleep 9
shot 4-connected
screen || true
adb shell ip addr show | grep -A3 tun || echo "no tunnel"
for host in example.com www.wikipedia.org; do
	timeout 20 adb shell "printf 'HEAD / HTTP/1.0\r\nHost: $host\r\n\r\n' | nc -w 8 $host 80 | head -1" || true
done
echo "the server saw:"
tail -n 20 shots/server.log || true
grep -q accepted shots/server.log || { echo "nothing came through the tunnel" >&2; failed=1; }
adb shell input keyevent HOME
sleep 5
adb shell am start -n $package/io.github.levvs_one.sora.MainActivity >/dev/null
sleep 4
shot 5-back
# The catalog opens only if the app brings roots newer than the system's.
press Extensions || true
sleep 15
shot 6-extensions
screen || true

adb shell pidof $package
adb shell dumpsys meminfo $package | grep TOTAL | head -2
if adb logcat -d | grep -E "FATAL EXCEPTION|Fatal signal" -A4 | grep "$package"; then
	echo "Sora failed" >&2
	failed=1
fi
exit "${failed:-0}"
