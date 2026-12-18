import struct, sys, io, gzip, hashlib, os, lzma

def parse(path):
    d = open(path, "rb").read()
    if d[:8] != b"ANDROID!":
        return {"path": path, "error": f"not a boot image (magic {d[:8]!r})", "size": len(d)}
    off = 8
    ks, ka, rs, ra, ss, sa, tags, ps, dt_sz = struct.unpack_from("<9I", d, off); off += 36
    off += 4 + 4  # unused, os_version? v0: unused u32 then os_version u32
    hdr_end = off
    # v0 header: after 9 ints -> unused(4), os_version(4), name[16], cmdline[512], id[32], extra_cmdline[1024]
    unused, osver = struct.unpack_from("<II", d, off); off += 8
    name = d[off:off+16].split(b"\0")[0].decode("latin1"); off += 16
    cmd = d[off:off+512].split(b"\0")[0].decode("latin1"); off += 512
    idb = d[off:off+32]; off += 32
    extra = d[off:off+1024].split(b"\0")[0].decode("latin1"); off += 1024

    def pgoff(x): return (x + ps - 1) // ps * ps
    k_off = ps
    r_off = k_off + pgoff(ks)
    s_off = r_off + pgoff(rs)
    d_off = s_off + pgoff(ss)
    kernel = d[k_off:k_off+ks]
    ramdisk = d[r_off:r_off+rs]
    second = d[s_off:s_off+ss]
    dt = d[d_off:d_off+dt_sz]
    info = {
        "path": path, "size": len(d), "page_size": ps,
        "kernel_size": ks, "ramdisk_size": rs, "second_size": ss, "dt_size": dt_sz,
        "kernel_sha": hashlib.sha256(kernel).hexdigest(),
        "ramdisk_sha": hashlib.sha256(ramdisk).hexdigest(),
        "dt_sha": hashlib.sha256(dt).hexdigest() if dt else None,
        "name": name, "cmdline": (cmd + (" " + extra if extra else "")).strip(),
        "ramdisk_magic": ramdisk[:4].hex(),
    }
    return info, kernel, ramdisk, dt

def decompress(ramdisk):
    if ramdisk[:2] == b"\x1f\x8b":
        return gzip.decompress(ramdisk)
    if ramdisk[:4] == b"\x04\x22\x4d\x18":
        import lz4.frame
        return lz4.frame.decompress(ramdisk)
    if ramdisk[:5] == b"\xfd7zXZ":
        return lzma.decompress(ramdisk)
    if ramdisk[:6] == b"\x02\x21\x4c\x18" or ramdisk[:4] == b"\x04\x22\x4d\x18":
        return None
    return ramdisk  # maybe uncompressed cpio

def cpio_list(buf):
    out = {}
    i = 0
    data = buf
    while True:
        if data[i:i+6] not in (b"070701", b"070702"):
            break
        hdr = data[i:i+110].decode("latin1")
        ino, mode, uid, gid, nlink, mtime, fsz, dmaj, dmin, rmaj, rmin, namesz, chk = [int(hdr[6+j*8:14+j*8], 16) for j in range(13)]
        i += 110
        nm = data[i:i+namesz-1].decode("latin1", "replace")
        i += namesz
        i = (i + 3) & ~3
        f = data[i:i+fsz]
        i += fsz
        i = (i + 3) & ~3
        if nm == "TRAILER!!!":
            break
        out[nm] = (mode, fsz, mtime, f)
    return out

if __name__ == "__main__":
    for p in sys.argv[1:]:
        res = parse(p)
        if isinstance(res, dict):
            print(p, res); continue
        info, kernel, ramdisk, dt = res
        print("=" * 70)
        for k in ("path","size","page_size","kernel_size","ramdisk_size","second_size","dt_size","kernel_sha","ramdisk_sha","dt_sha","name","cmdline","ramdisk_magic"):
            print(f"{k:14s} {info[k]}")
        try:
            buf = decompress(ramdisk)
            files = cpio_list(buf)
            print(f"ramdisk files: {len(files)}")
            for nm in sorted(files):
                mode, fsz, mtime, f = files[nm]
                print(f"   {nm:45s} {fsz:>8d}")
            for want in ("default.prop", "prop.default", "init.rc", "init.mt6580.rc", "fstab.mt6580", "recovery.fstab", "etc/recovery.fstab", "system/bin/install-recovery.sh", "verity_key"):
                if want in files:
                    print(f"--- {want} ---")
                    print(files[want][3].decode("utf-8", "replace")[:3000])
        except Exception as e:
            print("ramdisk decode failed:", repr(e))
