# Rebuilding the images

The scripts in `scripts/` are the exact ones used to build everything on the device. They are written
against a working tree at `/mnt/d/hermes/work/kt107-rom` (WSL path; `D:\hermes\work\kt107-rom` on Windows)
and assume the following inputs exist there (adjust paths at the top of each script if you rebuild
elsewhere):

```
donor/rom/boot.img                  Cubot Rainbow LOS 14.1 boot.img (from donor zip)
donor/rom/system.img                donor system.img (from system.new.dat via sdat2img.py)
donor/system_tree/                  donor system extracted tree (for blob diffing)
donor/cubot_rainbow_lineage-14.1-20210729.zip
stock_system/                       the tablet's stock Android 6 /system extracted (from the backup dump)
candidates/x510_vendor/vendor_tree.txt   list from AKB0N/android_vendor_infinix_x510_3.10.72 vendor tree
dump-20261218-013340/boot.img       stock boot.img (our 21-partition dump)
dump-20261218-013340/recovery.img   stock recovery.img
out/                                build output directory
```

Tools: WSL Ubuntu with `debugfs`, `e2fsck` (e2fsprogs, run with `sudo` in the scripts),
`arm-linux-gnueabi-gcc` (gcc-arm-linux-gnueabi) for the static ARM helpers, Python 3.
`mkboot.py` / `inspect_boot.py` / `patch_colorfade.py` run on the host Python.

## 0. Take a full backup first

Without a backup there is no restore path: no public stock image for this tablet exists. Dump all raw
partitions over root adb (see `docs/recovery.md`).

## 1. LineageOS donor

```bash
# github.com/seluce/android_device_cubot_rainbow releases
curl -LO https://github.com/seluce/android_device_cubot_rainbow/releases/download/20210729/lineage-14.1-20210729-UNOFFICIAL-Rainbow.zip
sha256sum lineage-14.1-20210729-UNOFFICIAL-Rainbow.zip   # 2aae28f7…98c385d
```

Unpack; the ROM is a block OTA: convert `system.new.dat` + `system.transfer.list`:

```bash
python3 scripts/sdat2img.py system.transfer.list system.new.dat system.img
# -> donor/rom/system.img (mount or debugfs -R "rdump / <dir>" into donor/system_tree)
```

## 2. Boot image (`out/boot-port-v7.img`)

```bash
python3 scripts/mkboot.py donor/rom/boot.img dump-20261218-013340/boot.img out/boot-port-v7.img
```

What `mkboot.py` does (all details in the script):

- takes the donor boot ramdisk (LOS 14.1) and the **stock KT107 3.10.72 kernel** from the backup;
- default.prop overrides: `ro.sf.lcd_density=210 ro.sf.hwrotation=0 ro.debuggable=1 ro.secure=0`,
  `ro.product.*` KT107/JTY, `ro.hardware=mt6580`;
- fstab.mt6580 rewritten to `/dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/…`;
- adds `/system/bin/cpuinfo` (`corenum=4\r\nmemory=1`) to avoid the MTK kernel early NULL-deref;
- adds `/kdump` (debug kmsg dumper, oneshot at early-init; harmless) and `/touchflip` (the touch daemon)
  as init services; `/touchflip` is compiled from `scripts/touchflip.c` (static ARM):
  ```bash
  arm-linux-gnueabi-gcc -O2 -static -w -o touchflip touchflip.c
  ```
- strips `service thermald` from `init.mt6580.rc` (stock 6.0 thermald cannot link against 7.1 libbinder);
- appends to init.rc:
  ```
  service touchflip /touchflip
      class main
      user root
      group root input

  on boot
      write /sys/bus/platform/drivers/gsensor/orientation 6
  ```
- cmdline gets `androidboot.selinux=permissive`; padding to 16 MiB (boot partition size).

## 3. System image (`out/system5.img`) — chain of three steps

1. **`scripts/build_system_image.sh`** → `out/system2.img`
   Starts from donor `system.img`, grows to 1 610 612 736 bytes (the KT107 system partition), edits
   `build.prop` (KT107/JTY, density 210), replaces `fstab.mt6580`, merges stock firmware bits, and fixes
   file modes/labels via `debugfs` (copying through Windows/WSL lost exec bits & SELinux labels — init
   refused files as "insecure").
2. **`scripts/build_system_mblobs2.sh`** → `out/system4.img`
   Overlays **299 files from the stock Android 6 system** onto the donor tree:
   - A: 240 files that exist in both the x510 3.10.72 vendor list and our stock system (libs the 3.10
     kernel-facing HALs need), B: 89 stock-only libs under `lib/`, `vendor/lib/`, C: 9 MTK extras
     (`libion*.so`, `libgralloc_extra.so`, `libgui_ext.so`, `libGLES_trace.so`, `libm4u.so`, `libbwc.so`,
     `libpq_cust/prot.so`); removes donor `/lib/egl/libGLES_mali.so`.
   This is what makes SurfaceFlinger/HWC/GPU work (mixing 7.1 framework with 6.0 vendor blobs matching
   the 3.10 kernel).
3. **`scripts/patch_colorfade.py`** → `out/services_patched.jar`, then **`scripts/build_system5.sh`**
   → `out/system5.img`
   DEX-patches `com.android.server.display.ColorFade.prepare(Context,int)Z` to `return false`
   (recomputes DEX checksum/SHA-1), writes it as `/framework/services.jar`, and installs the two
   keylayouts: `/usr/keylayout/mtk-kpd.kl` (57→HOME) and `/usr/keylayout/kt107-touch.kl` (`key 102 HOME`).

```bash
python3 scripts/patch_colorfade.py donor/system_tree/framework/services.jar out/services_patched.jar
#   (or pull /system/framework/services.jar from the device)
bash scripts/build_system5.sh          # in WSL, uses sudo debugfs/e2fsck
```

Expected: `fsck clean`, `rm-misses: 0`, size `1610612736`.

## 4. Flash

From Android with root adb (or from TWRP):

```bash
adb push out/boot-port-v7.img /data/local/tmp/boot.img
adb push out/system5.img     /data/local/tmp/system.img
adb shell 'dd if=/data/local/tmp/boot.img   of=/dev/block/mmcblk0p7 bs=4096; sync'
adb shell 'dd if=/data/local/tmp/system.img of=/dev/block/mmcblk0p18 bs=1048576; sync'
adb shell 'rm -rf /data/dalvik-cache/*; sync; reboot'    # important: rebuild boot.oat with patched services.jar
```

From TWRP you can also flash the images to Boot / System via the Install menu (or `adb push` + dd).
`para`/BCB must be clear (stock `para.img`); if the tablet boots to recovery repeatedly, flash stock
`para.img` back to `mmcblk0p9`.

## 5. Post-flash (stored in userdata, not in the images)

- First boot takes ~30–60 s (dalvik-cache rebuild). Then enable the navigation bar:
  ```bash
  adb shell "content update --uri content://cmsettings/global --bind value:i:1 --where \"name='dev_force_show_navbar'\""
  ```
- Auto-rotate: nothing to do (init wrote gsensor direction 6). `settings put system accelerometer_rotation 1`
  if you want rotation enabled by default.
- Verify:
  ```bash
  adb shell 'pidof touchflip; getprop sys.boot_completed; dumpsys input | grep -m1 SurfaceOrientation'
  adb shell 'dumpsys window | grep -ciE NavigationBar'     # >= 1
  adb shell 'cat /sys/bus/platform/drivers/gsensor/orientation'   # prints default direction 7; the live cvt is set
  adb shell 'input keyevent 3'                               # home
  ```
- Debug: `touch /data/local/tmp/touchflip.raw` makes the touch daemon log every touch (`DOWN/MOVE/HOME/BEZEL`
  with raw and mapped coordinates). `scripts/calibrate.py` was used to collect the tap/row mapping.

## 6. Rebuild the TWRP recovery image (optional)

`scripts/port_twrp.py <out.img> [rotation] [selperms] [donor_recovery.img] [policy_donor]`
combines the Cubot Rainbow TWRP 3.6.1 ramdisk with the stock KT107 kernel, v26 SELinux policy from the
z6u030 TWRP 3.3.1, fixed fstab, rotation 0, and the 2-byte Thumb patch in `libminuitwrp.so`
(`vk_tp_to_screen`: `subs r0,r0,r1` → `subs r0,r2,r0` at vaddrs 0x13972 / 0x13988). Full notes in
`docs/recovery.md`.
