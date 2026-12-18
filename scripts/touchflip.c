/* touchflip: grab the mtk-tpd evdev device and re-emit a clean slot-0 MT protocol-B
 * touchscreen through /dev/uinput with corrected coordinates:
 *   - digitizer is mounted upside-down relative to the panel (180 deg flip)
 *   - digitizer Y axis extends past the LCD at the bottom (bezel with capacitive HOME key),
 *     calibrated: raw_y 1263 = screen top, raw_y 46.5 = screen bottom; raw_y < 46 is bezel,
 *     and the centre of that bezel strip is the HOME button -> emit KEY_HOME.
 * Static ARM EABI binary, runs as root from init. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <dirent.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <linux/input.h>
#include <linux/uinput.h>

static int logfd = -1;
static void lograw(int rx, int ry, int fx, int fy, const char *tag) {
    if (logfd < 0) return;
    char b[96];
    int n = snprintf(b, sizeof(b), "%s raw=%d,%d -> %d,%d\n", tag, rx, ry, fx, fy);
    if (n > 0) { ssize_t r = write(logfd, b, (size_t)n); (void)r; }
}

#define XMAX 800
#define YMAX 1280
#define Y_RAW_TOP 1263.0
#define Y_RAW_BOT 46.5
#define BEZEL_RAW_Y 46
#define HOME_RAW_X_MIN 250
#define HOME_RAW_X_MAX 520

static int find_dev(void) {
    for (int i = 0; i < 32; i++) {
        char path[64];
        snprintf(path, sizeof(path), "/dev/input/event%d", i);
        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) continue;
        char name[96] = {0};
        if (ioctl(fd, EVIOCGNAME(sizeof(name) - 1), name) > 0 && !strcmp(name, "mtk-tpd"))
            return fd;
        close(fd);
    }
    return -1;
}

static void fix_perms(void) {
    for (int i = 0; i < 50; i++) {
        for (int ev = 0; ev < 12; ev++) {
            char path[64];
            snprintf(path, sizeof(path), "/dev/input/event%d", ev);
            int fd = open(path, O_RDONLY | O_NONBLOCK);
            if (fd < 0) continue;
            char name[96] = {0};
            if (ioctl(fd, EVIOCGNAME(sizeof(name) - 1), name) > 0 && !strcmp(name, "kt107-touch")) {
                chmod(path, 0660);
                chown(path, 1000, 1004);
                close(fd);
                return;
            }
            close(fd);
        }
        usleep(100000);
    }
}

static int ufd = -1;
static void emit(int type, int code, int value) {
    struct input_event e;
    memset(&e, 0, sizeof(e));
    e.type = type; e.code = code; e.value = value;
    ssize_t r = write(ufd, &e, sizeof(e)); (void)r;
}

int main(void) {
    /* debug logging only if the file already exists (create it by hand when needed) */
    logfd = open("/data/local/tmp/touchflip.raw", O_WRONLY | O_APPEND);
    if (logfd < 0) logfd = -1;
    int src = -1;
    for (int i = 0; i < 600 && src < 0; i++) {
        src = find_dev();
        if (src < 0) usleep(100000);
    }
    if (src < 0) return 1;
    if (ioctl(src, EVIOCGRAB, (void *)1) < 0) { /* ignore */ }

    ufd = open("/dev/uinput", O_WRONLY | O_NONBLOCK);
    if (ufd < 0) return 2;
    ioctl(ufd, UI_SET_EVBIT, EV_SYN);
    ioctl(ufd, UI_SET_EVBIT, EV_KEY);
    ioctl(ufd, UI_SET_KEYBIT, BTN_TOUCH);
    ioctl(ufd, UI_SET_KEYBIT, KEY_HOME);
    ioctl(ufd, UI_SET_EVBIT, EV_ABS);
    int absv[] = { ABS_MT_SLOT, ABS_MT_TRACKING_ID, ABS_MT_POSITION_X, ABS_MT_POSITION_Y,
                   ABS_MT_TOUCH_MAJOR };
    for (unsigned i = 0; i < sizeof(absv) / sizeof(absv[0]); i++)
        ioctl(ufd, UI_SET_ABSBIT, absv[i]);
    ioctl(ufd, UI_SET_PROPBIT, INPUT_PROP_DIRECT);

    struct uinput_user_dev dev;
    memset(&dev, 0, sizeof(dev));
    snprintf(dev.name, UINPUT_MAX_NAME_SIZE, "kt107-touch");
    dev.id.bustype = BUS_I2C; dev.id.vendor = 0x1; dev.id.product = 0x1; dev.id.version = 1;
    dev.absmin[ABS_MT_SLOT] = 0; dev.absmax[ABS_MT_SLOT] = 9;
    dev.absmin[ABS_MT_TRACKING_ID] = 0; dev.absmax[ABS_MT_TRACKING_ID] = 65535;
    dev.absmin[ABS_MT_POSITION_X] = 0; dev.absmax[ABS_MT_POSITION_X] = XMAX;
    dev.absmin[ABS_MT_POSITION_Y] = 0; dev.absmax[ABS_MT_POSITION_Y] = YMAX;
    dev.absmin[ABS_MT_TOUCH_MAJOR] = 0; dev.absmax[ABS_MT_TOUCH_MAJOR] = 100;
    if (write(ufd, &dev, sizeof(dev)) != sizeof(dev)) return 3;
    if (ioctl(ufd, UI_DEV_CREATE) < 0) return 4;
    fix_perms();

    /* raw stream: type-A MT protocol (BTN_TOUCH + ABS_MT_* + SYN_MT_REPORT + SYN_REPORT)
     * touching: 0 idle, 1 touch, 2 home button press (swallow until up), 3 bezel junk */
    int touching = 0;
    int btn = 0, btn_seen = 0;
    int saw_pos = 0;
    int raw_x = 0, raw_y = 0;

    struct input_event buf[64];
    for (;;) {
        ssize_t n = read(src, buf, sizeof(buf));
        if (n <= 0) { usleep(2000); continue; }
        int cnt = (int)(n / sizeof(buf[0]));
        for (int i = 0; i < cnt; i++) {
            struct input_event *e = &buf[i];
            if (e->type == EV_KEY && e->code == BTN_TOUCH) {
                btn = e->value ? 1 : 0; btn_seen = 1;
            } else if (e->type == EV_ABS) {
                if (e->code == ABS_MT_POSITION_X) { raw_x = e->value; saw_pos = 1; }
                else if (e->code == ABS_MT_POSITION_Y) { raw_y = e->value; saw_pos = 1; }
            } else if (e->type == EV_SYN && e->code == SYN_REPORT) {
                int fx = XMAX - raw_x;
                int fy = (int)((Y_RAW_TOP - raw_y) * (double)YMAX / (Y_RAW_TOP - Y_RAW_BOT) + 0.5);
                if (fx < 0) fx = 0; if (fx > XMAX) fx = XMAX;
                if (fy < 0) fy = 0; if (fy > YMAX) fy = YMAX;
                int bezel = (raw_y < BEZEL_RAW_Y);
                if (btn_seen && btn && touching == 0) {
                    if (bezel && raw_x >= HOME_RAW_X_MIN && raw_x <= HOME_RAW_X_MAX) {
                        touching = 2;
                        lograw(raw_x, raw_y, fx, fy, "HOME");
                        emit(EV_KEY, KEY_HOME, 1);
                        emit(EV_SYN, SYN_REPORT, 0);
                        emit(EV_KEY, KEY_HOME, 0);
                        emit(EV_SYN, SYN_REPORT, 0);
                    } else if (bezel) {
                        touching = 3;
                        lograw(raw_x, raw_y, fx, fy, "BEZEL");
                    } else {
                        touching = 1;
                        lograw(raw_x, raw_y, fx, fy, "DOWN");
                        emit(EV_ABS, ABS_MT_SLOT, 0);
                        emit(EV_ABS, ABS_MT_TRACKING_ID, 1);
                        emit(EV_ABS, ABS_MT_TOUCH_MAJOR, 1);
                        if (saw_pos) {
                            emit(EV_ABS, ABS_MT_POSITION_X, fx);
                            emit(EV_ABS, ABS_MT_POSITION_Y, fy);
                        }
                        emit(EV_KEY, BTN_TOUCH, 1);
                        emit(EV_SYN, SYN_REPORT, 0);
                    }
                } else if (btn_seen && !btn && (touching == 2 || touching == 3)) {
                    touching = 0;
                } else if (touching == 1 && btn_seen && !btn) {
                    touching = 0;
                    emit(EV_ABS, ABS_MT_TRACKING_ID, -1);
                    emit(EV_KEY, BTN_TOUCH, 0);
                    emit(EV_SYN, SYN_REPORT, 0);
                } else if (touching == 1 && saw_pos) {
                    lograw(raw_x, raw_y, fx, fy, "MOVE");
                    emit(EV_ABS, ABS_MT_POSITION_X, fx);
                    emit(EV_ABS, ABS_MT_POSITION_Y, fy);
                    emit(EV_SYN, SYN_REPORT, 0);
                }
                btn_seen = 0; saw_pos = 0;
            }
        }
    }
    return 0;
}
