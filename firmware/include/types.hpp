#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace urbanscan {

enum class Mode : uint8_t {
    Boot = 0,
    Safe = 1,
    Nominal = 2,
    Payload = 3,
    Downlink = 4,
    Fault = 5,
};

const char* mode_name(Mode mode);

enum class Command : uint8_t {
    None = 0,
    StartCapture = 1,
    StartDownlink = 2,
    ResetFault = 3,
    SetSafe = 4,
};

enum ErrorFlag : uint16_t {
    ERR_NONE = 0,
    ERR_LOW_BATTERY = 1u << 0,
    ERR_OVERTEMP = 1u << 1,
    ERR_PAYLOAD = 1u << 2,
    ERR_RADIO = 1u << 3,
    ERR_ADCS = 1u << 4,
    ERR_WATCHDOG = 1u << 5,
};

struct Vec3 {
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;
};

struct Telemetry {
    uint32_t sequence = 0;
    uint32_t timestamp_ms = 0;
    Mode mode = Mode::Boot;
    double battery_v = 0.0;
    double soc_pct = 0.0;
    double solar_w = 0.0;
    double load_w = 0.0;
    double temperature_c = 0.0;
    Vec3 attitude_deg{};
    Vec3 rates_dps{};
    bool payload_on = false;
    uint32_t payload_frames = 0;
    uint32_t downlink_packets = 0;
    uint16_t error_flags = 0;

    // Wire format is explicit little-endian, 108 bytes.  It deliberately does
    // not depend on compiler struct padding.
    std::vector<uint8_t> serialize() const;
};

struct ImageChunk {
    uint16_t frame_id = 0;
    uint16_t chunk_index = 0;
    uint16_t chunk_count = 0;
    uint16_t width = 0;
    uint16_t height = 0;
    uint8_t format = 0;  // 0 = 8-bit PGM
    std::vector<uint8_t> data;

    // 13-byte header (<HHHHHBH) + data.
    std::vector<uint8_t> serialize() const;
};

}  // namespace urbanscan
