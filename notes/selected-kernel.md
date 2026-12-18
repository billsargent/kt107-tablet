# Kernel candidate log

## candidate: zonnyou kt107.rar boot.img (KT107 P10, kernel 3.18.35+, azhuo 2018-09-27)
- flashed p7 from TWRP 2026-12-18 02:34; device never reached adb after 85 s; owner reported boot loop.
- reason: kernel lcm drivers are jd9365_31pin / ili9881, not our jd9364; also 3.18.35 vs our 3.10.72 BSP.
- restored p7 from dump boot.img (sha256 82064760a4b2ec65…) at 02:41; Android 6 (sdk 22) booted OK.

## status
stock kernel (3.10.72+, jty@jty-QTJ5, 2017-04-24) stays as "selected-kernel" for now.
still hunting: needrom JTY KT107 ROMs (login-walled), BDF/KTE drive links (quota).
