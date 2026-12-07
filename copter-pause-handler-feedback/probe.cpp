// Inert host environment for the extracted Copter method. No transport or controller.
#include <cstdint>
#include <cstdio>
#include "dialect.inc"

using std::uint8_t;
struct mavlink_command_int_t { float param1; };

struct ModeDouble {
    bool pause_result, resume_result;
    unsigned pause_calls = 0, resume_calls = 0;
    ModeDouble(bool p, bool r) : pause_result(p), resume_result(r) {}
    bool pause()  { ++pause_calls; return pause_result; }
    bool resume() { ++resume_calls; return resume_result; }
};

struct { ModeDouble *flightmode; } copter;

struct GCS_MAVLINK_Copter {
    unsigned text_calls = 0;
    int severity = -1;
    const char *text = "";
    MAV_RESULT handle_command_pause_continue(const mavlink_command_int_t &);
    void send_text(MAV_SEVERITY level, const char *message) {
        ++text_calls;
        severity = level;
        text = message;
    }
};

#include "handler.inc"

void observe(const char *name, int selector, bool pause, bool resume)
{
    ModeDouble mode(pause, resume);
    copter.flightmode = &mode;
    GCS_MAVLINK_Copter gcs;
    const auto result = gcs.handle_command_pause_continue({static_cast<float>(selector)});
    std::printf("%s,%d,%d,%u,%u,%u,%d,%s\n", name, selector, int(result),
                mode.pause_calls, mode.resume_calls, gcs.text_calls, gcs.severity, gcs.text);
    copter.flightmode = nullptr;
}

int main()
{
    std::puts("case,selector,result,pause_calls,resume_calls,text_calls,severity,text");
    observe("pause_accepted", 0, true, false);
    observe("pause_declined", 0, false, true);
    observe("resume_accepted", 1, false, true);
    observe("resume_declined", 1, true, false);
    observe("unsupported_integer", 2, true, true);
}
