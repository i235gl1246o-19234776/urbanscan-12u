#pragma once

#include <cstdint>

#include "adcs.hpp"
#include "hal.hpp"
#include "power.hpp"
#include "types.hpp"

namespace urbanscan {

class FlightComputer {
public:
    FlightComputer(IClock& clock, IPowerHal& power_hal, IAdcsHal& adcs_hal, IRadio& radio, IPayload& payload);

    void command(Command cmd);
    void tick();

    Mode mode() const { return telemetry_.mode; }
    const Telemetry& telemetry() const { return telemetry_; }
    uint16_t error_flags() const { return error_flags_; }

private:
    void enter(Mode mode);
    void update_power(double dt_s);
    void update_adcs(double dt_s);
    void service_payload();
    void send_telemetry();
    void raise(ErrorFlag flag);
    void clear(ErrorFlag flag);
    bool thermal_ok() const;
    bool power_ok() const;

    IClock& clock_;
    IPowerHal& power_hal_;
    IAdcsHal& adcs_hal_;
    IRadio& radio_;
    IPayload& payload_;

    PowerController power_{60.0};
    AdcsController adcs_;

    Telemetry telemetry_{};
    Command pending_command_ = Command::None;
    uint16_t error_flags_ = 0;

    uint32_t last_tick_ms_ = 0;
    uint32_t last_telemetry_ms_ = 0;
    uint32_t mode_since_ms_ = 0;
    uint32_t payload_frames_ = 0;
    uint32_t downlink_packets_ = 0;
    uint16_t next_frame_id_ = 1;
    bool payload_on_ = false;
};

}  // namespace urbanscan
