# KT107 firmware candidates

## Downloaded / inspected

### 1. zonnyou_kt107/kt107.rar (Yandex Disk, public, 2019-10-08, sha256 dade14d4…)
From romprovider "ZONNYOU 10.1 KT107 firmware" → https://yadi.sk/d/pjCPMLiXs3DrAA
Contains full scatter firmware (`China phone firmware/`): boot.img, recovery.img, lk.bin,
preloader_kt107_p10.bin, system.img (raw ext4, 2.5 GiB), MT6580_Android_scatter.txt.

- scatter project: **kt107_p10**
- kernel: `Linux version 3.18.35+ (azhuo@azhuo-desktop) #1 SMP PREEMPT Thu Sep 27 18:41:06 CST 2018`
  (gzip at offset 18360 inside kernel blob; plain text = candidates/zonnyou_kt107/boot_kernel_plain.bin)
- kernel sensor names: gc030Anlmipiraw, gc030A, gc2365mipiraw, gc2365submipiraw, gc0339(2), gc2355(1)
- kernel lcm: jd9365_31pin, ili9881 (NOT our jd9364); touch: gslX680 + mtk-tpd; mc3xxx accel
- system build.prop: `ro.build.version.sdk=24` (real OS **Android 7.0 NRD90M**),
  `ro.build.version.release=8.0` (fake string!), `ro.build.fingerprint=Masstel/Masstel_Tab10/Masstel_Tab10:7.0/NRD90M/...`,
  `ro.product.name=P10 device=P10 model=KT107 brand=JTY`, build date 2018-09-27, density 213.
- system.img = 2,684,354,560 bytes > our /system partition (1.5 GiB) → cannot flash as-is.

### 2. Donor (LineageOS 14.1): donor/cubot_rainbow_lineage-14.1-20210729.zip (399,350,575 B)
seluce/android_device_cubot_rainbow release 20210729; repo says "MT6580, 3.18.19, 32bit".
sha256 stored in donor/sha256.txt.

## Seen but not downloadable yet
- needrom.com/download/jty-kt107-2 (official JTY KT107, ROMs 1-7):
  ROM 1/2: KT107_D315_2+32_40PIN_BOE_0339+2365 (full_KT107_port-user 6.0)
  ROM 3: KT107_271164_6580_D2+1+16_40PIN_030A+2385 (full_kt961_port-user 6.0)
  ROM 4: KT107_D3_2+32_31PIN-BOE_0339+2365_4G_56G_315 (full_KT107_port-user 6.0)
  ROM 5: KT107_1+16_31PIN-HSD_030A+2365_HB (full_KT107_port-user 6.0)   <- 1+16 like ours
  ROM 6: KT107_P10_D2_1+16_31PIN-BOE_030A+2385 (full_KT107_port-user 6.0)
  ROM 7: KT107_L1_170518 / KT107_L1_160428 (full_KT107-user 5.1)
  -> site returns Cloudflare/challenge to curl; downloads require login.
- firmwarefile.com/bdf-kt107 → Google Drive id 15myZjP6qpkLF1Q3KNXnc5qA3lgdWMj0K (quota exceeded as of test)
- xdafirmware.com/kte-kt107-p10 → Drive id 1meADPAyTK0MNbwygm6-52sFfTvSnym5K (quota exceeded), file KTE_KT107_P10_MT6580_20181005_8.1.0.zip (697 MB)
- firmwarefile.com/masstel-tab-10-2019-kt107 → Drive id 1GPd7p6Chc7uRAmlVZUlRlWvVrtmK6BoC (quota/blocked)
- firmwaregenius.com / needrom KTE P10 Tab10, romdevelopers MT6580_KTE_KT107_OSv7.0_MID-2020_NRD90M_Masstel_Tab10_ABAO.7z — paid/login

## Device fingerprints (from live device)
- stock: kernel 3.10.72+ jty@jty-QTJ5 2017-04-24, lcm=1-jd9364_wxga_dsi_vdo, density 210, 800x1280
- specdeviceinfo KTE KT107 record (another revision): kernel 3.18.35, lcm feixin_boe_ili9881,
  touch gslX680, cam gc2755 + gc0339nl, modem MOLY.WR8.W1449.MD.WG.MP.V23 2018
