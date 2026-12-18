#!/system/bin/sh
# debloat.sh - "tablet mode" debloat for the KT107 LOS 14.1 port (browsing-only use).
# Run as root (adb shell as root, or TWRP shell) with /system mounted rw:
#   mount -o rw,remount /system
#   sh /path/debloat.sh
# Removes (reversible only by reflashing a system image):
#   CM/LOS extras: Updater, Recorder, AudioFX, CMAudioService, WeatherProvider,
#     WeatherManagerService, LockClock, Eleven (music), Gallery2, ExactCalculator, LivePresets
#   Camera app: Snap (camera HAL not functional on this port)
#   Adobe/other: FM Radio, Email, Exchange2, BasicDreams, PhotoTable, EasterEgg,
#     PrintSpooler, PrintRecommendationService, PicoTts (GoogleTTS from GApps stays), Development
#   Telephony/SMS stack (tablet has no SIM): TeleService (com.android.phone), Telecom,
#     TelephonyProvider, Dialer, EmergencyInfo, CellBroadcastReceiver, CallLogBackup,
#     BlockedNumberProvider, WAPPushManager, messaging, MmsService, Stk
#   Contacts & calendar (unused): Contacts, ContactsProvider, GoogleContactsSyncAdapter,
#     Calendar, CalendarProvider, GoogleCalendarSyncAdapter
# Kept on purpose: Jelly (browser), Terminal, DeskClock, wallpapers, CMSettings/CMParts (navbar),
#   all GApps (Play Store/GMS/WebView), Latin IME, DocumentsUI, system core.

SYS=${SYS:-/system}
for d in \
  priv-app/Updater priv-app/Recorder priv-app/Snap priv-app/AudioFX priv-app/CMAudioService \
  priv-app/WeatherProvider priv-app/WeatherManagerService priv-app/FMRadio priv-app/MmsService \
  priv-app/TeleService priv-app/Telecom priv-app/TelephonyProvider priv-app/Dialer \
  priv-app/EmergencyInfo priv-app/CellBroadcastReceiver priv-app/CallLogBackup \
  priv-app/BlockedNumberProvider priv-app/Contacts priv-app/ContactsProvider \
  priv-app/CalendarProvider priv-app/Eleven priv-app/Gallery2 \
  app/LockClock app/Email app/Exchange2 app/messaging app/Stk app/BasicDreams app/PhotoTable \
  app/EasterEgg app/PrintSpooler app/PrintRecommendationService app/PicoTts app/Development \
  app/WAPPushManager app/GoogleContactsSyncAdapter app/Calendar app/GoogleCalendarSyncAdapter \
  app/ExactCalculator ; do
  [ -e "$SYS/$d" ] && rm -rf "$SYS/$d" && echo "removed /$d"
done
sync
echo "done"
