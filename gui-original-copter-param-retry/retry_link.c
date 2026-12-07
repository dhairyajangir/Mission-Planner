/* Local fixture for an incomplete download. Never forwards vehicle control commands. */
#include <arpa/inet.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#include <time.h>

static int read_all(int fd, unsigned char *p, size_t n) {
    while (n) {
        ssize_t k = read(fd, p, n);
        if (k <= 0) return 0;
        n -= k;
        p += k;
    }
    return 1;
}
static int write_all(int fd, const unsigned char *p, size_t n) {
    while (n) {
        ssize_t k = write(fd, p, n);
        if (k <= 0) return 0;
        n -= k;
        p += k;
    }
    return 1;
}
static void pump(int from, int to, int from_sim) {
    unsigned char packet[300] = {0};
    unsigned int heartbeat_count = 0;
    FILE *raw = fopen(from_sim ? "/evidence/simulator-wire.bin" : "/evidence/client-wire.bin", "wb");
    FILE *allowed = fopen(from_sim ? "/evidence/to-client.bin" : "/evidence/to-simulator.bin", "wb");
    if (!raw || !allowed) return;
    setbuf(raw, NULL);
    setbuf(allowed, NULL);
    /* Keep early individually requested keys, then bound distinct names on the client. */
    unsigned char param_names[12][16] = {{0}};
    unsigned int names = 0;
    int full_allowed = 0;
    while (read_all(from, packet, 1)) {
        if (packet[0] != 253 && packet[0] != 254) continue;
        int header = packet[0] == 253 ? 10 : 6;
        if (!read_all(from, packet+1, header-1)) return;
        int tail = packet[1]+2+((header == 10 && (packet[2]&1)) ? 13 : 0);
        if (!read_all(from, packet+header, tail)) return;
        int id = header == 10 ? (packet[7] | packet[8]<<8 | packet[9]<<16) : packet[5];
        unsigned char *body = packet+header;
        fwrite(packet, 1, header+tail, raw);
        if (from_sim) {
            if (id == 0 && packet[1] >= 7 && (++heartbeat_count % 10 == 1))
                printf("vehicle heartbeat base_mode=%u\n", body[6]);
            if (id == 22 && packet[1] >= 8) {
                unsigned int total = body[4] | body[5]<<8;
                unsigned int idx = body[6] | body[7]<<8;
                if (!full_allowed && access("/evidence/release-parameters", F_OK) == 0) {
                    full_allowed = 1;
                    puts("full forwarding active");
                }
                if (packet[1] < 24) continue;
                unsigned int slot = 0;
                while (slot < names && memcmp(param_names[slot],body+8,16)) slot++;
                if (!full_allowed && slot == names) {
                    if (names == 12) continue;
                    memcpy(param_names[names++],body+8,16);
                }
                printf("forward PARAM_VALUE index=%u count=%u\n", idx, total);
            }
        } else {
            /* Heartbeat, PARAM_REQUEST_READ/LIST, REQUEST_DATA_STREAM, TIMESYNC. */
            int allow = id == 0 || id == 20 || id == 21 || id == 66 || id == 111 || id == 183 || id == 253;
            if (id == 76 && packet[1] >= 30) {
                unsigned int command = body[28] | body[29]<<8;
                /* Request message, capabilities, banner, or a telemetry interval. */
                allow = command == 512 || command == 520 || command == 42428 || command == 511;
            }
            if (!allow) continue;
            if (id == 21) {
                struct timespec now;
                clock_gettime(CLOCK_REALTIME, &now);
                printf("forward PARAM_REQUEST_LIST %lld%09ld\n", (long long)now.tv_sec, now.tv_nsec);
            }
        }
        if (!write_all(to, packet, header+tail)) return;
        fwrite(packet, 1, header+tail, allowed);
    }
}
int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGPIPE,SIG_IGN);
    struct sockaddr_in address = { .sin_family=AF_INET, .sin_addr.s_addr=htonl(INADDR_LOOPBACK), .sin_port=htons(5765) };
    int server = socket(AF_INET,SOCK_STREAM,0);
    if (bind(server,(void *)&address,sizeof(address)) || listen(server,1)) return 1;
    int gui = accept(server,NULL,NULL);
    if (gui < 0) return 2;
    close(server);
    address.sin_port = htons(5760);
    int sim = socket(AF_INET,SOCK_STREAM,0);
    if (connect(sim,(void *)&address,sizeof(address))) return 3;
    pid_t child = fork();
    if (child < 0) return 4;
    if (!child) { pump(gui,sim,0); _exit(0); }
    pump(sim,gui,1);
    kill(child,SIGTERM);
    waitpid(child,NULL,0);
    return 0;
}
