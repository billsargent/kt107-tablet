/* kdump: dump /proc/kmsg to the expdb block device (mmcblk0p11) for hang debugging.
 * Runs as an early init service (root). Static ARM EABI binary. */
#include <fcntl.h>
#include <unistd.h>
#include <string.h>

int main(void) {
    int out = -1;
    for (int i = 0; i < 600 && out < 0; i++) {
        out = open("/dev/block/mmcblk0p11", O_WRONLY, 0600);
        if (out < 0) usleep(100000);
    }
    const char *hdr = "\n=== KT107 KDUMP START ===\n";
    if (out >= 0) { ssize_t r = write(out, hdr, strlen(hdr)); (void)r; fsync(out); }
    int in = -1;
    for (int i = 0; i < 600 && in < 0; i++) {
        in = open("/proc/kmsg", O_RDONLY | O_NONBLOCK);
        if (in < 0) usleep(100000);
    }
    if (in < 0 || out < 0) { usleep(600000000); return 1; }
    char buf[8192];
    int n_since_sync = 0;
    for (;;) {
        ssize_t n = read(in, buf, sizeof(buf));
        if (n > 0) {
            ssize_t r = write(out, buf, (size_t)n);
            (void)r;
            ssize_t r2 = write(out, "\n", 1);
            (void)r2;
            if (++n_since_sync >= 16) { fsync(out); n_since_sync = 0; }
        } else {
            usleep(100000);
            if (n_since_sync) { fsync(out); n_since_sync = 0; }
        }
    }
    return 0;
}
