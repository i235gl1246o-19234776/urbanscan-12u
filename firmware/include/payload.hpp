#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "hal.hpp"
#include "types.hpp"

namespace urbanscan {

// Deterministic synthetic payload used by the host simulator. By default it
// produces a 64x64 8-bit PGM image, chunked into 96-byte packets so the ground
// station can demonstrate reassembly and CRC checking end to end. A test PGM
// frame of any size (up to the uint16 chunk limit) can replace it via
// load_pgm().
class PayloadController : public IPayload {
public:
    static constexpr uint16_t kWidth = 64;
    static constexpr uint16_t kHeight = 64;
    static constexpr std::size_t kChunkSize = 96;

    bool start_capture(uint16_t frame_id) override;
    bool next_chunk(ImageChunk& out) override;
    bool busy() const override { return busy_; }
    bool done() const { return done_; }
    bool load_pgm(const std::string& path);
    uint16_t frame_id() const { return frame_id_; }
    uint16_t width() const { return width_; }
    uint16_t height() const { return height_; }
    const std::vector<uint8_t>& image() const { return image_; }

private:
    void render_image();

    bool busy_ = false;
    bool done_ = false;
    bool loaded_ = false;
    uint16_t frame_id_ = 0;
    uint16_t width_ = kWidth;
    uint16_t height_ = kHeight;
    uint16_t chunk_count_ = 0;
    uint16_t next_index_ = 0;
    std::size_t offset_ = 0;
    std::vector<uint8_t> image_;
};

}  // namespace urbanscan
