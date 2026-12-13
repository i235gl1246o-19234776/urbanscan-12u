#pragma once

#include <cstdint>
#include <vector>

#include "types.hpp"

namespace urbanscan {

enum class FrameType : uint8_t {
    Telemetry = 1,
    Image = 2,
    Log = 3,
};

struct Frame {
    uint8_t version = 1;
    FrameType type = FrameType::Telemetry;
    uint16_t sequence = 0;
    uint32_t timestamp_ms = 0;
    std::vector<uint8_t> payload;
};

// Wire format:
//   AA 55 | version u8 | type u8 | sequence u16 | timestamp u32 |
//   payload_len u16 | payload | crc16 u16
// CRC covers version..payload (not the sync bytes).
std::vector<uint8_t> encode_frame(const Frame& frame);

}  // namespace urbanscan
