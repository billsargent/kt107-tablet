"""Build a KT107 TWRP recovery image: donor ramdisk + our stock kernel.

usage: python port_twrp.py <out.img> <rotation> <selperm 0|1> <donor recovery.img>
"""
import struct, gzip, os, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inspect_boot as ib

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.expandvars(r"%LOCALAPPDATA%\Temp\kt107-donors")
OUT = sys.argv[1]
ROT = sys.argv[2] if len(sys.argv) > 2 else "180"
SELPERM = (sys.argv[3] == "1") if len(sys.argv) > 3 else True
DONOR = sys.argv[4] if len(sys.argv) > 4 else os.path.join(TMP, "cubot-rainbow", "recovery.img")
POLICY_DONOR = sys.argv[5] if len(sys.argv) > 5 else None
STOCK = os.path.join(HERE, "dump-20261218-013340", "recovery.img")

FSTAB = """\
/boot              emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/boot flags=display="Boot";backup=1
/logo              emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/logo flags=display="Logo";backup=1;flashimg=1
/recovery          emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/recovery flags=display="Recovery";backup=1;flashimg=1
/lk                emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/lk flags=display="LK";backup=1;flashimg=1
/para              emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/para flags=backup=1;flashimg=1
/proinfo           emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/proinfo flags=backup=1;flashimg=1
/nvram             emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/nvram flags=display="IMEI/NVRAM";backup=1;flashimg=1
/nvdata            ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/nvdata flags=display="NVDATA";backup=1
/protect_f         ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/protect1 flags=backup=1
/protect_s         ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/protect2 flags=backup=1
/secro             emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/secro flags=backup=1
/frp               emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/frp flags=backup=1
/keystore          emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/keystore flags=backup=1
/metadata          emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/metadata flags=backup=1
/oemkeystore       emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/oemkeystore flags=backup=1
/system            ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/system flags=display="System";backup=1;wipeingui
/system_image      emmc        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/system
/cache             ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/cache flags=display="Cache"
/data              ext4        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/userdata flags=display="Data"
/intsd             vfat        /dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/intsd flags=display="Internal SD";storage;wipeingui;removable
/external_sd       auto        /dev/block/mmcblk1p1 /dev/block/mmcblk1 flags=display="Micro-SD";storage;wipeingui;removable;backup=0
/usbotg            auto        /dev/block/sda1 /dev/block/sda flags=display="USB-OTG";storage;removable;backup=0
"""

OVERRIDE = {
    "ro.sf.lcd_density": "210",
    "ro.sf.hwrotation": "180",
    "persist.twrp.rotation": ROT,
    "ro.hardware": "mt6580",
    "ro.product.device": "KT107",
    "ro.product.model": "KT107",
    "ro.product.brand": "JTY",
    "ro.product.name": "KT107",
    "ro.build.product": "KT107",
    "ro.omni.device": "KT107",
}

def read_stock_header(path):
    d = open(path, "rb").read()
    assert d[:8] == b"ANDROID!"
    ks, ka, rs, ra, ss, sa, tags, ps, hv = struct.unpack_from("<9I", d, 8)
    osver, = struct.unpack_from("<I", d, 44)
    return dict(ka=ka, ra=ra, sa=sa, tags=tags, ps=ps, hv=hv, osver=osver,
                name=d[48:64], cmd=d[64:576], idb=d[576:608], extra=d[608:1632])

def build_cpio(files):
    out = bytearray()
    ino = 1
    for nm in sorted(files.keys(), key=lambda s: (s.count("/"), s)):
        mode, fsz, mtime, data = files[nm]
        outp = nm.encode()
        out += b"070701" + b"%08x" % ino + b"%08x" % (mode & 0xFFFFFFFF) + b"%08x" % 0 + b"%08x" % 0
        out += b"%08x" % 1 + b"%08x" % 0 + b"%08x" % len(data) + b"%08x" % 0 + b"%08x" % 0
        out += b"%08x" % 0 + b"%08x" % 0 + b"%08x" % (len(outp) + 1) + b"%08x" % 0
        out += outp + b"\0"
        while len(out) % 4: out += b"\0"
        out += data
        while len(out) % 4: out += b"\0"
        ino += 1
    nm = b"TRAILER!!!"
    out += b"070701" + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 1 + b"%08x" % 0
    out += b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % 0 + b"%08x" % (len(nm) + 1) + b"%08x" % 0
    out += nm + b"\0"
    while len(out) % 4: out += b"\0"
    return bytes(out)

info, dk, dr, ddt = ib.parse(DONOR)
files = ib.cpio_list(ib.decompress(dr))
print("donor:", DONOR, "ramdisk files:", len(files), "kernel sha:", info["kernel_sha"][:12])

ov = dict(OVERRIDE)
if SELPERM:
    ov["ro.boot.selinux"] = "disable"
    ov["ro.secure"] = "0"
    ov["ro.debuggable"] = "1"

dp = files["default.prop"][3].decode("utf-8", "replace")
lines = []
for l in dp.splitlines():
    k = l.split("=", 1)[0] if "=" in l else None
    if k in ov:
        continue
    lines.append(l)
for k, v in ov.items():
    lines.append("%s=%s" % (k, v))
newdp = ("\n".join(lines) + "\n").encode()
files["default.prop"] = (files["default.prop"][0], len(newdp), files["default.prop"][2], newdp)

for fn in ("twrp.fstab", "etc/recovery.fstab"):
    if fn in files:
        mode, fsz, mtime, data = files[fn]
        files[fn] = (mode, len(FSTAB), mtime, FSTAB.encode())

if POLICY_DONOR:
    pinfo, pk, pr, pdt = ib.parse(POLICY_DONOR)
    pfiles = ib.cpio_list(ib.decompress(pr))
    for fn in ("sepolicy", "selinux_version", "file_contexts", "property_contexts",
               "service_contexts", "seapp_contexts", "sepolicy_version"):
        if fn in pfiles:
            mode, fsz, mtime, data = pfiles[fn]
            files[fn] = (mode, len(data), mtime, data)
            print("policy file replaced from %s: %s (%d bytes)" % (os.path.basename(POLICY_DONOR), fn, len(data)))

if "init.recovery.mt6580.rc" not in files:
    rc = b"on post-fs-data\n  mkdir /storage/sdcard0 0700 root root\n  mkdir /storage/sdcard1 0700 root root\n  start adbd\n"
    files["init.recovery.mt6580.rc"] = (0o100755, len(rc), 0, rc)


def patch_touch_flip(lib):
    """Flip touch axes in cubot TWRP libminuitwrp.so: vk_tp_to_screen computes
    (x - min)*(w-1)/(max-min); change numerator to (max - x) => 180-degree flip."""
    import io
    from elftools.elf.elffile import ELFFile
    e = ELFFile(io.BytesIO(lib))
    text = e.get_section_by_name(".text")
    off = text["sh_offset"]; addr = text["sh_addr"]
    out = bytearray(lib)
    for va in (0x13972, 0x13988):
        fo = off + (va - addr)
        orig = bytes(out[fo:fo+2])
        if orig != b"@":
            print("touch patch: unexpected bytes at", hex(va), orig.hex(), "- skipping patch")
            return lib
        out[fo:fo+2] = b""   # subs r0, r2, r0  (r2 = abs maximum)
    print("touch patch applied (x/y flipped in vk_tp_to_screen)")
    return bytes(out)

if os.environ.get("PATCH_TOUCH") == "1":
    files["sbin/libminuitwrp.so"] = (files["sbin/libminuitwrp.so"][0], len(files["sbin/libminuitwrp.so"][3]),
                                     files["sbin/libminuitwrp.so"][2],
                                     patch_touch_flip(files["sbin/libminuitwrp.so"][3]))

cpio = build_cpio(files)
ramdisk = gzip.compress(cpio, 9, mtime=0)
print("new ramdisk: cpio", len(cpio), "gz", len(ramdisk))

sh = read_stock_header(STOCK)
sinfo, sk, sr, sdt = ib.parse(STOCK)
kernel = sk
ps = sh["ps"]
cmd = sh["cmd"].split(b"\0")[0]
if SELPERM and b"selinux" not in cmd:
    cmd = cmd + b" androidboot.selinux=permissive"
def pgoff(x): return (x + ps - 1) // ps * ps
hdr = b"ANDROID!" + struct.pack("<9I", len(kernel), sh["ka"], len(ramdisk), sh["ra"], 0, sh["sa"], sh["tags"], ps, sh["hv"])
hdr += struct.pack("<I", sh["osver"]) + sh["name"] + cmd.ljust(512, b"\0")[:512] + sh["idb"] + sh["extra"]
hdr = hdr.ljust(pgoff(len(hdr)), b"\0")
img = hdr + kernel.ljust(pgoff(len(kernel)), b"\0") + ramdisk.ljust(pgoff(len(ramdisk)), b"\0")
img = img.ljust(16 * 1024 * 1024, b"\0")
open(OUT, "wb").write(img)
print("wrote", OUT, len(img), "sha256", hashlib.sha256(img).hexdigest())
print("cmdline:", cmd)
