#pragma once
#include <cstdint>
#include <cstring>
#include <new>
#define HAL_GPIO_INPUT 0
#define NEW_NOTHROW new (std::nothrow)
#define CLASS_NO_COPY(T) T(const T&) = delete; T& operator=(const T&) = delete

namespace AP_HAL {
struct AnalogSource {
    bool set_pin(int8_t pin);
    float voltage_average();
};
struct AnalogIn {
    bool valid_analog_pin(int8_t pin);
    AnalogSource* channel(int8_t pin);
};
struct GPIO {
    void pinMode(int8_t pin, uint8_t mode);
    uint8_t read(int8_t pin);
};
struct HAL { AnalogIn* analogin; GPIO* gpio; };
uint32_t millis();
}
