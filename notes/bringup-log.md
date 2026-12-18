# KT107 LOS 14.1 port — bring-up log (session 2026-12-18, 02:20–04:10)

## Current device state (as of end of session)
- p7 = `out/boot-port.img` (LOS14.1 donor ramdisk + KT107 stock kernel 3.10.72, with
  debug additions: `system/bin/cpuinfo` in ramdisk, `kdump` service, patched init.rc)
- p18 = `out/system.img` (= `out/system2.img`, built by `scripts/build_system_image.sh`)
  BUT the running system partition has live patches pushed via adb on top of it:
  - `/system/lib/hw/hwcomposer.mt6580.so` ← STOCK 6.0 version (donor's patched copy is in /data/hwcomposer.mt6580.so.kdumppatch)
  - `/system/lib/hw/gralloc.mt6580.so` ← STOCK 6.0 version (donor's in /data/gralloc.mt6580.so.donor)
  - `/system/lib/egl/` ← stock 6.0 files + stock libEGL_mali.so copied over libGLES_mali.so (hack)
  - `/system/lib/{libEGL,libGLESv1_CM,libGLESv2,libMali,libGLES_trace,libstlport}.so` ← stock 6.0
  → i.e. **/system is currently a franken-mix**; reflash `out/system.img` for a clean donor state.
- Device is stuck at the MediaTek logo (SurfaceFlinger crashing), adb root shell works.
- To go back to stock Android 6: boot TWRP (Vol-Up+Power → Recovery), run `scripts/restore-stock.sh`,
  then format data (`twrp wipe data`). Dump in `D:/hermes/backups/kt107/dump-20261218-013340`.

## Boot chain findings (in order)
1. Donor boot ramdisk + stock kernel → kernel panic/NULL-deref in
   `show_cpus_attr` (MTK's hacked `/sys/devices/system/cpu/present` attr) which does
   `filp_open("/system/bin/cpuinfo")` at init first stage (before /system exists) and
   derefs the error pointer if missing.
   **Fix:** add `system/bin/cpuinfo` (19-byte text `corenum=4\r\nmemory=1`) to the **boot ramdisk**
   (and to /system/bin for later readers). Done in `mkboot.py`.
2. Next: hang at logo. Diagnosed with kdump (see Debug toolkit): init second stage ran, mounted
   /system & /data fine, then services `logd`/`vold`/`debuggerd` "not found" → vold missing →
   `vdc --wait cryptfs` blocked init forever.
   **Cause:** rebuilt system.img from WSL `/mnt/d` tree → every file 0777 → init logged
   `skipping insecure file '/system/build.prop'` and skipped the world-writable `/system/etc/init/*.rc`.
   **Fix:** `scripts/build_system_image.sh` — start from donor raw ext4 (`donor/rom/system.img`),
   truncate to 1.5 GiB, e2fsck, then `debugfs -w` surgery (write files + `sif mode/uid/gid`).
3. Boot then proceeded: init → logd/vold/installd/netd/zygote/system_server running.
4. SurfaceFlinger cannot init graphics:
   - donor's hwcomposer.mt6580.so: deadlock in `DisplayManager::init → HWCDispatcher::onPlugIn →
     Singleton<DispDevice>::getInstance → DispDevice ctor → DbgLogger::~DbgLogger → flushOut →
     Singleton<Debugger>::getInstance → Debugger ctor → mutex` (self-deadlock).
     Patched `DbgLogger::flushOut` @ vaddr 0x23dcd (file off 0x22dcc) → `bx lr` (70 47). Got past deadlock.
     Then aborts in DispDevice ctor: `Abort message: 'Failed to get display device cap'` (display ioctl
     API mismatch: /dev/mtk_disp_mgr kernel 3.10 vs HAL built for 3.18).
   - stock 6.0 hwcomposer+gralloc in LOS: HWC 1.4 loads (`Using composer version 1.4`), but
     `[HWC] Failed to get display attributes (dpy=1 is not connected)`; also
     `DpDriver: exec CMDQ_IOCTL_QUERY_DTS failed(-1)` (stock libdpframework vs kernel).
   - stock 6.0 mali/EGL stack: `Mali device driver failed the API version check` with donor's
     libGLES_mali.so; after placing stock libEGL_mali.so over egl/libGLES_mali.so, eglInitialize OK
     (EGL 1.4 Android META-EGL) then crash in eglMakeCurrent: `called unimplemented OpenGL ES API`.

## Debug toolkit built this session
- `kdump.c` → static ARM binary (arm-linux-gnueabi-gcc -static) added to boot ramdisk as `/kdump`,
  started by an appended `on early-init: start kdump` service; copies /proc/kmsg to
  `/dev/block/mmcblk0p11` (expdb, 10 MB, not mounted by init). Read back in TWRP with dd.
  NOTE: kdump consumes /proc/kmsg, kernel log ring is still drained for others.
- `debuggerd -b <pid>` (as root) gives full native backtraces of hung processes.
- `kill -3 <pid>` triggers a crash dump (kills the process; init restarts it).
- pstore console-ramoops gets overwritten by TWRP boot; don't rely on it after recovery.
- Disassembling MTK .so with capstone: check ELF PT_LOAD: this hwcomposer has p_vaddr = p_offset + 0x1000,
  so file offset = vaddr - 0x1000; Thumb (symbols odd, code at st_value & ~1).
- `sdat2img.py` handles LOS block OTAs (transfer list v4: `new <2*n>,s,e,...` ranges; out size = max end).

## Files
- `scripts/mkboot.py` — builds `out/boot-port.img` (donor ramdisk + KT107 kernel; patches default.prop,
  fstab.mt6580 (BY path `…/11120000.MSDC0/by-name`), adds ramdisk cpuinfo + kdump + init.rc hook).
- `scripts/build_system_image.sh` — donor image → out/system.img (debugfs surgery, keeps modes).
- `scripts/kdump.c`, `scripts/kdump` — static ARM logger.
- `out/hwcomposer.mt6580.so` — donor hwc with flushOut → bx lr patch.
- `out/boot-port-kdump.img` — copy of boot-port.img with kdump (same as current).
- `notes/` — logs/evidence: kdump-1.bin (hung boot log), kdump-2.bin (LOS kernel log),
  pstore-console*.txt, candidates.md, selected-kernel.md, rot0.png, los14-1.png(0 bytes).

## What works on LOS 14.1 right now
- kernel 3.10.72 boots donor ramdisk; init mounts /system,/data,/cache(failed once when kdump wrote it),
  /protect_f,/protect_s,/nvdata; property loading ok (build.prop loaded after perms fix);
  zygote32 + system_server start; adb root shell (su context, permissive).
- audio/audioflinger, cameraserver, netd, installd services start.
- SELinux permissive (ro.boot.selinux=permissive); many avc denials logged but allowed.
- file labels: use `restorecon` for any file written via debugfs (they end up unlabeled otherwise).

## LOS 14.1 working state (2026-12-18, later)
Images:
- boot: `out/boot-port-v7.img` (sha256 8a0ed334…) — donor ramdisk + stock 3.10.72 kernel; default.prop overrides
  `ro.sf.hwrotation=0 ro.sf.lcd_density=210 ro.debuggable=1 ro.secure=0` + KT107 branding; adds
  `/system/bin/cpuinfo`, `/kdump` (early-init dump to expdb, debug), `/touchflip` (init service, class main),
  strips `service thermald` (stock 6.0 thermald cannot link against 7.1 libbinder → crash loop),
  `on boot: write /sys/bus/platform/drivers/gsensor/orientation 6`.
- system: `out/system5.img` = system4.img + `framework/services.jar` (ColorFade.prepare() DEX-patched → return false)
  + `usr/keylayout/mtk-kpd.kl` (key 57 SPACE→HOME) + `usr/keylayout/kt107-touch.kl` (key 102 HOME).
- recovery: TWRP 3.6.1 final on p8; para stock; backup dump in D:\hermes\backups\kt107\dump-20261218-013340.

Software fixes that made it usable:
1. **Screen-off "reboot"** = system_server SIGSEGV in PowerManagerService thread at `eglMakeCurrent` →
   `shim_eglMakeCurrent` in stock `libMali.so` (7.1 libEGL wrapper + 6.0 Mali blob). Trigger: ColorFade
   prepare on display sleep. Fix: `scripts/patch_colorfade.py` DEX-patches `ColorFade.prepare(Context,int)Z`
   to `const/4 v0,0; return v0` (checksum+sha1 fixed up) → falls back to "skip screen-off animation".
   (wiped /data/dalvik-cache to rebuild boot.oat). Stock libEGL/libGLESv2/libGLESv1_CM do NOT work with N
   framework (libandroid_runtime needs glTexStorage3DMultisample) — keep donor wrapper libs + stock libMali/egl stubs.
2. **Touch** (digitizer gslX680/"mtk-tpd" is 180° rotated vs panel, speaks type-A MT):
   `scripts/touchflip.c` static ARM daemon grabs `mtk-tpd` (EVIOCGRAB) and re-emits clean slot-0 MT protocol-B
   via /dev/uinput device "kt107-touch" (INPUT_PROP_DIRECT): flip x=800-raw_x, calibrated y
   `screen_y=(1263.2-raw_y)*1280/1216.5` (fit from 7-row calibration taps: raw 1263=top screen 0, raw 46.5=bottom 1280).
   Digitizer Y extends past the LCD: raw_y<46 is the bezel strip, raw_x 250..520 there = capacitive HOME pad →
   daemon emits KEY_HOME (down+up) instead of a touch. Needs `/system/usr/keylayout/kt107-touch.kl`
   (`key 102 HOME`) because Generic.kl maps 102 to MOVE_HOME. Bezel has ONLY the home pad (swipes/taps elsewhere
   on bezel produce no events).
3. **Physical home key on mtk-kpd** sends evdev 57; donor kl mapped it to SPACE → remapped 57→HOME in mtk-kpd.kl.
4. **Rotation**: mc3xxx accelerometer mounted 90° off; gsensor driver exposes
   `/sys/bus/platform/drivers/gsensor/orientation` (index into hwmsen map[]); write `6` = (rawX,-rawY,-rawZ) →
   upright=0, rotate left=1, right=3, inverted=2. dir 2 is a mirror (right-rotate ends upside down) — don't use 2.
5. **Navigation (no back button on device)**: enable on-screen navbar via CMSettings provider:
   `content update --uri content://cmsettings/global --bind value:i:1 --where "name='dev_force_show_navbar'"`
   (NOT settings global/secure — PhoneWindowManager reads CMSettings.Global.DEV_FORCE_SHOW_NAVBAR;
   setting it live flips `hasNavigationBar()` without reboot).
6. Root adb: ro.debuggable=1 + ro.secure=0 in default.prop → adbd runs as root (no su needed). /system remount rw:
   `mount -o rw,remount /system`; rootfs (ramdisk) remount rw: `mount -o rw,remount /`; init service control:
   `stop touchflip; start touchflip`.
7. Debug hooks: create `/data/local/tmp/touchflip.raw` to make the daemon append `DOWN/MOVE raw=x,y -> x,y` lines
   (also `HOME`/`BEZEL` tags); touchflip daemon only logs if the file already exists.

## Still open / next
- Camera: media.camera enumerates 0 cameras on LOS; stock kernel camera (`gc030Anlmipiraw`) exposes 1 back camera;
  front-slot probe found nothing on stock. Needs camera HAL/blob matching (stock camera.default/libcamdrv etc).
- GApps (user wants basic/pico), strip bloat, finish setup wizard.
- Flash boot-port-v7 + system5 to make device state match images (device currently runs same content live:
  live /touchflip == new build, /system edits were applied via remount; /data holds navbar + rotation settings).
- Consider re-flashing clean images to /system ro after all edits; verify TWRP restore path still works.
- Optional: extra virtual keys — e.g. long-press of bezel home = back/recents via touchflip; navbar covers it for now.
- Clean kdump from ramdisk + expdb when done debugging.
