#!/usr/bin/env bash
# Breaks the network of this Linux on purpose and lets Sora repair it and put it back. Runs as root.
set -u
core=./core; failed=0
problems() { $core -network check | jq -r '.Problems[]?.ID' | sort -u | tr '\n' ' '; }
fault() { # <problem> <break> <show> <mend>
  local before broken repaired back line
  before=$(eval "$3"); eval "$2" >/dev/null 2>&1; sleep 1; broken=$(eval "$3")
  local seen; seen=$(problems)
  if [[ " $seen" != *" $1 "* ]]; then echo "FAIL $1: not found, saw [$seen]"; failed=$((failed+1)); eval "$4" >/dev/null 2>&1; return; fi
  line=$($core -network fix "$1"); repaired=$(eval "$3"); local after; after=$(problems)
  if [ "$(jq -r .fixed <<<"$line")" != true ] || [ -n "$after" ]; then echo "FAIL $1: $line, left [$after]"; failed=$((failed+1)); fi
  $core -network undo; back=$(eval "$3")
  eval "$4" >/dev/null 2>&1; sleep 1
  echo "done $1"; printf '  was      %s\n  broken   %s\n  repaired %s\n  put back %s\n' "$before" "$broken" "$repaired" "$back"
}
echo "untouched: [$(problems)]"; ls -l /etc/resolv.conf
fault dns-static-dead 'rm /etc/resolv.conf; echo nameserver 192.0.2.53 > /etc/resolv.conf' 'readlink /etc/resolv.conf || cat /etc/resolv.conf' 'ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf'
fault dns-service 'systemctl disable --now systemd-resolved' 'echo $(systemctl is-enabled systemd-resolved) $(systemctl is-active systemd-resolved)' 'systemctl enable --now systemd-resolved'
cp -p /etc/hosts hosts.was
fault hosts-dead 'echo "192.0.2.80 example.com www.example.com" >> /etc/hosts' 'grep example /etc/hosts; stat -c "%a %U" /etc/hosts' 'cp -p hosts.was /etc/hosts'
timedatectl set-ntp false; systemctl stop chrony 2>/dev/null
fault clock-wrong 'date -s "-47 minutes"' 'date +%H:%M' 'true'
timedatectl set-ntp true; systemctl start chrony 2>/dev/null
echo "untouched: [$(problems)]"; echo "failed: $failed"; exit $failed
