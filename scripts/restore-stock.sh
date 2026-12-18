#!/usr/bin/env bash
# Run from TWRP (adb is root there). Restores boot, system, recovery, para from the verified dump.
set -euo pipefail
D=/d/hermes/backups/kt107/dump-20261218-013340
adb push "$D/boot.img"     /tmp/boot.img
adb push "$D/system.img"   /tmp/system.img
adb push "$D/recovery.img" /tmp/recovery.img
adb push "$D/para.img"     /tmp/para.img
adb shell 'dd if=/tmp/boot.img of=/dev/block/mmcblk0p7 bs=4096 && \
           dd if=/tmp/system.img of=/dev/block/mmcblk0p18 bs=4096 && \
           dd if=/tmp/recovery.img of=/dev/block/mmcblk0p8 bs=4096 && \
           dd if=/tmp/para.img of=/dev/block/mmcblk0p9 bs=4096 && sync'
echo "stock restored; format data from TWRP (Wipe -> Format Data -> yes) before first boot"
