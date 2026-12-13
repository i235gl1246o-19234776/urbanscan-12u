#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

#include "flight_computer.hpp"
#include "frame.hpp"
#include "hal.hpp"
#include "payload.hpp"
#include "types.hpp"

namespace {

constexpr double kPi = 3.14159265358979323846;

class SimClock : public urbanscan::IClock {
public:
    uint32_t now_ms() const override { return time_ms_; }
    void advance(uint32_t delta_ms) { time_ms_ += delta_ms; }

private:
    uint32_t time_ms_ = 0;
};

class SimPowerHal : public urbanscan::IPowerHal {
public:
    explicit SimPowerHal(const SimClock& clock) : clock_(clock) {}

    double solar_power_w() const override {
        const double phase = std::fmod(static_cast<double>(clock_.now_ms()) / 1000.0, 5700.0) / 5700.0;
        const double sun = std::max(0.0, std::sin(2.0 * kPi * phase));
        return 50.0 * sun;
    }

    double temperature_c() const override {
        if (fault_) {
            return 85.0;
        }
        return 20.0 + 5.0 * std::sin(2.0 * kPi * static_cast<double>(clock_.now_ms()) / 5700000.0);
    }

    void set_payload_power(bool on) override { payload_on_ = on; }
    void set_fault(bool fault) { fault_ = fault; }
    bool payload_on() const { return payload_on_; }

private:
    const SimClock& clock_;
    bool payload_on_ = false;
    bool fault_ = false;
};

class SimAdcsHal : public urbanscan::IAdcsHal {
public:
    urbanscan::Vec3 attitude_deg() const override { return attitude_; }
    urbanscan::Vec3 rates_dps() const override { return rates_; }
    void set_target(const urbanscan::Vec3& target_deg) override { target_ = target_deg; }

    void tick(double dt_s) override {
        const double ax = target_.x - attitude_.x;
        const double ay = target_.y - attitude_.y;
        const double az = target_.z - attitude_.z;
        rates_.x += (0.8 * ax - 0.9 * rates_.x) * dt_s;
        rates_.y += (0.8 * ay - 0.9 * rates_.y) * dt_s;
        rates_.z += (0.8 * az - 0.9 * rates_.z) * dt_s;
        attitude_.x += rates_.x * dt_s;
        attitude_.y += rates_.y * dt_s;
        attitude_.z += rates_.z * dt_s;
    }

private:
    urbanscan::Vec3 attitude_{12.0, -7.0, 4.0};
    urbanscan::Vec3 rates_{0.0, 0.0, 0.0};
    urbanscan::Vec3 target_{0.0, 0.0, 0.0};
};

class MemoryRadio : public urbanscan::IRadio {
public:
    bool send(const urbanscan::Frame& frame) override {
        const auto bytes = urbanscan::encode_frame(frame);
        bytes_.insert(bytes_.end(), bytes.begin(), bytes.end());
        ++frames_;
        if (frame.type == urbanscan::FrameType::Telemetry) {
            ++telemetry_frames_;
        } else if (frame.type == urbanscan::FrameType::Image) {
            ++image_frames_;
        }
        return true;
    }

    bool ready() const override { return true; }
    std::size_t pending() const override { return 0; }

    const std::vector<uint8_t>& bytes() const { return bytes_; }
    std::size_t frames() const { return frames_; }
    std::size_t telemetry_frames() const { return telemetry_frames_; }
    std::size_t image_frames() const { return image_frames_; }

private:
    std::vector<uint8_t> bytes_;
    std::size_t frames_ = 0;
    std::size_t telemetry_frames_ = 0;
    std::size_t image_frames_ = 0;
};

void write_pgm(const std::string& path, const std::vector<uint8_t>& image) {
    std::ofstream out(path, std::ios::binary);
    out << "P5\n64 64\n255\n";
    out.write(reinterpret_cast<const char*>(image.data()), static_cast<std::streamsize>(image.size()));
}

}  // namespace

int main() {
    using namespace urbanscan;

    SimClock clock;
    SimPowerHal power_hal(clock);
    SimAdcsHal adcs_hal;
    MemoryRadio radio;
    PayloadController payload;
    FlightComputer flight_computer(clock, power_hal, adcs_hal, radio, payload);

    std::ofstream telemetry_csv("build/telemetry.csv");
    telemetry_csv << "time_s,mode,battery_v,soc_pct,solar_w,load_w,temp_c,"
                     "att_x,att_y,att_z,rate_x,rate_y,rate_z,payload_on,"
                     "payload_frames,downlink_packets,error_flags\n";

    constexpr int kDurationS = 6000;
    for (int t = 1; t <= kDurationS; ++t) {
        clock.advance(1000);

        if (t == 20) {
            flight_computer.command(Command::StartCapture);
        } else if (t == 80) {
            flight_computer.command(Command::SetSafe);
        } else if (t == 100) {
            flight_computer.command(Command::StartCapture);
        } else if (t == 600) {
            power_hal.set_fault(true);  // over-temperature fault injection
        } else if (t == 700) {
            power_hal.set_fault(false);
            flight_computer.command(Command::ResetFault);
        } else if (t == 720) {
            flight_computer.command(Command::StartCapture);
        } else if (t == 1200) {
            flight_computer.command(Command::SetSafe);
        }

        flight_computer.tick();

        if (t % 10 == 0) {
            const auto& tm = flight_computer.telemetry();
            telemetry_csv << t << ',' << mode_name(tm.mode) << ',' << std::fixed << std::setprecision(3)
                          << tm.battery_v << ',' << tm.soc_pct << ',' << tm.solar_w << ',' << tm.load_w
                          << ',' << tm.temperature_c << ',' << tm.attitude_deg.x << ',' << tm.attitude_deg.y
                          << ',' << tm.attitude_deg.z << ',' << tm.rates_dps.x << ',' << tm.rates_dps.y << ','
                          << tm.rates_dps.z << ',' << (tm.payload_on ? 1 : 0) << ',' << tm.payload_frames << ','
                          << tm.downlink_packets << ',' << tm.error_flags << '\n';
        }
    }

    std::ofstream radio_out("build/radio.bin", std::ios::binary);
    const auto& bytes = radio.bytes();
    radio_out.write(reinterpret_cast<const char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()));

    // The last captured image is the one to compare on the ground.
    write_pgm("build/source_image.pgm", payload.image());

    const auto& tm = flight_computer.telemetry();
    std::ofstream summary("build/summary.json");
    summary << "{\n"
            << "  \"duration_s\": " << kDurationS << ",\n"
            << "  \"radio_frames\": " << radio.frames() << ",\n"
            << "  \"telemetry_frames\": " << radio.telemetry_frames() << ",\n"
            << "  \"image_frames\": " << radio.image_frames() << ",\n"
            << "  \"radio_bytes\": " << bytes.size() << ",\n"
            << "  \"final_mode\": \"" << mode_name(tm.mode) << "\",\n"
            << "  \"final_soc_pct\": " << tm.soc_pct << ",\n"
            << "  \"final_battery_v\": " << tm.battery_v << ",\n"
            << "  \"final_temperature_c\": " << tm.temperature_c << "\n"
            << "}\n";

    std::cout << "Urbanscan-12U firmware simulation complete\n"
              << "  duration:        " << kDurationS << " s\n"
              << "  radio frames:    " << radio.frames() << "\n"
              << "  telemetry:       " << radio.telemetry_frames() << "\n"
              << "  image packets:   " << radio.image_frames() << "\n"
              << "  radio bytes:     " << bytes.size() << "\n"
              << "  final mode:      " << mode_name(tm.mode) << "\n"
              << "  final SOC:       " << tm.soc_pct << " %\n"
              << "  output:          build/telemetry.csv, build/radio.bin, build/source_image.pgm\n";
    return 0;
}
