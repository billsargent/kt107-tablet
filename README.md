# KT107 (JTY) MT6580 tablet — what it is, how to run LineageOS 14.1 on it

Everything learned about an obscure Chinese 7" tablet sold as **KT107** (brand **JTY**) while turning it into
a usable, stripped-back Android 7.1.2 (LineageOS 14.1) device — plus the tools to rebuild and reflash it.

It is a MT6580 / 1 GB RAM / 16 GB eMMC / 800×1280 tablet that shipped with Android 6.0 and a kernel nobody
has source for. There is no public KT107 ROM, TWRP, or device tree. What works here is a **binary port**:
a cleaned-up LineageOS 14.1 userland (donor: Cubot Rainbow, same MT6580/Mali-400 3.10-era vendor blobs)
running on the tablet's **stock Linux 3.10.72 kernel**, with the quirks of this hardware worked around
in a small userspace daemon and a few deliberate binary edits.

## Results (verified on the device)

Working:
- Boots LineageOS 14.1 (Android 7.1.2, SDK 25) from a clean `/data` to the setup wizard/launcher, ~15 s
- Display upright at `ro.sf.hwrotation=0`, density 210, SurfaceFlinger/HWC/GPU rendering healthy
- Touch correct across the whole panel (see *touch* below), including multi-touch
- Auto-rotation correct in all four orientations (accelerometer axis fix)
- Physical HOME pad works; on-screen **navigation bar** (back / home / recents) enabled
- Wi-Fi (scans + associates), Bluetooth, audio, accelerometer, ADB (root shell), screenshots
- Screen off/on, sleep/wake, no crashes (the "random reboots" were a graphics bug, now fixed)
- Recovery: working TWRP 3.6.1 (port of Cubot Rainbow ramdisk + stock kernel + touch patch)
- Restore path: full 21-partition dump of the original Android 6 state (not in this repo, see below)

Not working / not done:
- **Cameras**: `media.camera` enumerates 0 cameras under this port. The stock ROM's kernel/HAL only ever
  exposed one VGA sensor `gc030Anlmipiraw` (back); the front-slot probe matched nothing in its 22-entry
  sensor table, even though a front camera exists physically. Needs a matching camera HAL.
- GApps, debloat, and finishing the setup wizard were next on the list (not included here).

## Repository layout

```
docs/hardware.md        what the tablet actually is: SoC, partitions, touch/accel/camera quirks, TWRP
docs/quirks.md          the short list of quirks & what must be patched for the port to work
docs/build-and-flash.md step-by-step recreation of the boot/system images and flashing
docs/recovery.md        TWRP, partition map, restore procedure
notes/bringup-log.md    chronological bring-up notes (incl. every failed attempt and why)
notes/candidates.md     firmware candidates checked (ZONNYOU/P10, KTE, 4PDA, Masstel, Cubot Rainbow…)
notes/selected-kernel.md why the stock 3.10.72 kernel was kept
scripts/                build + debug tooling (see each file's header)
keylayout/              keylayout files that must live in /system/usr/keylayout
```

## Release assets

GitHub Releases for this repo carry the images (they are too large for git):

| asset | what |
|---|---|
| `boot-port-v7.img` | boot (mmcblk0p7): donor ramdisk + stock 3.10.72 kernel + KT107 props + touchflip init service + fixes |
| `system5.img` | system (mmcblk0p18): LineageOS 14.1 + stock 6.0 vendor blobs + patched services.jar + keylayouts |
| `system6-gapps.img` | same as `system5.img` with **OpenGApps pico (arm, 7.1, 2022-02-15)** pre-installed (GMS 21.48.57, Play Store 29.2.15) |
| `twrp-3.6.1-kt107-final.img` | recovery (mmcblk0p8): working TWRP 3.6.1 |
| `system7-debloated.img` | `system6-gapps.img` + `scripts/debloat.sh` applied (tablet/browsing-only: 39 system apps removed) |
| `touchflip`, `kdump` | prebuilt static ARM helpers (sources in `scripts/`) |

## Quick install (assumes stock Android 6 + TWRP already flashed, and a backup taken)

```bash
# from Android (root adb / su), or from TWRP via adb shell:
adb push boot-port-v7.img /data/local/tmp/boot.img
adb push system5.img     /data/local/tmp/system.img
adb shell 'dd if=/data/local/tmp/boot.img   of=/dev/block/mmcblk0p7 bs=4096; sync'
adb shell 'dd if=/data/local/tmp/system.img of=/dev/block/mmcblk0p18 bs=1048576; sync'
adb shell 'rm -rf /data/dalvik-cache/* /data/data/*; sync; reboot'   # first boot rebuilds boot.oat
```

After the first boot completes, enable the on-screen navigation bar (the tablet has no back button and
the bezel has only one capacitive pad):

```bash
adb shell "content update --uri content://cmsettings/global --bind value:i:1 --where \"name='dev_force_show_navbar'\""
```

Everything else (touch flip, touch calibration, home pad → KEY_HOME, rotation fix, crash fix, thermald
disable) is baked into the images.

## GApps

Use **OpenGApps pico for arm / Android 7.1** — `open_gapps-arm-7.1-pico-20220215.zip`
(sha256 `8c26062b0a54b6b6433e9cce11d76a6a12c13cc8fc3dcaee5875af1662a4b74b`, md5
`ff23028a1fcabbebec0bf3ccb133c0db`; the official opengapps.org/SourceForge links are flaky — the Internet
Archive copy `archive.org/download/open_gapps-arm-7.1-pico-20220215/` works). It contains GMS 21.48.57,
Play Store 29.2.15, GSF, Google Services Framework login, Backup Transport, Contact/Calendar sync, TTS,
ConfigUpdater, ExtServices, partner setup, one-time initializer.

`system6-gapps.img` is the release image with it already installed (sha256 `4cf824bee67e965a4057433028134aa740640467d44ebda310a8ee6a8bce1d44`). To install it into an existing
`system5` image from TWRP (root adb shell, `/system` mounted rw, 584 MB free after install):

```bash
adb push open_gapps-arm-7.1-pico-20220215.zip /data/local/tmp/open_gapps.zip   # in Android or TWRP
# in TWRP:
adb shell 'mount /system; mkdir -p /tmp/g
  unzip -o /data/local/tmp/open_gapps.zip "META-INF/com/google/android/update-binary" -d /tmp/g
  sh /tmp/g/META-INF/com/google/android/update-binary 3 1 /data/local/tmp/open_gapps.zip'
adb shell reboot
```

Notes:
- pico is the right size for 1 GB RAM / no bloat; it installs `com.google.android.setupwizard` alongside
  the CM setup wizard, `addon.d/70-gapps.sh` (survives OTA scripts), and sysconfig permissions.
- Play Store / GMS will want to update themselves on first Wi-Fi connection; Google Play services still
  supports API 23+ so newer 7.1-compatible builds install fine. If sign-in hits Google's "verify it's
  you"/2FA loop (the old stock Android 6 install did — it had years-old GMS + WebView 53), update GMS
  first (Play Store → or sideload an arm-v7a nodpi GMS APK that supports API 25) and optionally replace
  the AOSP WebView (91.0.4472.164 here) with a newer Google WebView build.
- GApps is only in `system6-gapps.img`; the repo's build scripts produce the un-gapped `system5.img`.

## Debloat (tablet / browsing-only mode)

`scripts/debloat.sh` removes 39 optional system apps from `/system` (run as root or in TWRP with `/system`
mounted rw: `mount -o rw,remount /system; sh debloat.sh; sync` then restart). It is already applied in
`system7-debloated.img` (sha256 `80b1ad71f5c8f157b14c08e63a1473c23e8eb561ae21d522b35a3b468cf83f10`).

Removed: CM/LOS extras (Updater, Recorder, AudioFX, CMAudioService, weather provider/manager, LockClock,
Eleven music, Gallery2, ExactCalculator), Snap camera (camera HAL is not functional), FM Radio,
Email/Exchange2, screensavers (BasicDreams, PhotoTable), EasterEgg, printing (PrintSpooler,
PrintRecommendationService), PicoTts (GoogleTTS stays), Development, and the whole telephony/SMS +
contacts + calendar stacks (TeleService, Telecom, TelephonyProvider, Dialer, EmergencyInfo,
CellBroadcastReceiver, CallLogBackup, BlockedNumberProvider, WAPPushManager, messaging, MmsService, Stk,
Contacts/ContactsProvider/GoogleContactsSyncAdapter, Calendar/CalendarProvider/GoogleCalendarSyncAdapter)
— the tablet has no SIM and those apps are unused.

Kept on purpose: Jelly (browser), Terminal, DeskClock, wallpapers, CMSettings/CMParts (navbar switch),
all GApps (Play Store/GMS/WebView), Latin IME, DocumentsUI, system core.
Verified after debloat: system booted, Settings and Jelly open, no FATALs in logcat, navbar/touch
unchanged, 12 Google packages remain. Side effects: the lock-screen EMERGENCY shortcut and the Settings
mobile-network pages no longer work (no Telephony). ~41 MB of /system and ~24 MB RAM freed (the resident
`com.android.phone` process is gone; contacts/calendar providers weren't running anyway).

## The quirks in one screen

- **Touch**: digitizer is a GSLX680-type controller (`mtk-tpd`, type-A multi-touch protocol) **mounted 180°
  rotated** vs the panel, and its Y axis **extends past the LCD** at the bottom (the bezel). The centre of
  that strip is the only capacitive "button" (HOME). A tiny root daemon `touchflip` grabs `mtk-tpd` and
  re-emits a clean slot-0 protocol-B touchscreen via `/dev/uinput` with corrected coordinates, turning a
  touch in the bezel strip into `KEY_HOME`.
- **Rotation**: the `mc3xxx` accelerometer is mounted 90° off. The driver exposes
  `/sys/bus/platform/drivers/gsensor/orientation`; init writes `6` at boot.
- **Screen-off crash**: `system_server` crashes in `eglMakeCurrent`→stock Mali `libMali.so` when ColorFade
  tries to animate the screen off (7.1 libEGL wrapper + 6.0 Mali blob). `services.jar` is DEX-patched so
  `ColorFade.prepare()` returns false and the built-in "skip animation" path is taken.
- **No back button**, only the HOME pad in the bezel (see above) → on-screen navbar via a CMSettings value.
- **Stock CRT/thermal leftovers**: stock `thermald` can't link against 7.1 libbinder → its init service is
  stripped from the ramdisk.
- **No kernel source**: stock 3.10.72 kernel (built 2017-04-24 by `jty@jty-QTJ5`) is kept as-is; a
  "KT107" Android 7.0 kernel found online (3.18.35) is for a different panel (`jd9365`/`ili9881` vs this
  board's `jd9364`) and boot-loops.

See `docs/` for details and `notes/bringup-log.md` for the full story.

## Credits / sources

- Donor ROM: `lineage-14.1-20210729-UNOFFICIAL-Rainbow.zip` from
  `github.com/seluce/android_device_cubot_rainbow` releases (sha256 `2aae28f7…98c385d`)
- M-era blob list reference: `AKB0N/android_vendor_infinix_x510_3.10.72`
- TWRP donor ramdisk: Cubot Rainbow TWRP 3.6.1; SELinux policy v26 from z6u030 TWRP 3.3.1
- MTK kernel 3.10 driver sources used for reference only: `Infinix-Hot-2/Mystery-Kernel-3.10`
  (`mc3xxx_auto`, `hwmsen_helper.c`, `mtk_tpd.c`)
- Original 21-partition dump of the tablet (incl. `nvram`/`proinfo` — device-specific identifiers) is kept
  privately, not in this repo. The `SHA256SUMS.txt` hashes are quoted in `docs/recovery.md`.
