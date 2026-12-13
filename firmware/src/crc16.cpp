#include "crc16.hpp"

namespace urbanscan {

uint16_t crc16_ccitt(const uint8_t* data, std::size_t length, uint16_t initial) {
    uint16_t crc = initial;
    for (std::size_t i = 0; i < length; ++i) {
        crc ^= static_cast<uint16_t>(data[i]) << 8;
        for (int bit = 0; bit < 8; ++bit) {
            if (crc & 0x8000) {
                crc = static_cast<uint16_t>((crc << 1) ^ 0x1021);
            } else {
                crc = static_cast<uint16_t>(crc << 1);
            }
        }
    }
    return crc;
}

}  // namespace urbanscan
