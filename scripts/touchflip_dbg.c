/* touchflip debug build: logs to /data/local/tmp/touchflip.log */
#include <stdio.h>
#include <stdarg.h>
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

#define XMAX 800
#define YMAX 1280

static int logfd = -1;
static void logline(const char *fmt, ...) {
    char b[256];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(b, sizeof(b), fmt, ap);
    va_end(ap);
    if (logfd >= 0 && n > 0) { ssize_t r = write(logfd, b, (size_t)n); (void)r; }
}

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
    ssize_t r = write(ufd, &e, sizeof(e));
    if (r != (ssize_t)sizeof(e)) logline("emit FAIL t=%d c=%d v=%d r=%zd errno=%d\n", type, code, value, r, errno);
}

int main(void) {
    logfd = open("/data/local/tmp/touchflip.log", O_WRONLY | O_CREAT | O_TRUNC, 0666);
    logline("start\n");
    int src = -1;
    for (int i = 0; i < 600 && src < 0; i++) {
        src = find_dev();
        if (src < 0) usleep(100000);
    }
    if (src < 0) { logline("no dev\n"); return 1; }
    int g = ioctl(src, EVIOCGRAB, (void *)1);
    logline("found dev fd=%d grab=%d errno=%d\n", src, g, errno);

    ufd = open("/dev/uinput", O_WRONLY | O_NONBLOCK);
    if (ufd < 0) { logline("uinput open fail %d\n", errno); return 2; }
    ioctl(ufd, UI_SET_EVBIT, EV_SYN);
    ioctl(ufd, UI_SET_EVBIT, EV_KEY);
    ioctl(ufd, UI_SET_KEYBIT, BTN_TOUCH);
    ioctl(ufd, UI_SET_EVBIT, EV_ABS);
    int absv[] = { ABS_MT_SLOT, ABS_MT_TRACKING_ID, ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_MT_TOUCH_MAJOR };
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
    if (write(ufd, &dev, sizeof(dev)) != sizeof(dev)) { logline("udev write fail\n"); return 3; }
    if (ioctl(ufd, UI_DEV_CREATE) < 0) { logline("create fail\n"); return 4; }
    logline("uinput dev created\n");
    fix_perms();

    int touching = 0;
    int btn = 0, btn_seen = 0;
    int saw_pos = 0;
    int raw_x = 0, raw_y = 0;
    long frames = 0, reads = 0;

    struct input_event buf[64];
    for (;;) {
        ssize_t n = read(src, buf, sizeof(buf));
        if (n < 0) {
            if (errno != EAGAIN && errno != EWOULDBLOCK) logline("read err %d\n", errno);
            usleep(2000);
            continue;
        }
        if (n == 0) { usleep(2000); continue; }
        reads++;
        int cnt = (int)(n / sizeof(buf[0]));
        if (reads <= 3) logline("read #%ld n=%zd cnt=%d\n", reads, n, cnt);
        for (int i = 0; i < cnt; i++) {
            struct input_event *e = &buf[i];
            if (e->type == EV_KEY && e->code == BTN_TOUCH) {
                btn = e->value ? 1 : 0; btn_seen = 1;
            } else if (e->type == EV_ABS) {
                if (e->code == ABS_MT_POSITION_X) { raw_x = e->value; saw_pos = 1; }
                else if (e->code == ABS_MT_POSITION_Y) { raw_y = e->value; saw_pos = 1; }
            } else if (e->type == EV_SYN && e->code == SYN_REPORT) {
                frames++;
                int fx = XMAX - raw_x, fy = YMAX - raw_y;
                if (fx < 0) fx = 0; if (fx > XMAX) fx = XMAX;
                if (fy < 0) fy = 0; if (fy > YMAX) fy = YMAX;
                if (btn_seen && btn && !touching) {
                    touching = 1;
                    logline("DOWN raw=(%d,%d) -> (%d,%d) frames=%ld reads=%ld\n", raw_x, raw_y, fx, fy, frames, reads);
                    emit(EV_ABS, ABS_MT_SLOT, 0);
                    emit(EV_ABS, ABS_MT_TRACKING_ID, 1);
                    emit(EV_ABS, ABS_MT_TOUCH_MAJOR, 1);
                    if (saw_pos) { emit(EV_ABS, ABS_MT_POSITION_X, fx); emit(EV_ABS, ABS_MT_POSITION_Y, fy); }
                    emit(EV_KEY, BTN_TOUCH, 1);
                    emit(EV_SYN, SYN_REPORT, 0);
                } else if (touching && btn_seen && !btn) {
                    touching = 0;
                    logline("UP raw=(%d,%d)\n", raw_x, raw_y);
                    emit(EV_ABS, ABS_MT_TRACKING_ID, -1);
                    emit(EV_KEY, BTN_TOUCH, 0);
                    emit(EV_SYN, SYN_REPORT, 0);
                } else if (touching && saw_pos) {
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
