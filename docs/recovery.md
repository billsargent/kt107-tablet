# Recovery, backup and restore

## What exists

- **Full raw dump of the original Android 6 state** — 21 partitions read with root adb before anything
  was flashed, SHA-256 verified 21/21:

  `proinfo, nvram, protect1, protect2, seccfg, lk, boot, recovery, para, logo, expdb, frp, nvdata,
  metadata, oemkeystore, secro, keystore, system, flashinfo, preloader_boot0, preloader_boot1`
  (userdata and intsd were deliberately not dumped).

  The images themself are **not published** (they contain this unit's NVRAM/IMEI/Wi-Fi MAC/proinfo).
  `SHA256SUMS.txt` from that dump:

  ```
  bbd05cf6097ac9b1f89ea29d2542c1b7b67ee46848393895f5a9e43fa1f621e5  proinfo.img
  1b6eed881db2498f545d4572457972ec2e5492b97dd0e8ccd64d9598e3184f66  nvram.img
  863f87abb226e53d118f3328ed640a42a86a979e4f1cb1fd683e0bb1216e2a3d  protect1.img
  41cec2f1ee96ed837791ee1030f9a7c015d387c263e50dfbc767b71fa16a5413  protect2.img
  8a39d2abd3999ab73c34db2476849cddf303ce389b35826850f9a700589b4a90  seccfg.img
  d06795b93ad18034cf5ad7012779451d11e76f36ba81065a9c36303a2465b317  lk.img
  82064760a4b2ec6536b2997542c99959710ba9c0f5779abf2baf2dab03066cb1  boot.img
  bf1851092af1861f86ce7465e0deec408411436c92dcd72a0b0e4a48ab9406a9  recovery.img
  63bbe03b70930dd60c58dc8663c70c588bfbe38946e3d66dd8efedfa77114ba6  para.img
  4d083b1c39f625c7eee760627eef3b33a94dac2b46de2a3ed968412c5ad0a6c3  logo.img
  e5b844cc57f57094ea4585e235f36c78c1cd222262bb89d53c94dcb4d6b3e55d  expdb.img
  8db314d7d777d4fb0f6aee1f7d6f9df046cf69efdd901015f2c30aadea9370d3  frp.img
  28967292b444bbe8aef1172a1e314ba1f35b836c2596681197aeef4f1f64c40d  nvdata.img
  0dafeea4447284c2837e78a821f029175f8db5cf659815aa73467a1862c8b802  metadata.img
  5647f05ec18958947d32874eeb788fa396a05d0bab7c1b71f112ceb7e9b31eee  oemkeystore.img
  a01c6c6cf2f98f87644509cd7fc796df79f49b2f49ad2d0ce40ac41d772ed7ce  secro.img
  2daeb1f36095b44b318410b3f4e8b5d989dcc7bb023d1426c492dab0a3053e74  keystore.img
  1e712b7495220ae4be19d3d32370837ec27286efdf72e705ecc9bcd22e646051  system.img
  704b9ed192e74b79f65f0b921854574e8199439b6b89dd4fa25fb344487a170a  flashinfo.img
  fae7c60b142a663cdc00906f299fab431781fdb77dc55093e0f944638c31c30d  preloader_boot0.img
  bb9f8df61474d25e71fa00722318cd387396ca1736605e1248821cc0de3d3af8  preloader_boot1.img
  ```

  (Magisk also kept its own pre-Magisk `boot.img.gz` backup on the device.)

- **Working TWRP 3.6.1** — release asset `twrp-3.6.1-kt107-final.img`
  (sha256 `0fc97935717964db60ba58a70c4d7fbd02b703f770d215280d177be85ceabcb4`), flashed to
  `mmcblk0p8` (recovery). UI upright, touch correct, all partitions mountable, root adb / MTP.

## Building TWRP (`scripts/port_twrp.py`)

- Donor ramdisk: Cubot Rainbow TWRP 3.6.1 (seluce/android_twrp_device release).
- Kernel: stock KT107 3.10.72 kernel from the recovery dump, page size 2048, stock header
  (kernel 0x80008000, ramdisk 0x84000000, tags 0x8e000000), cmdline
  `bootopt=64S3,32S1,32S1 androidboot.selinux=permissive`.
- SELinux: donor sepolicy is v30 and the 3.10 kernel rejects it ("Could not load policy: Invalid
  argument" → init reboots = bootloop). Replace sepolicy + `*_contexts` + `selinux_version` with the
  v26 set from TWRP 3.3.1 (z6u030), and set `ro.boot.selinux=disable` in default.prop.
- fstab `/etc/recovery.fstab`: `/dev/block/platform/mtk-msdc.0/11120000.MSDC0/by-name/*`
  (TWRP 3.6 does not create the short `…/mtk-msdc.0/by-name` path that 3.3.1 had). Partitions: boot,
  logo, recovery, lk, para, proinfo, nvram, nvdata, protect1, protect2, secro, frp, keystore, metadata,
  oemkeystore, system, cache, userdata, intsd, external_sd (`mmcblk1p1`), usbotg.
- Display: `persist.twrp.rotation` = 0. This panel shows the raw framebuffer 180-flipped relative to
  Android's logical UI, but TWRP's logical drawing at rotation 0 matches the digitizer's native axes, so
  rotation 0 gives upright display *and* (after the touch patch) upright touch.
  The z6u030 TWRP 3.3.1 was compiled with a 180 flip for its own panel, which is why it appeared
  upside-down here.
- Touch patch: in the donor `libminuitwrp.so` the `vk_tp_to_screen` computed
  `(v − min)·(fb−1)/(max−min)`; at vaddrs 0x13972 and 0x13988 the 2-byte Thumb instruction
  `subs r0, r0, r1` (`40 1a`) is replaced with `subs r0, r2, r0` (`10 1a`) so the numerator becomes
  `(max − v)` — a 180° flip of X and Y.
- default.prop overrides: KT107/JTY, `ro.sf.lcd_density=210`, `ro.secure=0`, `ro.debuggable=1`,
  `ro.boot.selinux=disable`; `init.recovery.mt6580.rc` adds mkdirs + adbd start.

## Entering recovery

- From Android: `adb reboot recovery`.
- From power-off: hold **Vol-Up + Power** → MTK boot menu → **Recovery Mode**.
- If the tablet boots straight into recovery on power-on, the `para` BCB is stale: restore stock
  `para.img` (`dd` to `mmcblk0p9`) or use TWRP → Reboot → System (a normal TWRP reboot clears the BCB
  via the misc partition only if you reboot to system). Stock `para.img`'s first 4 KiB is zero = no BCB.
- If it hangs after flashing a bad kernel: MTK boot menu → **Normal Boot**, or re-enter the menu with
  Vol-Up+Power.

## Restoring the stock Android 6 state

From Android (root adb) or from TWRP (adb shell runs as root there too):

```bash
adb push boot.img          /data/local/tmp/x.img && adb shell 'dd if=/data/local/tmp/x.img of=/dev/block/mmcblk0p7  bs=4096; sync'
adb push system.img        /data/local/tmp/x.img && adb shell 'dd if=/data/local/tmp/x.img of=/dev/block/mmcblk0p18 bs=1048576; sync'
adb push para.img          /data/local/tmp/x.img && adb shell 'dd if=/data/local/tmp/x.img of=/dev/block/mmcblk0p9  bs=4096; sync'
adb push recovery.img      /data/local/tmp/x.img && adb shell 'dd if=/data/local/tmp/x.img of=/dev/block/mmcblk0p8  bs=4096; sync'   # stock recovery (optional)
adb shell 'rm -rf /data/dalvik-cache/* /data/data/*; sync; reboot'   # clean /data for stock
```

Never write the dump's `nvram.img` / `proinfo.img` unless those partitions were actually damaged —
they carry the unit's IMEI/Wi-Fi MAC and calibration data, and every unit differs.

Note: stock Android 6 had **no working rotation** (accelerometer 90° off ⇒ landscape UI when held in
portrait, "rotate left to read it") and the home pad only ever sent a touch at the bottom-centre of the
screen. Those are hardware quirks described in `docs/hardware.md`, worked around in the LineageOS port.

## Other observed failure modes (for reference)

- Flashing the downloaded "KT107" Android 7.0 / Masstel Tab10 kernel (3.18.35, `jd9365_31pin` /
  `ili9881` display drivers) → bootloop on this board (`jd9364` panel); restored stock boot via TWRP.
- Flashing a boot image containing a system whose files are mode 0777 (lost through a Windows copy)
  → init "skipping insecure file", logd/vold/debuggerd "not found", black screen — build system images
  with debugfs as in `build-and-flash.md`.
