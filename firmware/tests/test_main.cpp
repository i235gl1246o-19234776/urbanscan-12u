#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "crc16.hpp"
#include "flight_computer.hpp"
#include "frame.hpp"
#include "payload.hpp"
#include "power.hpp"
#include "types.hpp"

namespace {

int failures = 0;

#define CHECK(condition)                                                                 \
    do {                                                                                 \
        if (!(condition)) {                                                              \
            std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << "  " #condition "\n"; \
            ++failures;                                                                  \
        }                                                                                \
    } while (false)

class MockClock : public urbanscan::IClock {
public:
    uint32_t now_ms() const override { return time_ms_; }
    void advance(uint32_t delta_ms) { time_ms_ += delta_ms; }

private:
    uint32_t time_ms_ = 0;
};

class MockPowerHal : public urbanscan::IPowerHal {
public:
    double solar_power_w() const override { return solar_w; }
    double temperature_c() const override { return temp_c; }
    void set_payload_power(bool on) override { payload_on = on; }

    double solar_w = 50.0;
    double temp_c = 20.0;
    bool payload_on = false;
};

class MockAdcsHal : public urbanscan::IAdcsHal {
public:
    urbanscan::Vec3 attitude_deg() const override { return attitude; }
    urbanscan::Vec3 rates_dps() const override { return rates; }
    void set_target(const urbanscan::Vec3& target_deg) override { target = target_deg; }
    void tick(double dt_s) override { (void)dt_s; }

    urbanscan::Vec3 attitude{};
    urbanscan::Vec3 rates{};
    urbanscan::Vec3 target{};
};

class MockRadio : public urbanscan::IRadio {
public:
    bool send(const urbanscan::Frame& frame) override {
        ++frames;
        if (frame.type == urbanscan::FrameType::Telemetry) {
            ++telemetry;
        } else if (frame.type == urbanscan::FrameType::Image) {
            ++images;
        }
        return true;
    }
    bool ready() const override { return true; }
    std::size_t pending() const override { return 0; }

    int frames = 0;
    int telemetry = 0;
    int images = 0;
};

void test_crc16() {
    const std::string text = "123456789";
    const uint16_t crc = urbanscan::crc16_ccitt(
        reinterpret_cast<const uint8_t*>(text.data()), text.size());
    CHECK(crc == 0x29B1);
}

void test_frame() {
    urbanscan::Frame frame;
    frame.type = urbanscan::FrameType::Telemetry;
    frame.sequence = 0x1234;
    frame.timestamp_ms = 0x01020304;
    frame.payload = {0x10, 0x20, 0x30};

    const auto bytes = urbanscan::encode_frame(frame);
    CHECK(bytes.size() == 17);
    CHECK(bytes[0] == 0xAA);
    CHECK(bytes[1] == 0x55);
    CHECK(bytes[2] == 1);
    CHECK(bytes[3] == static_cast<uint8_t>(urbanscan::FrameType::Telemetry));
    CHECK(bytes[4] == 0x34);
    CHECK(bytes[5] == 0x12);
    CHECK(bytes[6] == 0x04);
    CHECK(bytes[7] == 0x03);
    CHECK(bytes[8] == 0x02);
    CHECK(bytes[9] == 0x01);
    CHECK(bytes[10] == 0x03);
    CHECK(bytes[11] == 0x00);
    CHECK(bytes[12] == 0x10);
    CHECK(bytes[13] == 0x20);
    CHECK(bytes[14] == 0x30);

    const uint16_t crc = urbanscan::crc16_ccitt(bytes.data() + 2, bytes.size() - 4);
    CHECK(bytes[15] == static_cast<uint8_t>(crc & 0xFF));
    CHECK(bytes[16] == static_cast<uint8_t>((crc >> 8) & 0xFF));
}

void test_power() {
    urbanscan::PowerController power(60.0);
    CHECK(power.soc_pct() == 100.0);
    CHECK(power.payload_allowed());

    power.update(3600.0, 0.0, 60.0);
    CHECK(power.soc_pct() < 1.0);
    CHECK(power.low_battery());
    CHECK(!power.payload_allowed());

    power.update(3600.0, 60.0, 0.0);
    CHECK(power.soc_pct() > 99.0);
    CHECK(!power.low_battery());
}

void test_payload() {
    urbanscan::PayloadController payload;
    CHECK(payload.start_capture(7));
    CHECK(payload.busy());

    int chunks = 0;
    std::size_t bytes = 0;
    urbanscan::ImageChunk chunk;
    while (payload.next_chunk(chunk)) {
        ++chunks;
        bytes += chunk.data.size();
        CHECK(chunk.frame_id == 7);
        CHECK(chunk.width == 64);
        CHECK(chunk.height == 64);
    }
    CHECK(chunks == 43);
    CHECK(bytes == 64 * 64);
    CHECK(payload.done());
    CHECK(!payload.busy());
    CHECK(payload.image().size() == 64 * 64);
}

void test_flight_computer() {
    MockClock clock;
    MockPowerHal power;
    MockAdcsHal adcs;
    MockRadio radio;
    urbanscan::PayloadController payload;
    urbanscan::FlightComputer fc(clock, power, adcs, radio, payload);

    for (int i = 0; i < 5; ++i) {
        clock.advance(1000);
        fc.tick();
    }
    CHECK(fc.mode() == urbanscan::Mode::Safe);

    for (int i = 0; i < 11; ++i) {
        clock.advance(1000);
        fc.tick();
    }
    CHECK(fc.mode() == urbanscan::Mode::Nominal);

    fc.command(urbanscan::Command::StartCapture);
    clock.advance(1000);
    fc.tick();
    CHECK(fc.mode() == urbanscan::Mode::Payload);

    for (int i = 0; i < 60; ++i) {
        clock.advance(1000);
        fc.tick();
    }
    CHECK(radio.images == 43);
    CHECK(radio.telemetry > 0);
    CHECK(fc.mode() == urbanscan::Mode::Nominal || fc.mode() == urbanscan::Mode::Downlink);

    power.temp_c = 85.0;
    clock.advance(1000);
    fc.tick();
    CHECK(fc.mode() == urbanscan::Mode::Fault);

    power.temp_c = 20.0;
    fc.command(urbanscan::Command::ResetFault);
    clock.advance(1000);
    fc.tick();
    CHECK(fc.mode() == urbanscan::Mode::Safe);
}

}  // namespace

int main() {
    test_crc16();
    test_frame();
    test_power();
    test_payload();
    test_flight_computer();

    if (failures == 0) {
        std::cout << "All firmware tests passed.\n";
        return 0;
    }
    std::cerr << failures << " firmware test(s) failed.\n";
    return 1;
}
