#include "frame.hpp"

#include <vector>

#include "crc16.hpp"

namespace urbanscan {
namespace {

void put_u16(std::vector<uint8_t>& out, uint16_t value) {
    out.push_back(static_cast<uint8_t>(value & 0xFF));
    out.push_back(static_cast<uint8_t>((value >> 8) & 0xFF));
}

void put_u32(std::vector<uint8_t>& out, uint32_t value) {
    for (int i = 0; i < 4; ++i) {
        out.push_back(static_cast<uint8_t>((value >> (8 * i)) & 0xFF));
    }
}

}  // namespace

std::vector<uint8_t> encode_frame(const Frame& frame) {
    std::vector<uint8_t> body;
    body.reserve(12 + frame.payload.size());
    body.push_back(frame.version);
    body.push_back(static_cast<uint8_t>(frame.type));
    put_u16(body, frame.sequence);
    put_u32(body, frame.timestamp_ms);
    put_u16(body, static_cast<uint16_t>(frame.payload.size()));
    body.insert(body.end(), frame.payload.begin(), frame.payload.end());

    const uint16_t crc = crc16_ccitt(body.data(), body.size());

    std::vector<uint8_t> out;
    out.reserve(2 + body.size() + 2);
    out.push_back(0xAA);
    out.push_back(0x55);
    out.insert(out.end(), body.begin(), body.end());
    put_u16(out, crc);
    return out;
}

}  // namespace urbanscan
