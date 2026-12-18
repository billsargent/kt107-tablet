# Hardware & firmware findings

## Identity

| | |
|---|---|
| Model / brand | `KT107` / `JTY` |
| Build (stock) | `alps/full_KT107/KT107:6.0/LMY47I/1493027827:user/test-keys` |
| SoC | MediaTek **MT6580** (4× Cortex-A7, ARMv7, max 1 300 000 kHz), GPU Mali-400 MP |
| RAM | 982 904 kB (~1 GB) + zram |
| Storage | 16 GB eMMC, `/data` ≈ 4 GB, `/system` ≈ 1.5 GiB |
| Display | 800×1280 single panel, 210 dpi (7" class); native portrait |
| Stock OS | Android 6.0 (SDK 22), kernel **Linux 3.10.72+** built 2017-04-24 by `jty@jty-QTJ5` |
| Debug serial | placeholder `0123456789ABCDEF`; Wi-Fi MAC `00:08:22:2e:6a:fe`; Android ID `b2f54583d147d04f` |
| Stock root | Magisk 24.3 installed on a patched boot image (2022) |

`build.prop` contains a MediaTek vendor-fakery block (`ro.romtool.*`) with wrong claims: CPU/screen size
(10.1")/features don't match the hardware. Trust `/proc/cpuinfo`, `/sys/class/display`, the panel itself.

## Partitions (`/dev/block/mmcblk0`)

```
p1  proinfo      p2  nvram        p3  protect1     p4  protect2     p5  seccfg
p6  lk           p7  boot         p8  recovery     p9  para(misc)   p10 logo
p11 expdb        p12 frp          p13 nvdata       p14 metadata     p15 oemkeystore
p16 secro        p17 keystore     p18 system       p19 cache        p20 userdata
p21 intsd        p22 flashinfo    boot0 = preloader
```

By-name path: `/dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/`
(short `.../mtk-msdc.0/by-name` exists in stock but is not created by TWRP 3.6).

## Touch digitizer

- Kernel driver: **GSLX680** class controller, input device name `mtk-tpd`
  (no `idc` quirks file; ABS_X 0..800 / ABS_Y 0..1280 on the raw device in stock; the raw device
  actually only reports MT events).
- Event protocol (type-A multi-touch, no slots):
  down frame = `BTN_TOUCH DOWN`, `ABS_MT_TOUCH_MAJOR=1`, `ABS_MT_POSITION_X`, `ABS_MT_POSITION_Y`,
  `ABS_MT_TRACKING_ID=1`, `SYN_MT_REPORT`, `SYN_REPORT`; moves repeat the frame; release =
  `BTN_TOUCH UP`, `SYN_MT_REPORT`, `SYN_REPORT`; idle repeat `SYN_MT_REPORT`+`SYN_REPORT` every ~17 ms.
- **The digitizer is mounted 180° relative to the LCD** (X and Y both flipped).
- **Y extends beyond the LCD at the bottom**: raw Y = 1263 is the top of the screen, raw Y = 46.5 the
  bottom; raw Y < 46 is the plastic bezel below the LCD. Fit from a 7-row calibration:
  `screen_y = (1263.2 − raw_y) × 1280 / 1216.5`, `screen_x = 800 − raw_x`.
- **The only "button" is a capacitive HOME pad at the centre of that bezel strip** (raw ≈ (375, 6–15)).
  Sliding along the rest of the bezel or tapping its ends produces **no events** — there is no hidden
  back/menu/recents pad.
- No key events come from the digitizer. The physical home press arrives purely as a touch at that
  bezel coordinate, which is why before the port it typed a space bar (the on-screen keyboard's space
  bar sits at the bottom-centre of the display).

In LineageOS this is handled by `scripts/touchflip.c`: it `EVIOCGRAB`s `mtk-tpd` and re-emits a clean
MT protocol-B device (`kt107-touch`, `INPUT_PROP_DIRECT`, ABS_MT_SLOT/TRACKING_ID/POSITION_X/Y/TOUCH_MAJOR
plus `BTN_TOUCH` + `KEY_HOME`) on `/dev/uinput`:

- `x = 800 − raw_x`, `y = clamp((1263.2 − raw_y) × 1280 / 1216.5)` (clamped 0..1280)
- if `raw_y < 46`: `raw_x` in 250..520 → emit `KEY_HOME` (down+up) and swallow the touch;
  outside → swallow (dead bezel)
- the device needs `/system/usr/keylayout/kt107-touch.kl` containing `key 102 HOME`, otherwise it falls
  back to `Generic.kl` where **102 is `MOVE_HOME`** (a keyboard cursor key) and the key is silently
  discarded. This was the last gotcha before the home pad worked.

## Accelerometer

- Chip driver: **mc3xxx**, misc device `m_acc_misc` (+ HWM sensor node), also exposed as input device
  `m_acc_input` (ABS_X/Y/Z).
- **Mounted 90° off** relative to the panel: upright in portrait gives x-dominant gravity.
- The MTK `hwmsen` axis conversion table has 8 entries (index = "direction"); the driver exposes it as a
  sysfs driver attribute `/sys/bus/platform/drivers/gsensor/orientation` (writable!). It resets to the
  default (7) every boot, so init writes the corrected value:

  ```
  write /sys/bus/platform/drivers/gsensor/orientation 6
  ```

  | direction | transform (out from raw) | upright | rotate left (CCW 90°) | right (CW 90°) | inverted |
  |---|---|---|---|---|---|
  | 7 (stock default) | (−y, −x, −z) | rotation 1 | — | — | — |
  | 2 | (−x, −y, +z) | rotation 0 | 3 (wrong) | 1 (upside down) | — |
  | **6** | (+x, −y, −z) | **0** | **1** | **3** | **2** |

  Direction 2 fixes portrait but is a mirror in the XY plane, so rotating right lands upside-down.
  Direction 6 (a proper 180° rotation about X) is correct in all four postures.
- Framework math (`WindowOrientationListener.AccelSensorJudge`):
  `orientationAngle = −atan2(−x, y)`, `rotation = (orientationAngle + 45) / 90 mod 4`.

## Keys

- `mtk-kpd` (input `event1`) has only `KEY_VOLUMEDOWN`, `KEY_VOLUMEUP`, `KEY_POWER`.
- The physical "home" marking at the bottom is the digitizer's bezel pad (above), not a kpd key.
- `mtk-kpd.kl` in the port remaps evdev 57 `SPACE → HOME` (stock's keylayout mapped 57 to SPACE, and at
  one point pressing the bezel home pad produced a space bar; the remap is harmless and kept).

## Cameras

- Stock: `/proc/driver/camera_info` = `CAM[2]:gc030Anlmipiraw`; `camera_infos` 640×480; the stock camera HAL
  reports exactly **1 camera: Facing BACK**.
- Kernel log: the HAL's 22-entry sensor table is probed twice; main slot matches `gc030Anlmipiraw`
  (VGA GC030A), sub/front slot probes all candidates (gc2355subnl, ov9760subnl, gc2235sub, gc2365sub,
  gc0409nl, gc0339nl, gc0310nl, hm03d5nl, gc030Anl…) and matches nothing.
- So the tablet physically has a front camera module, but the stock firmware's board config never
  enumerated it (single-camera KT107 variant config — not the right firmware for this board).
- LineageOS 14.1 port: `media.camera` service runs but `dumpsys media.camera` shows **0 cameras**
  (`/proc/driver/camera_info` empty). Camera HAL for this kernel/6.0 blobs is still to be wired up.

## Graphics

- GPU: Mali-400, kernel r4p0-era driver (stock libMali.so says "Mali online shader compiler r4p0-00rel0").
- Working stack = **donor 7.1 `libEGL.so` / `libGLESv2.so` / `libGLESv1_CM.so` + stock `libMali.so` +
  stock `/system/lib/egl/*_mali.so` stubs + stock `hwcomposer.mt6580.so` + stock gralloc/gui_ext/m4u/etc**.
  Files overlaid from the stock 6.0 `system` in `build_system_mblobs2.sh` (299 files: 240 files from the
  x510 3.10.72 vendor tree → stock, 89 stock-only libs, 9 MTK extras), donor `egl/libGLES_mali.so` removed.
- Also overlaid stock: `libdpframework.so`, `libGLES_trace.so`, `libion*.so`, `libm4u.so`, `libstlport.so`,
  `libgui_ext.so`, `libgralloc_extra.so`, `libbwc.so`, `libpq_*.so`.
- An all-stock-6.0 EGL stack does **not** work: 7.1 `libandroid_runtime.so` needs GLES3 symbols
  (`glTexStorage3DMultisample`) that 6.0 `libGLESv2.so` lacks → zygote crash loop.
- Donor's newer Mali driver (`libGLES_mali.so` 1.1 MB) refuses the kernel: "Mali device driver failed the
  API version check".
- **ColorFade crash**: with the working mixed stack, `ColorFade` (the screen-off fade animation in
  `system_server`, `PowerManagerService` thread) calls `eglMakeCurrent` → `shim_eglMakeCurrent` in stock
  `libMali.so` → SIGSEGV (fault addr 0x14). That made every screen timeout look like a reboot (framework
  restart). Fixed by DEX-patching `ColorFade.prepare(Context,int)Z` to `const/4 v0,0; return v0`
  (`scripts/patch_colorfade.py`), which makes `DisplayPowerController` take its built-in
  "skip the screen-off animation" branch. `/data/dalvik-cache` must be wiped so the boot image is rebuilt.

## Physical buttons & navigation

- Only: power, volume up/down (mtk-kpd) + HOME capacitive pad (digitizer bezel). **No back/menu/recents.**
- On-screen navbar is enabled by setting `dev_force_show_navbar=1` in the **CMSettings provider**
  (`content://cmsettings/global`, package `org.cyanogenmod.cmsettings`):
  `PhoneWindowManager.hasNavigationBar() = mHasNavigationBar || (mDevForceNavbar == 1)`, and it observes
  that setting live (`CMSettings.Global.DEV_FORCE_SHOW_NAVBAR`). Setting `settings put global/secure
  dev_force_show_navbar 1` does nothing — wrong provider.

## Other notes

- SELinux: port runs permissive (`androidboot.selinux=permissive` on the kernel cmdline). TWRP build uses
  policy v26 from the z6u030 TWRP 3.3.1 because the 3.10 kernel rejects v30 ("Could not load policy").
- `thermald` (stock 6.0, MTK thermal daemon) can't link against 7.1 `libbinder`
  (`_ZN7android6Parcel13writeString16EPKtj` removed) → crash-loops every 5 s; its init service is stripped
  from the port's `init.mt6580.rc`.
- Kernel quirk: `/sys/devices/system/cpu/present` handler opens `/system/bin/cpuinfo` before `/system` is
  mounted and NULL-derefs if absent → the ramdisk ships `/system/bin/cpuinfo` (`corenum=4\r\nmemory=1`).
- `boot-port` default.prop: `ro.sf.lcd_density=210`, `ro.sf.hwrotation=0`, KT107 branding,
  `ro.debuggable=1`, `ro.secure=0` (adbd as root).
- Touch calibration data (raw_y → intended screen row y, from 7 tapped Settings rows):
  817→470, 727→578, 618→655, 537→776, 437→858, 304→1018, 111→1212.
  Regression: `screen_y = −1.0520·raw_y + 1328.97` (raw 1263.2 → 0, raw 46.5 → 1280; residuals ±24 px).
- Home pad raw readings: `(375, 10)`, `(374, 15)`, `(373, 6)` … → centre ≈ raw x 373.
