#include "AP_LeakDetector.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {
uint32_t clock_ms;
int configured_pin;
float voltage;
bool digital_level;
bool analog_available = true;
unsigned digital_reads, analog_reads, pin_attempts, mode_calls;
AP_HAL::AnalogSource source;
AP_HAL::AnalogIn analog_input;
AP_HAL::GPIO gpio;
const AP_HAL::HAL test_hal = {&analog_input, &gpio};
}
const AP_HAL::HAL& hal = test_hal;

void AP_Param::setup_object_defaults(void* object, const GroupInfo* info)
{
    for (; info->name; ++info) {
        AP_Int8* slot = reinterpret_cast<AP_Int8*>(static_cast<char*>(object) + info->offset);
        slot->value = std::strcmp(info->name, "1_PIN") == 0 ? configured_pin : info->value;
    }
}
uint32_t AP_HAL::millis() { return clock_ms; }
bool AP_HAL::AnalogIn::valid_analog_pin(int8_t pin) { return pin == 13; }
AP_HAL::AnalogSource* AP_HAL::AnalogIn::channel(int8_t pin)
{
    if (pin != 13) std::abort();
    return &source;
}
bool AP_HAL::AnalogSource::set_pin(int8_t pin)
{
    if (pin != 13) std::abort();
    ++pin_attempts;
    return analog_available;
}
float AP_HAL::AnalogSource::voltage_average() { ++analog_reads; return voltage; }
void AP_HAL::GPIO::pinMode(int8_t pin, uint8_t mode)
{
    if (pin != 50 || mode != HAL_GPIO_INPUT) std::abort();
    ++mode_calls;
}
uint8_t AP_HAL::GPIO::read(int8_t pin)
{
    if (pin != 50) std::abort();
    ++digital_reads;
    return digital_level;
}

void sample(AP_LeakDetector& detector, const char* label, uint32_t time, bool expected)
{
    clock_ms = time;
    bool reported = detector.update();
    std::printf("%s,%u,%d,%.2f,%d,%d,%u,%u,%u,%u\n", label, unsigned(time),
                digital_level, voltage, analog_available, reported,
                digital_reads, mode_calls, pin_attempts, analog_reads);
    if (expected != reported || detector.get_status() != reported) std::exit(2);
}
int main()
{
    std::puts("sample,time_ms,digital_level,analog_volts,analog_available,reported,digital_reads,mode_calls,pin_attempts,analog_reads");
    configured_pin = 50;
    AP_LeakDetector digital;
    digital.init();
    if (digital.get_pin(0) != 50 || digital.get_pin(1) != -1 || digital.get_pin(2) != -1) return 3;
    sample(digital, "digital dry", 4000, false);
    digital_level = true;
    sample(digital, "digital wet", 4100, true);
    digital_level = false;
    sample(digital, "digital dry held", 7099, true);
    sample(digital, "digital dry clear", 7100, false);

    configured_pin = 13;
    AP_LeakDetector analog;
    analog.init();
    if (analog.get_pin(0) != 13 || analog.get_pin(1) != -1 || analog.get_pin(2) != -1) return 3;
    voltage = 2.0f;
    sample(analog, "analog threshold dry", 8000, false);
    voltage = 2.25f;
    sample(analog, "analog wet", 8100, true);
    analog_available = false;
    sample(analog, "analog unavailable held", 11099, true);
    sample(analog, "analog unavailable clear", 11100, false);
    analog_available = true;
    sample(analog, "analog available wet", 11200, true);
    voltage = 1.0f;
    sample(analog, "analog dry clear", 14200, false);
    return 0;
}
