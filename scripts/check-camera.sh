#!/usr/bin/env bash
# prints camera enumeration; pass when two CAM entries appear
adb shell 'su -c "cat /proc/driver/camera_info; echo; cat /proc/driver/camera_infos; echo"' | tr -d '\r'
adb shell 'dumpsys media.camera' 2>/dev/null | tr -d '\r' | grep -E 'Number of camera devices|Facing:'
