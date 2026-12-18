#!/usr/bin/env bash
# usage: flash-parts.sh <boot.img> <system.img>   (run with tablet in TWRP)
set -euo pipefail
adb push "$1" /tmp/new_boot.img
adb push "$2" /tmp/new_system.img
adb shell 'dd if=/tmp/new_boot.img of=/dev/block/mmcblk0p7 bs=4096 && \
           dd if=/tmp/new_system.img of=/dev/block/mmcblk0p18 bs=4096 && sync'
