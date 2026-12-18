#!/usr/bin/env python3
"""Calibration helper: polls current focus; whenever focus changes away from the Settings
main list, records the new touchflip.raw lines and presses BACK to return to Settings."""
import subprocess, time, sys

def sh(cmd, t=10):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t).stdout
    except Exception as e:
        return ''

def focus():
    o = sh('adb shell "dumpsys window 2>/dev/null | grep -m1 mCurrentFocus"')
    return o.strip()

def rawlog():
    return sh('adb shell "cat /data/local/tmp/touchflip.raw 2>/dev/null"')

# reset to main settings
sh('adb shell "am force-stop com.android.settings; am start -a android.settings.SETTINGS"')
time.sleep(3)
base = focus()
print('BASE FOCUS:', base)
out = open(sys.argv[1] if len(sys.argv) > 1 else 'D:/hermes/work/kt107-rom/notes/cal-events.txt', 'w')
out.write('BASE %s\n' % base); out.flush()
last_raw = rawlog()
seen_raw_lines = set(last_raw.splitlines())
start = time.time()
while time.time() - start < 150:
    f = focus()
    r = rawlog()
    new = [l for l in r.splitlines() if l not in seen_raw_lines]
    if new:
        for l in new: seen_raw_lines.add(l)
        out.write('TOUCH %s\n' % ' | '.join(new)); out.flush()
    if f != base and 'Settings' not in f.split('/')[-1].split()[0] if f else False:
        pass
    if f and f != base:
        out.write('FOCUS %s\n' % f); out.flush()
        time.sleep(1.0)
        sh('adb shell input keyevent 4')
        time.sleep(2.0)
        base = focus(); print('returned:', base)
    time.sleep(0.7)
out.close()
print('done')
