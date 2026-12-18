#!/usr/bin/env bash
# Build out/system3.img = clean donor system (out/system2.img) + M-era blob overlay from
# KT107 stock 6.0, using the blob list of AKB0N's Infinix x510 3.10.72 LOS14.1 vendor tree
# (candidates/x510_vendor/x510-vendor.mk) as the whitelist of "kernel-facing" MTK blobs.
set -euo pipefail
cd /mnt/d/hermes/work/kt107-rom
BASE=out/system2.img
IMG=out/system3.img
cp -f "$BASE" "$IMG"

python3 - <<'PY' > out/mblob.cmds
import re, os
base="/mnt/d/hermes/work/kt107-rom"
t=open(base+"/candidates/x510_vendor/x510-vendor.mk").read().replace("\\\n"," ")
dests=[d for s,d in re.findall(r'vendor/Infinix/x510/proprietary/(\S+):system/(\S+)', t)]
stock=base+"/stock_system"
n=0
for d in dests:
    src=os.path.join(stock, d)
    if not os.path.isfile(src):
        continue
    mode="0100755" if (d.startswith("bin/") or d.startswith("xbin/")) else "0100644"
    dst="/"+d
    print("rm "+dst)
    print("write "+src+" "+dst)
    print("sif %s mode %s" % (dst, mode))
    print("sif %s uid 0" % dst)
    print("sif %s gid 0" % dst)
    n+=1
# drop donor's N-only merged mali lib so the M-named egl libs are used
print("rm /lib/egl/libGLES_mali.so")
import sys
print("# files overlaid:", n, file=sys.stderr)
PY

sudo debugfs -w -f out/mblob.cmds "$IMG" >/tmp/mblob.log 2>&1 || { tail -5 /tmp/mblob.log; exit 1; }
grep -c "does not exist" /tmp/mblob.log | sed 's/^/rm-misses: /' || true
sudo e2fsck -fn "$IMG" >/tmp/fsck3.log 2>&1 && echo "fsck clean" || tail -3 /tmp/fsck3.log
sudo debugfs -R "ls -l /lib/egl" "$IMG" 2>/dev/null
sudo debugfs -R "ls -l /lib/hw" "$IMG" 2>/dev/null | head -8
stat -c "%s" "$IMG"
