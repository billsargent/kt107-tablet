#!/usr/bin/env python3
"""sdat2img.py <transfer.list> <new.dat> <out.img>
Convert an Android block-based OTA system.new.dat (+transfer.list v1-4) to a raw ext4 image.
"""
import sys

tl, dat, out = sys.argv[1:4]
lines = [l.strip() for l in open(tl) if l.strip()]
ver = int(lines[0])
idx = 4 if ver >= 2 else 2
BS = 4096
cmds = []
max_end = 0
for line in lines[idx:]:
    parts = line.split()
    cmd = parts[0]
    v = [int(x) for x in parts[1].split(",")]
    assert v[0] == len(v) - 1, line[:60]
    ranges = [(v[i], v[i + 1]) for i in range(1, len(v), 2)]
    if cmd == "new":
        cmds.append(("new", ranges))
        max_end = max([max_end] + [e for _, e in ranges])
    elif cmd == "move":
        cmds.append(("move", ranges))
        max_end = max(max_end, ranges[0][0] + 1)
    # zero / erase: leave as zeros

img = bytearray(max_end * BS)
src = open(dat, "rb")
for cmd, ranges in cmds:
    if cmd == "new":
        for s, e in ranges:
            for b in range(s, e):
                img[b * BS:(b + 1) * BS] = src.read(BS)
    elif cmd == "move":
        dst, srcb = ranges[0]
        img[dst * BS:(dst + 1) * BS] = img[srcb * BS:(srcb + 1) * BS]
open(out, "wb").write(img)
print("version", ver, "blocks", max_end, "wrote", len(img))
