#pragma once
#include <AP_HAL/AP_HAL.h>
#include <cstddef>

struct AP_Int8 {
    int8_t value;
    operator int8_t() const { return value; }
};
struct AP_Param {
    struct GroupInfo { const char* name; size_t offset; int8_t value; };
    static void setup_object_defaults(void* object, const GroupInfo* info);
};
#define AP_GROUPINFO(name, id, T, member, value) {name, offsetof(T, member), value}
#define AP_GROUPEND {nullptr, 0, 0}
