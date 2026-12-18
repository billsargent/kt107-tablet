# Quirks checklist — what the port must do and why

Use this as the acceptance checklist when rebuilding anything for this tablet.

| # | Quirk | Required fix | Where it lives |
|---|---|---|---|
| 1 | Touch digitizer 180° rotated vs panel | flip X/Y in userspace (`x=800−raw_x`, Y as #2) | `touchflip` daemon (`scripts/touchflip.c`, `/touchflip` in ramdisk) |
| 2 | Digitizer Y covers the bezel; LCD is raw 1263→0 top-to-bottom, LCD bottom = raw 46.5 | `y = clamp((1263.2−raw_y)·1280/1216.5, 0, 1280)` | `touchflip` |
| 3 | Only button = capacitive HOME pad in bezel strip (raw y<46, x 250..520) | emit `KEY_HOME` instead of touch; swallow rest of strip | `touchflip` + `keylayout/kt107-touch.kl` (`key 102 HOME`) |
| 4 | Raw digitizer speaks type-A MT (SYN_MT_REPORT); naive passthrough made InputReader see 6 stuck pointers at 0,0 | translate to slot-0 protocol-B (`ABS_MT_SLOT/TRACKING_ID=-1` release) on a fresh uinput device `kt107-touch` with `INPUT_PROP_DIRECT` | `touchflip` |
| 5 | uinput device has no `.kl` → falls back to `Generic.kl` where 102=`MOVE_HOME`; KEY_HOME silently dropped | ship `/system/usr/keylayout/kt107-touch.kl` | `system5.img`, `keylayout/kt107-touch.kl` |
| 6 | No back/menu/recents hardware; bezel has no other pads | enable on-screen navbar: `content update --uri content://cmsettings/global --bind value:i:1 --where "name='dev_force_show_navbar'"` | userdata (CMSettings provider); re-apply after data wipe |
| 7 | Accelerometer mounted 90° off; auto-rotate wrong/upside-down | sysfs direction per boot: `write /sys/bus/platform/drivers/gsensor/orientation 6` in `on boot` | boot ramdisk `init.rc` (direction 2 is a mirror — wrong; 6 is correct) |
| 8 | Panel upside-down relative to UI when `hwrotation=180` (stock value) | `ro.sf.hwrotation=0` in default.prop | boot ramdisk |
| 9 | `system_server` SIGSEGV in `eglMakeCurrent` (ColorFade) on screen off → looks like reboot | DEX-patch `ColorFade.prepare(Context,int)Z` → `return false` in `services.jar`; wipe `/data/dalvik-cache` | `scripts/patch_colorfade.py`, `system5.img` |
| 10 | Donor 7.1 framework needs GLES3 symbols; 6.0 EGL stack breaks zygote | keep donor `libEGL/libGLESv2/libGLESv1_CM` wrappers + stock `libMali.so`, stock `egl/*_mali.so` stubs, stock HWC + 299-file stock blob overlay | `scripts/build_system_mblobs2.sh`, `system4.img` |
| 11 | stock `thermald` cannot link against 7.1 `libbinder` → 5 s crash loop | strip `service thermald` from `init.mt6580.rc` | `scripts/mkboot.py` |
| 12 | MTK kernel `show_cpus_attr` NULL-deref at early init if `/system/bin/cpuinfo` missing | put `/system/bin/cpuinfo` (`corenum=4\r\nmemory=1`) in ramdisk | `scripts/mkboot.py` |
| 13 | TWRP 3.6 SELinux policy v30 rejected by 3.10 kernel → bootloop | use v26 policy from TWRP 3.3.1 z6u030, `ro.boot.selinux=disable` | `twrp-3.6.1-kt107-final.img` (`scripts/port_twrp.py`) |
| 14 | TWRP fstab path: `/dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/` | fstab with full path | TWRP image |
| 15 | TWRP touch upside-down | patch `vk_tp_to_screen` in `libminuitwrp.so`: `subs r0,r0,r1` → `subs r0,r2,r0` at vaddr 0x13972 & 0x13988 | TWRP image (`port_twrp.py`) |
| 16 | "KT107" 3.18.35 kernel online is a different panel (`jd9365`/`ili9881`) → bootloop | keep stock 3.10.72 kernel | `boot-port-*.img` |
| 17 | No root/su in LOS user build | `ro.debuggable=1 ro.secure=0` in default.prop → root adb; `mount -o rw,remount /system` works | boot ramdisk |
| 18 | Setup wizard shows while GApps absent | skip account; GApps pico not yet installed | — (open) |
| 19 | Camera enumerates 0 devices | camera HAL/blob not wired | — (open) |
