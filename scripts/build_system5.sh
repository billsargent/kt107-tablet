#!/usr/bin/env bash
# system5.img = system4.img + runtime fixes validated on the device:
#   - framework/services.jar  : ColorFade.prepare() DEX-patched to return false (avoids Mali EGL crash on screen off)
#   - usr/keylayout/mtk-kpd.kl: home key (evdev 57) remapped SPACE -> HOME
#   - usr/keylayout/kt107-touch.kl: new keylayout for the uinput touch daemon (key 102 -> HOME for the bezel pad)
set -euo pipefail
cd /mnt/d/hermes/work/kt107-rom
BASE=out/system4.img
IMG=out/system5.img
cp -f "$BASE" "$IMG"

cat > out/system5.cmds <<'EOF'
rm /framework/services.jar
write /mnt/d/hermes/work/kt107-rom/out/services_patched.jar /framework/services.jar
sif /framework/services.jar mode 0100644
sif /framework/services.jar uid 0
sif /framework/services.jar gid 0
rm /usr/keylayout/mtk-kpd.kl
write /mnt/d/hermes/work/kt107-rom/notes/mtk-kpd-home.kl /usr/keylayout/mtk-kpd.kl
sif /usr/keylayout/mtk-kpd.kl mode 0100644
sif /usr/keylayout/mtk-kpd.kl uid 0
sif /usr/keylayout/mtk-kpd.kl gid 0
rm /usr/keylayout/kt107-touch.kl
write /mnt/d/hermes/work/kt107-rom/notes/kt107-touch.kl /usr/keylayout/kt107-touch.kl
sif /usr/keylayout/kt107-touch.kl mode 0100644
sif /usr/keylayout/kt107-touch.kl uid 0
sif /usr/keylayout/kt107-touch.kl gid 0
EOF

sudo debugfs -w -f out/system5.cmds "$IMG" >/tmp/system5.log 2>&1 || { tail -5 /tmp/system5.log; exit 1; }
sudo e2fsck -fn "$IMG" >/tmp/fsck5.log 2>&1 && echo "fsck clean" || tail -3 /tmp/fsck5.log
grep -c 'does not exist' /tmp/system5.log | sed 's/^/rm-misses: /' || true
stat -c "%s" "$IMG"
