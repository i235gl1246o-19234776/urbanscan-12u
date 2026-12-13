#include "types.hpp"

#include <cstring>

namespace urbanscan {
namespace {

void put_u8(std::vector<uint8_t>& out, uint8_t value) {
    out.push_back(value);
}

void put_u16(std::vector<uint8_t>& out, uint16_t value) {
    out.push_back(static_cast<uint8_t>(value & 0xFF));
    out.push_back(static_cast<uint8_t>((value >> 8) & 0xFF));
}

void put_u32(std::vector<uint8_t>& out, uint32_t value) {
    for (int i = 0; i < 4; ++i) {
        out.push_back(static_cast<uint8_t>((value >> (8 * i)) & 0xFF));
    }
}

void put_double(std::vector<uint8_t>& out, double value) {
    uint64_t bits = 0;
    static_assert(sizeof(bits) == sizeof(value), "double must be 64-bit");
    std::memcpy(&bits, &value, sizeof(bits));
    for (int i = 0; i < 8; ++i) {
        out.push_back(static_cast<uint8_t>((bits >> (8 * i)) & 0xFF));
    }
}

}  // namespace

const char* mode_name(Mode mode) {
    switch (mode) {
        case Mode::Boot: return "BOOT";
        case Mode::Safe: return "SAFE";
        case Mode::Nominal: return "NOMINAL";
        case Mode::Payload: return "PAYLOAD";
        case Mode::Downlink: return "DOWNLINK";
        case Mode::Fault: return "FAULT";
    }
    return "UNKNOWN";
}

std::vector<uint8_t> Telemetry::serialize() const {
    std::vector<uint8_t> out;
    out.reserve(108);
    put_u32(out, sequence);
    put_u32(out, timestamp_ms);
    put_u8(out, static_cast<uint8_t>(mode));
    put_double(out, battery_v);
    put_double(out, soc_pct);
    put_double(out, solar_w);
    put_double(out, load_w);
    put_double(out, temperature_c);
    put_double(out, attitude_deg.x);
    put_double(out, attitude_deg.y);
    put_double(out, attitude_deg.z);
    put_double(out, rates_dps.x);
    put_double(out, rates_dps.y);
    put_double(out, rates_dps.z);
    put_u8(out, payload_on ? 1 : 0);
    put_u32(out, payload_frames);
    put_u32(out, downlink_packets);
    put_u16(out, error_flags);
    return out;
}

std::vector<uint8_t> ImageChunk::serialize() const {
    std::vector<uint8_t> out;
    out.reserve(13 + data.size());
    put_u16(out, frame_id);
    put_u16(out, chunk_index);
    put_u16(out, chunk_count);
    put_u16(out, width);
    put_u16(out, height);
    put_u8(out, format);
    put_u16(out, static_cast<uint16_t>(data.size()));
    out.insert(out.end(), data.begin(), data.end());
    return out;
}

}  // namespace urbanscan
