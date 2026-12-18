#!/usr/bin/env bash
# system4.img = clean donor (out/system2.img) + full M-blob overlay from KT107 stock 6.0:
#   A) all files of AKB0N's x510 3.10.72 vendor tree (candidates/x510_vendor/vendor_tree.txt) that exist in stock
#   B) every stock file under lib* /vendor/lib that is missing from the donor tree
#   C) explicit MTK lib extras present in stock (ion, gralloc_extra, gui_ext, trace, m4u, bwc, pq_cust)
set -euo pipefail
cd /mnt/d/hermes/work/kt107-rom
BASE=out/system2.img
IMG=out/system4.img
cp -f "$BASE" "$IMG"

python3 - <<'PY' > out/mblob2.cmds
import os, sys
base="/mnt/d/hermes/work/kt107-rom"
stock=base+"/stock_system"; donor=base+"/donor/system_tree"
tree=[l.strip() for l in open(base+"/candidates/x510_vendor/vendor_tree.txt") if l.strip()]
A=[p[len("proprietary/"):] for p in tree if p.startswith("proprietary/") and not p.endswith("/") and os.path.isfile(os.path.join(stock, p[len("proprietary/"):]))]
B=[]
for sub in ("lib","vendor/lib"):
    for root,_,files in os.walk(os.path.join(stock,sub)):
        for fn in files:
            rel=os.path.relpath(os.path.join(root,fn), stock).replace("\\","/")
            if not os.path.exists(os.path.join(donor, rel)):
                B.append(rel)
C=[x for x in ("lib/libion.so","lib/libion_mtk.so","lib/libgralloc_extra.so","lib/libgui_ext.so","lib/libGLES_trace.so","lib/libm4u.so","lib/libbwc.so","lib/libpq_cust.so","lib/libpq_prot.so") if os.path.isfile(os.path.join(stock,x))]
seen=set(); files=[]
for x in A+B+C:
    if x in seen: continue
    seen.add(x)
    if os.path.isfile(os.path.join(stock,x)): files.append(x)
print("# A=%d B=%d C=%d total=%d" % (len(A),len(B),len(C),len(files)), file=sys.stderr)
for d in files:
    src=os.path.join(stock,d)
    mode="0100755" if (d.startswith("bin/") or d.startswith("xbin/")) else "0100644"
    dst="/"+d
    print("rm "+dst)
    print("write "+src+" "+dst)
    print("sif %s mode %s" % (dst, mode))
    print("sif %s uid 0" % dst)
    print("sif %s gid 0" % dst)
print("rm /lib/egl/libGLES_mali.so")
PY

sudo debugfs -w -f out/mblob2.cmds "$IMG" >/tmp/mblob2.log 2>&1 || { tail -5 /tmp/mblob2.log; exit 1; }
sudo e2fsck -fn "$IMG" >/tmp/fsck4.log 2>&1 && echo "fsck clean" || tail -3 /tmp/fsck4.log
grep -c 'does not exist' /tmp/mblob2.log | sed 's/^/rm-misses: /' || true
stat -c "%s" "$IMG"
