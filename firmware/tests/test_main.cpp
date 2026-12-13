#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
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

void write_pgm_file(const std::string& path, const std::string& header,
                    const std::vector<uint8_t>& pixels) {
    std::ofstream out(path, std::ios::binary);
    out << header;
    out.write(reinterpret_cast<const char*>(pixels.data()),
              static_cast<std::streamsize>(pixels.size()));
}

void test_pgm_loader() {
    std::filesystem::create_directories("build");
    const std::string path = "build/test_frame.pgm";

    // Binary PGM with an LF header.
    write_pgm_file(path, "P5\n3 2\n255\n", {0, 50, 100, 150, 200, 255});
    urbanscan::PayloadController payload;
    CHECK(payload.load_pgm(path));
    CHECK(payload.width() == 3);
    CHECK(payload.height() == 2);
    CHECK(payload.image().size() == 6);
    CHECK(payload.image()[5] == 255);
    CHECK(payload.start_capture(9));

    urbanscan::ImageChunk chunk;
    CHECK(payload.next_chunk(chunk));
    CHECK(chunk.frame_id == 9);
    CHECK(chunk.width == 3);
    CHECK(chunk.height == 2);
    CHECK(chunk.data.size() == 6);
    CHECK(!payload.next_chunk(chunk));

    // The whitespace after maxval belongs to the header: a first pixel equal
    // to '\n' (10) must survive, otherwise the image shifts by one byte.
    write_pgm_file(path, "P5\n2 1\n255\n", {10, 7});
    CHECK(payload.load_pgm(path));
    CHECK(payload.image()[0] == 10);
    CHECK(payload.image()[1] == 7);

    // CRLF header: both '\r' and '\n' are header separators.
    write_pgm_file(path, "P5\r\n2 1\r\n255\r\n", {1, 2});
    CHECK(payload.load_pgm(path));
    CHECK(payload.image()[0] == 1);
    CHECK(payload.image()[1] == 2);

    // Wrong magic and truncated payloads are rejected.
    write_pgm_file(path, "P6\n2 1\n255\n", {1, 2});
    CHECK(!payload.load_pgm(path));
    write_pgm_file(path, "P5\n4 4\n255\n", {1, 2, 3});
    CHECK(!payload.load_pgm(path));

    CHECK(!payload.load_pgm("build/does_not_exist.pgm"));
    std::filesystem::remove(path);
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
    test_pgm_loader();
    test_flight_computer();

    if (failures == 0) {
        std::cout << "All firmware tests passed.\n";
        return 0;
    }
    std::cerr << failures << " firmware test(s) failed.\n";
    return 1;
}
