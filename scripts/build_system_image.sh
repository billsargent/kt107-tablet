#!/usr/bin/env bash
# Rebuild out/system.img from the donor image with file modes preserved (debugfs surgery).
set -euo pipefail
cd /mnt/d/hermes/work/kt107-rom
IMG=out/system2.img
SRC=donor/rom/system.img
cp -f "$SRC" "$IMG"
truncate -s 1610612736 "$IMG"
sudo e2fsck -fy "$IMG" >/tmp/fsck_sys2.log 2>&1 || true

# patched build.prop from the image's own original
sudo debugfs -R "cat /build.prop" "$IMG" > out/bp.orig 2>/dev/null
python3 - <<'PY'
lines=open("out/bp.orig",encoding="utf-8",errors="replace").read().splitlines()
ov={
 "ro.product.model":"KT107","ro.product.brand":"JTY","ro.product.name":"KT107",
 "ro.product.device":"KT107","ro.product.manufacturer":"JTY","ro.build.product":"KT107",
 "ro.sf.lcd_density":"210","ro.sf.hwrotation":"180",
 "ro.config.low_ram":"true",
}
out=[l for l in lines if ("=" not in l) or (l.split("=",1)[0] not in ov)]
out+=["%s=%s"%kv for kv in ov.items()]
open("out/bp.new","w").write("\n".join(out)+"\n")
print("bp.new lines:", len(out))
PY

CMDS=out/debugfs.cmds
: > "$CMDS"
add_file() { # local_path dest_path mode
  local lp="$1" dp="$2" mode="$3"
  echo "rm $dp" >> "$CMDS"
  echo "write $lp $dp" >> "$CMDS"
  echo "sif $dp mode $mode" >> "$CMDS"
  echo "sif $dp uid 0" >> "$CMDS"
  echo "sif $dp gid 0" >> "$CMDS"
}
add_file out/bp.new /build.prop 0100644
for f in modem_1_wg_n.img ROMv2_lm_patch_1_0_hdr.bin ROMv2_lm_patch_1_1_hdr.bin S_ANDRO_SFL.ini WIFI_RAM_CODE_6580 WMT_SOC.cfg; do
  add_file "stock_system/etc/firmware/$f" "/etc/firmware/$f" 0100644
done
add_file stock_system/bin/cpuinfo /bin/cpuinfo 0100755

sudo debugfs -w -f "$CMDS" "$IMG" >/tmp/debugfs_w.log 2>&1 || { tail -5 /tmp/debugfs_w.log; exit 1; }
echo "== verify"
sudo debugfs -R "stat /build.prop" "$IMG" 2>/dev/null | sed -n '1,3p'
sudo debugfs -R "stat /etc/init/logd.rc" "$IMG" 2>/dev/null | sed -n '1,3p'
sudo debugfs -R "stat /bin/cpuinfo" "$IMG" 2>/dev/null | sed -n '1,3p'
sudo debugfs -R "cat /build.prop" "$IMG" 2>/dev/null | grep -E "^ro\.(sf\.lcd_density|sf\.hwrotation|product\.device|config\.low_ram)" 
sudo e2fsck -fn "$IMG" >/tmp/fsck_sys2b.log 2>&1 && echo "fsck clean" || tail -3 /tmp/fsck_sys2b.log
stat -c "%s" "$IMG"
