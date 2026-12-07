// Single-threaded host fixture. stock_methods.inc contains source copied at build time.
#include <cstdint>
#include <cstdio>

#define HAL_LOGGING_ENABLED 0
#define AP_TEMPERATURE_SENSOR_MAX_INSTANCES 1
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define WITH_SEMAPHORE(sem) (void)0

namespace AP_HAL {
uint32_t now;
uint32_t millis() { return now; }
}

struct IntParam {
    int value;
    int get() const { return value; }
};
struct AP_TemperatureSensor_Params {
    enum class Type : uint8_t { NONE = 0, ANALOG = 5 };
    enum class Source : uint8_t { None = 0, Pitot_tube = 5, DroneCAN = 6 };
    IntParam type{5}, source{0};
};
struct State {
    uint32_t last_time_ms = 0;
    float temperature = 0;
};
struct AnalogInput {
    bool available = false;
    float volts = 0;
    int attempts = 0, reads = 0;
    bool set_pin(int pin) { ++attempts; return pin == 2 && available; }
    float voltage_average_ratiometric() { ++reads; return volts; }
};
struct AP_TemperatureSensor_Backend {
    State &_state;
    AP_TemperatureSensor_Params &_params;
    AP_TemperatureSensor_Backend(State &s, AP_TemperatureSensor_Params &p)
        : _state(s), _params(p) {}
    virtual void update() = 0;
    bool healthy() const;
    void set_temperature(float);
    void update_external_libraries(float);
};
struct AP_TemperatureSensor_Analog : AP_TemperatureSensor_Backend {
    AnalogInput *_analog_source;
    int _pin = 2;
    float _a[6] = {1, 10, 0, 0, 0, 0};
    AP_TemperatureSensor_Analog(State &s, AP_TemperatureSensor_Params &p, AnalogInput &a)
        : AP_TemperatureSensor_Backend(s, p), _analog_source(&a) {}
    void update() override;
};
struct AP_TemperatureSensor {
    int _num_instances = 1;
    AP_TemperatureSensor_Backend *drivers[1]{};
    State _state[1];
    AP_TemperatureSensor_Params _params[1];
    void update();
    AP_TemperatureSensor_Params::Type get_type(uint8_t) const;
    bool get_temperature(float &, uint8_t) const;
    bool healthy(uint8_t) const;
};

#include "stock_methods.inc"

void trial(bool outage)
{
    AP_TemperatureSensor sensor;
    AnalogInput pin;
    AP_TemperatureSensor_Analog driver(sensor._state[0], sensor._params[0], pin);
    sensor.drivers[0] = &driver;
    const unsigned times[] = {100, 5099, 5100, 5101};
    const float volts[] = {2, 3, 3, 4};
    for (int i = 0; i < 4; ++i) {
        AP_HAL::now = times[i];
        pin.volts = volts[i];
        pin.available = !outage || i == 0 || i == 3;
        sensor.update();
        float returned = -999;
        bool ok = sensor.get_temperature(returned, 0);
        std::printf("%s,%u,%d,%.0f,%d,%d,%u,%.0f,%d,%d,%.0f\n",
                    outage ? "interrupted" : "always_present", times[i], int(pin.available),
                    pin.volts, pin.attempts, pin.reads, unsigned(sensor._state[0].last_time_ms),
                    sensor._state[0].temperature, int(sensor.healthy(0)), int(ok), returned);
    }
}

int main()
{
    std::puts("trial,ms,pin_available,volts,set_pin_calls,voltage_reads,last_ms,stored_C,healthy,read_ok,returned_C");
    trial(false);
    trial(true);
}
