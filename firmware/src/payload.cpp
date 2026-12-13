#include "payload.hpp"

#include <algorithm>
#include <cmath>

namespace urbanscan {

void PayloadController::render_image() {
    image_.assign(static_cast<std::size_t>(kWidth) * kHeight, 0);
    for (uint16_t y = 0; y < kHeight; ++y) {
        for (uint16_t x = 0; x < kWidth; ++x) {
            const uint8_t terrain = static_cast<uint8_t>((3u * x + 2u * y) % 180u);
            image_[static_cast<std::size_t>(y) * kWidth + x] = terrain;
        }
    }
    // Two synthetic "buildings" and a road, so the decoded image is visually
    // distinguishable from noise when opened as PGM.
    for (uint16_t y = 18; y < 46; ++y) {
        for (uint16_t x = 20; x < 44; ++x) {
            image_[static_cast<std::size_t>(y) * kWidth + x] = 240;
        }
    }
    for (uint16_t y = 12; y < 20; ++y) {
        for (uint16_t x = 46; x < 58; ++x) {
            image_[static_cast<std::size_t>(y) * kWidth + x] = 190;
        }
    }
    for (uint16_t y = 50; y < 54; ++y) {
        for (uint16_t x = 4; x < 60; ++x) {
            image_[static_cast<std::size_t>(y) * kWidth + x] = 80;
        }
    }
}

bool PayloadController::start_capture(uint16_t frame_id) {
    frame_id_ = frame_id;
    render_image();
    chunk_count_ = static_cast<uint16_t>((image_.size() + kChunkSize - 1) / kChunkSize);
    next_index_ = 0;
    offset_ = 0;
    busy_ = true;
    done_ = false;
    return !image_.empty();
}

bool PayloadController::next_chunk(ImageChunk& out) {
    if (!busy_ || offset_ >= image_.size()) {
        return false;
    }
    const std::size_t remaining = image_.size() - offset_;
    const std::size_t count = std::min(kChunkSize, remaining);

    out.frame_id = frame_id_;
    out.chunk_index = next_index_;
    out.chunk_count = chunk_count_;
    out.width = kWidth;
    out.height = kHeight;
    out.format = 0;
    out.data.assign(image_.begin() + static_cast<std::ptrdiff_t>(offset_),
                    image_.begin() + static_cast<std::ptrdiff_t>(offset_ + count));

    offset_ += count;
    ++next_index_;
    if (offset_ >= image_.size()) {
        busy_ = false;
        done_ = true;
    }
    return true;
}

}  // namespace urbanscan
