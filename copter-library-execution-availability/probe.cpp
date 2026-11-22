#include "AP_ROMFS.h"
#include <cstdio>

int main(int argc, char **argv)
{
    if (argc != 2) {
        return 1;
    }
    const char *name = argv[1];
    uint32_t stat_size = 123456;
    uint32_t read_size = 123456;
    const bool present = AP_ROMFS::find_size(name, stat_size);
    const uint8_t *data = AP_ROMFS::find_decompress(name, read_size);
    std::printf("found=%d stat_size=%u data=%s read_size=%u\n", int(present),
                unsigned(stat_size), data ? "present" : "null", unsigned(read_size));
    if (!data) {
        return present ? 1 : 0;
    }
    FILE *out = std::fopen("readback.bin", "wb");
    const bool written = out && (std::fwrite(data, 1, read_size, out) == read_size);
    const bool ok = out && std::fclose(out) == 0 && written &&
                    present && stat_size == read_size;
    AP_ROMFS::free(data);
    return ok ? 0 : 1;
}
