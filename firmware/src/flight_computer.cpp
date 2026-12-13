#include "flight_computer.hpp"

#include <algorithm>
#include <cmath>

namespace urbanscan {
namespace {

double norm(const Vec3& v) {
    return std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
}

}  // namespace

FlightComputer::FlightComputer(IClock& clock, IPowerHal& power_hal, IAdcsHal& adcs_hal,
                               IRadio& radio, IPayload& payload)
    : clock_(clock), power_hal_(power_hal), adcs_hal_(adcs_hal), radio_(radio), payload_(payload) {
    telemetry_.timestamp_ms = clock_.now_ms();
    telemetry_.mode = Mode::Boot;
    mode_since_ms_ = clock_.now_ms();
    last_tick_ms_ = clock_.now_ms();
    last_telemetry_ms_ = clock_.now_ms() - 5000;
}

void FlightComputer::command(Command cmd) {
    pending_command_ = cmd;
}

void FlightComputer::enter(Mode mode) {
    if (telemetry_.mode == mode) {
        return;
    }
    telemetry_.mode = mode;
    mode_since_ms_ = clock_.now_ms();

    if (mode == Mode::Payload) {
        payload_on_ = true;
        power_hal_.set_payload_power(true);
        payload_frames_ = 0;
        if (!payload_.start_capture(next_frame_id_++)) {
            raise(ERR_PAYLOAD);
            payload_on_ = false;
            power_hal_.set_payload_power(false);
            telemetry_.mode = Mode::Fault;
            mode_since_ms_ = clock_.now_ms();
        }
    } else {
        payload_on_ = false;
        power_hal_.set_payload_power(false);
    }
}

void FlightComputer::raise(ErrorFlag flag) {
    error_flags_ = static_cast<uint16_t>(error_flags_ | flag);
}

void FlightComputer::clear(ErrorFlag flag) {
    error_flags_ = static_cast<uint16_t>(error_flags_ & ~flag);
}

bool FlightComputer::thermal_ok() const {
    return (error_flags_ & ERR_OVERTEMP) == 0;
}

bool FlightComputer::power_ok() const {
    return (error_flags_ & ERR_LOW_BATTERY) == 0;
}

void FlightComputer::update_power(double dt_s) {
    const double load_w = payload_on_ ? 34.0 : 12.0;
    power_.update(dt_s, power_hal_.solar_power_w(), load_w);

    if (power_.low_battery()) {
        raise(ERR_LOW_BATTERY);
    } else {
        clear(ERR_LOW_BATTERY);
    }

    const double temperature = power_hal_.temperature_c();
    if (temperature > 70.0 || temperature < -20.0) {
        raise(ERR_OVERTEMP);
    } else {
        clear(ERR_OVERTEMP);
    }
}

void FlightComputer::update_adcs(double dt_s) {
    Vec3 target{0.0, 0.0, 0.0};
    if (telemetry_.mode == Mode::Downlink) {
        target = Vec3{25.0, 0.0, 0.0};
    }
    adcs_hal_.set_target(target);
    adcs_.update(dt_s, adcs_hal_.attitude_deg(), adcs_hal_.rates_dps());
    adcs_hal_.tick(dt_s);

    if (norm(adcs_hal_.rates_dps()) > 5.0) {
        raise(ERR_ADCS);
    } else {
        clear(ERR_ADCS);
    }
}

void FlightComputer::service_payload() {
    constexpr int kChunksPerTick = 4;
    for (int i = 0; i < kChunksPerTick && payload_.busy(); ++i) {
        ImageChunk chunk;
        if (!payload_.next_chunk(chunk)) {
            return;
        }

        Frame frame;
        frame.type = FrameType::Image;
        frame.sequence = static_cast<uint16_t>(downlink_packets_ & 0xFFFF);
        frame.timestamp_ms = clock_.now_ms();
        frame.payload = chunk.serialize();

        if (!radio_.send(frame)) {
            raise(ERR_RADIO);
            enter(Mode::Fault);
            return;
        }
        ++downlink_packets_;
        ++payload_frames_;
    }
}

void FlightComputer::send_telemetry() {
    ++telemetry_.sequence;
    telemetry_.timestamp_ms = clock_.now_ms();
    telemetry_.battery_v = power_.voltage();
    telemetry_.soc_pct = power_.soc_pct();
    telemetry_.solar_w = power_.solar_w();
    telemetry_.load_w = power_.load_w();
    telemetry_.temperature_c = power_hal_.temperature_c();
    telemetry_.attitude_deg = adcs_hal_.attitude_deg();
    telemetry_.rates_dps = adcs_hal_.rates_dps();
    telemetry_.payload_on = payload_on_;
    telemetry_.payload_frames = payload_frames_;
    telemetry_.downlink_packets = downlink_packets_;
    telemetry_.error_flags = error_flags_;

    Frame frame;
    frame.type = FrameType::Telemetry;
    frame.sequence = static_cast<uint16_t>(telemetry_.sequence & 0xFFFF);
    frame.timestamp_ms = telemetry_.timestamp_ms;
    frame.payload = telemetry_.serialize();

    if (!radio_.send(frame)) {
        raise(ERR_RADIO);
    }
    last_telemetry_ms_ = clock_.now_ms();
}

void FlightComputer::tick() {
    const uint32_t now = clock_.now_ms();
    if (now < last_tick_ms_) {
        last_tick_ms_ = now;
        return;
    }
    double dt_s = static_cast<double>(now - last_tick_ms_) / 1000.0;
    last_tick_ms_ = now;
    if (dt_s <= 0.0) {
        return;
    }
    dt_s = std::min(dt_s, 10.0);

    update_power(dt_s);
    update_adcs(dt_s);

    if ((error_flags_ & (ERR_LOW_BATTERY | ERR_OVERTEMP)) != 0 && telemetry_.mode != Mode::Fault) {
        enter(Mode::Fault);
    }

    switch (telemetry_.mode) {
        case Mode::Boot:
            if (now - mode_since_ms_ >= 5000) {
                enter(Mode::Safe);
            }
            break;
        case Mode::Safe:
            if (power_ok() && thermal_ok() && now - mode_since_ms_ >= 10000) {
                enter(Mode::Nominal);
            }
            break;
        case Mode::Nominal:
            if (pending_command_ == Command::SetSafe) {
                enter(Mode::Safe);
            } else if (pending_command_ == Command::StartCapture) {
                if (power_.payload_allowed() && thermal_ok()) {
                    enter(Mode::Payload);
                } else {
                    raise(ERR_LOW_BATTERY);
                }
            } else if (pending_command_ == Command::StartDownlink) {
                enter(Mode::Downlink);
            }
            break;
        case Mode::Payload:
            if (pending_command_ == Command::SetSafe) {
                enter(Mode::Safe);
                break;
            }
            service_payload();
            if (telemetry_.mode == Mode::Payload && !payload_.busy()) {
                enter(Mode::Downlink);
            }
            break;
        case Mode::Downlink:
            if (pending_command_ == Command::SetSafe) {
                enter(Mode::Safe);
            } else if (pending_command_ == Command::StartCapture) {
                if (power_.payload_allowed() && thermal_ok()) {
                    enter(Mode::Payload);
                } else {
                    raise(ERR_LOW_BATTERY);
                }
            } else if (now - mode_since_ms_ >= 5000) {
                enter(Mode::Nominal);
            }
            break;
        case Mode::Fault:
            if (pending_command_ == Command::ResetFault && power_ok() && thermal_ok()) {
                clear(ERR_LOW_BATTERY);
                clear(ERR_OVERTEMP);
                clear(ERR_PAYLOAD);
                clear(ERR_RADIO);
                clear(ERR_ADCS);
                enter(Mode::Safe);
            }
            break;
    }

    if (now - last_telemetry_ms_ >= 5000) {
        send_telemetry();
    }

    pending_command_ = Command::None;
}

}  // namespace urbanscan
