/* Loopback-only observation relay for one disarmed SITL GUI link.
 * Keep the simulator-side socket open across two GUI connections.
 */
#include <arpa/inet.h>
#include <errno.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static void stop(const char *name) { perror(name); exit(2); }

static void event(const char *name, int session)
{
    struct timeval tv;
    gettimeofday(&tv, NULL);
    printf("%ld.%06ld %s %d\n", (long)tv.tv_sec, (long)tv.tv_usec, name, session);
    fflush(stdout);
}

static void sendall(int fd, const char *buf, size_t size)
{
    while (size) {
        ssize_t n = send(fd, buf, size, MSG_NOSIGNAL);
        if (n < 1) stop("send");
        size -= n;
        buf += n;
    }
}

static FILE *record(const char *prefix, int session)
{
    char name[120];
    snprintf(name,sizeof(name),"/evidence/%s-%d.bin",prefix,session);
    FILE *f = fopen(name,"wb");
    if (!f) stop(name);
    setvbuf(f,NULL,_IONBF,0);
    return f;
}

int main(void)
{
    struct sockaddr_in addr = { .sin_family=AF_INET, .sin_addr.s_addr=htonl(INADDR_LOOPBACK), .sin_port=htons(5775) };
    int server=socket(AF_INET,SOCK_STREAM,0);
    if (server<0 || bind(server,(struct sockaddr*)&addr,sizeof(addr)) || listen(server,2)) stop("listen");
    addr.sin_port=htons(5760);
    event("LISTEN",0);
    int peer=-1, upstream=-1, session=0, phase=0;
    FILE *down=NULL, *up=NULL, *during=NULL;
    char buf[32768];
    while (access("/evidence/finish",F_OK)) {
        if (session==1 && phase==0 && !access("/evidence/pause",F_OK)) {
            phase=1;
            during=record("during",1);
            event("WITHHOLD",1);
        }
        if (phase==1 && !access("/evidence/drop",F_OK)) {
            shutdown(peer,SHUT_RDWR);
            close(peer);
            peer=-1;
            phase=2;
            event("CLOSE_GUI",1);
        }
        if (phase==2 && !access("/evidence/restore",F_OK)) {
            phase=3;
            event("ENABLE_NEW_GUI",2);
        }
        struct pollfd fds[]={{peer<0 && (phase==0 || phase==3) ? server:-1,POLLIN,0},
                             {upstream,POLLIN,0},{peer,POLLIN,0}};
        int ready=poll(fds,3,100);
        if (ready<0 && errno==EINTR) continue;
        if (ready<0) stop("poll");
        if (fds[0].revents&POLLIN) {
            peer=accept(server,NULL,NULL);
            if (peer<0 || ++session>2) stop("accept");
            if (upstream<0) {
                upstream=socket(AF_INET,SOCK_STREAM,0);
                if (upstream<0 || connect(upstream,(struct sockaddr*)&addr,sizeof(addr))) stop("sim connect");
            }
            if (up) fclose(up);
            if (down) fclose(down);
            up=record("up",session);
            down=record("down",session);
            event("GUI_SESSION",session);
        }
        if (fds[1].revents) {
            ssize_t n=recv(upstream,buf,sizeof(buf),0);
            if (n<=0) stop("sim read");
            if (peer>=0 && phase!=1) {
                sendall(peer,buf,(size_t)n);
                fwrite(buf,1,n,down);
            } else if (during) {
                fwrite(buf,1,n,during);
            }
        }
        if (fds[2].revents) {
            ssize_t n=recv(peer,buf,sizeof(buf),0);
            if (n<=0) { event("PEER_ENDED",session); return 3; }
            if (phase!=1) {
                sendall(upstream,buf,(size_t)n);
                fwrite(buf,1,n,up);
            }
        }
    }
    event("OBSERVATION_END",session);
    return 0;
}
