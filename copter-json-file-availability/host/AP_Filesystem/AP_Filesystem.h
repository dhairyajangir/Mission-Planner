#pragma once
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace AP {
class HostFilesystem {
public:
    int stat(const char *name, struct stat *result) { return ::stat(name, result); }
    int open(const char *name, int flags) {
#ifdef _WIN32
        flags |= O_BINARY;
#endif
        return ::open(name, flags);
    }
    int read(int fd, char *buf, unsigned int size) { return ::read(fd, buf, size); }
    int close(int fd) { return ::close(fd); }
};
inline HostFilesystem &FS() {
    static HostFilesystem filesystem;
    return filesystem;
}
}
