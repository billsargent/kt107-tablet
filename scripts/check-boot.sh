#!/usr/bin/env bash
# pass = adb reachable & Android 7.1 (sdk 25) booted
set -u
sleep 5
adb wait-for-device
for i in $(seq 1 60); do
  SDK=$(adb shell getprop ro.build.version.sdk 2>/dev/null | tr -d '\r')
  [ "$SDK" = "25" ] && { echo "PASS sdk=$SDK $(adb shell getprop ro.lineage.version 2>/dev/null | tr -d '\r')"; exit 0; }
  sleep 5
done
echo "FAIL: not booted (last sdk='${SDK:-}')"; adb devices -l; exit 1
