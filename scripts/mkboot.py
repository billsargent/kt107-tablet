#!/usr/bin/env python3
"""mkboot.py <donor_boot.img> <kt107_kernel_boot.img> <out_boot.img> [key=value ...]
Build a KT107 boot.img: donor (LOS 14.1) ramdisk patched for KT107 + KT107 stock kernel.
Writes out_boot.img padded to 16 MiB (boot partition size).
"""
import struct, gzip, os, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inspect_boot as ib

BY = "/dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name"
FSTAB = f"""\
{BY}/system     /system      ext4   ro                                                         wait
{BY}/userdata   /data        ext4   noatime,nosuid,nodev,noauto_da_alloc,discard               wait,check,resize,encryptable={BY}/metadata
{BY}/cache      /cache       ext4   noatime,nosuid,nodev,noauto_da_alloc,discard               wait,check
{BY}/protect1   /protect_f   ext4   noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc  wait,check,formattable
{BY}/protect2   /protect_s   ext4   noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc  wait,check,formattable
{BY}/nvdata     /nvdata      ext4   noatime,nosuid,nodev,noauto_da_alloc,discard               wait,check,formattable
{BY}/frp        /persistent  emmc   defaults                                                  defaults

/devices/mtk-msdc.0/11120000.MSDC0     auto      auto      defaults        voldmanaged=sdcard0:emmc@intsd,noemulatedsd
/devices/mtk-msdc.0/11130000.MSDC1     auto      auto      defaults        voldmanaged=sdcard1:auto
/devices/platform/mt_usb*               auto      vfat      defaults        voldmanaged=usbotg:auto

{BY}/nvram      /nvram       emmc   defaults                                                  defaults
{BY}/proinfo    /proinfo     emmc   defaults                                                  defaults
{BY}/lk         /bootloader  emmc   defaults                                                  defaults
{BY}/para       /misc        emmc   defaults                                                  defaults
{BY}/logo       /logo        emmc   defaults                                                  defaults
{BY}/expdb      /expdb       emmc   defaults                                                  defaults
{BY}/secro      /secro       emmc   defaults                                                  defaults
{BY}/seccfg     /seccfg      emmc   defaults                                                  defaults
"""

BASE_OVERRIDE = {
    "ro.sf.lcd_density": "210",
    "ro.sf.hwrotation": "0",         # panel is upright at 0; touch flip is done by touchflip daemon
    "ro.product.device": "KT107", "ro.product.model": "KT107", "ro.product.name": "KT107",
    "ro.product.brand": "JTY", "ro.product.manufacturer": "JTY", "ro.build.product": "KT107",
    "ro.hardware": "mt6580",
    "ro.debuggable": "1", "ro.secure": "0",   # root adb shell (adbd runs as root)
}


def read_header(path):
    d = open(path, "rb").read()
    assert d[:8] == b"ANDROID!", path
    ks, ka, rs, ra, ss, sa, tags, ps, hv = struct.unpack_from("<9I", d, 8)
    osver, = struct.unpack_from("<I", d, 44)
    return dict(ka=ka, ra=ra, sa=sa, tags=tags, ps=ps, hv=hv, osver=osver,
                name=d[48:64], cmd=d[64:576].split(b"\0")[0], idb=d[576:608], extra=d[608:1632])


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
    out += b"070701" + b"0" * 104 + nm + b"\0"
    while len(out) % 4: out += b"\0"
    return bytes(out)


donor, kt107, out = sys.argv[1], sys.argv[2], sys.argv[3]
extra_props = dict(a.split("=", 1) for a in sys.argv[4:])

dinfo, _, dramdisk, _ = ib.parse(donor)
files = ib.cpio_list(ib.decompress(dramdisk))
print("donor ramdisk files:", len(files))

ov = dict(BASE_OVERRIDE); ov.update(extra_props)
dp = files["default.prop"][3].decode("utf-8", "replace")
lines = [l for l in dp.splitlines() if "=" not in l or l.split("=", 1)[0] not in ov]
lines += ["%s=%s" % kv for kv in ov.items()]
newdp = ("\n".join(lines) + "\n").encode()
files["default.prop"] = (files["default.prop"][0], len(newdp), files["default.prop"][2], newdp)

for fn in ("fstab.mt6580", "etc/fstab.mt6580", "fstab.mtk6580"):
    if fn in files:
        files[fn] = (files[fn][0], len(FSTAB), files[fn][2], FSTAB.encode())
        print("fstab replaced:", fn)

# MTK kernel hack: /sys/devices/system/cpu/present (show_cpus_attr) opens /system/bin/cpuinfo at
# init first stage (before /system is mounted) and oopses (NULL deref) if missing -> provide it in rootfs.
CPUINFO = b"corenum=4\r\nmemory=1"
dmode = files["system"][0] if "system" in files else 0o40755
files.setdefault("system/bin", (dmode, 0, 0, b""))
files["system/bin/cpuinfo"] = (0o100755, len(CPUINFO), 0, CPUINFO)

# debug: early kdump service -> dumps /proc/kmsg to cache block device (mmcblk0p19)
_here = os.path.dirname(os.path.abspath(__file__))
KD = open(os.path.join(_here, "kdump"), "rb").read()
files["kdump"] = (0o100755, len(KD), 0, KD)
_irc = files["init.rc"][3] + (b"\n# kt107 debug\n"
                              b"service kdump /kdump\n    class core\n    user root\n    oneshot\n\n"
                              b"service touchflip /touchflip\n    class main\n    user root\n"
                              b"    group root input\n\n"
                              b"on early-init\n    start kdump\n\n"
                              b"on boot\n"
                              b"    # mc3xxx accel is mounted 90 deg vs panel: direction 6 (proper 180 rotation about X)\n"
                              b"    # -> upright=0, rotate-left=1, rotate-right=3, inverted=2. (dir 2 is a mirror; wrong.)\n"
                              b"    write /sys/bus/platform/drivers/gsensor/orientation 6\n")
files["init.rc"] = (files["init.rc"][0], len(_irc), files["init.rc"][2], _irc)

# touchflip daemon: flips the upside-down digitizer (mtk-tpd) via /dev/uinput
TF = open(os.path.join(_here, "touchflip"), "rb").read()
files["touchflip"] = (0o100755, len(TF), 0, TF)

# stock thermald (Android 6) cannot link against the LineageOS 14.1 libbinder
# (Parcel::writeString16(const char16_t*, size_t) was removed) -> crash loop. Drop the service.
for _rcname in ("init.mt6580.rc", "init.project.rc", "init.cm.rc"):
    if _rcname in files:
        _lines = files[_rcname][3].decode("utf-8", "replace").splitlines()
        _out, _skip = [], False
        for _l in _lines:
            if _l.startswith("service thermald "):
                _skip = True
                continue
            if _skip and (_l.startswith(" ") or _l.strip() == ""):
                continue
            _skip = False
            _out.append(_l)
        _new = ("\n".join(_out) + "\n").encode()
        files[_rcname] = (files[_rcname][0], len(_new), files[_rcname][2], _new)
        print("thermald service stripped from", _rcname)

dinfo2, _, _, _ = ib.parse(kt107)
_, kernel, _, _ = ib.parse(kt107)
hdr = read_header(donor)
print("donor cmdline:", hdr["cmd"].decode())
print("kernel:", len(kernel), "sha", hashlib.sha256(kernel).hexdigest()[:16])

cpio = build_cpio(files)
ramdisk = gzip.compress(cpio, 9, mtime=0)
ps = hdr["ps"]
cmd = hdr["cmd"]
if b"androidboot.selinux" not in cmd:
    cmd += b" androidboot.selinux=permissive"
def pgoff(x): return (x + ps - 1) // ps * ps
h = b"ANDROID!" + struct.pack("<9I", len(kernel), hdr["ka"], len(ramdisk), hdr["ra"], 0, hdr["sa"], hdr["tags"], ps, hdr["hv"])
h += struct.pack("<I", hdr["osver"]) + hdr["name"] + cmd.ljust(512, b"\0")[:512] + hdr["idb"] + hdr["extra"]
h = h.ljust(pgoff(len(h)), b"\0")
img = h + kernel.ljust(pgoff(len(kernel)), b"\0") + ramdisk.ljust(pgoff(len(ramdisk)), b"\0")
img = img.ljust(16 * 1024 * 1024, b"\0")
open(out, "wb").write(img)
print("wrote", out, len(img), "sha256", hashlib.sha256(img).hexdigest())
