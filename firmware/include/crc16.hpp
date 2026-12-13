#pragma once

#include <cstddef>
#include <cstdint>

namespace urbanscan {

// CRC-16/CCITT-FALSE: poly=0x1021, init=0xFFFF, no reflection, xorout=0.
uint16_t crc16_ccitt(const uint8_t* data, std::size_t length, uint16_t initial = 0xFFFF);

}  // namespace urbanscan
