#include "payload.hpp"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <string>

namespace urbanscan {
namespace {

bool read_token(std::ifstream& in, std::string& token, char& delimiter) {
    token.clear();
    delimiter = '\0';
    char c = 0;
    while (in.get(c)) {
        if (std::isspace(static_cast<unsigned char>(c))) {
            continue;
        }
        if (c == '#') {
            std::string ignored;
            std::getline(in, ignored);
            continue;
        }
        token.push_back(c);
        while (in.get(c)) {
            if (std::isspace(static_cast<unsigned char>(c))) {
                delimiter = c;
                break;
            }
            token.push_back(c);
        }
        return true;
    }
    return false;
}

void fill_rect(std::vector<uint8_t>& image, uint16_t width, uint16_t height,
               uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1, uint8_t value) {
    const uint16_t right = std::min(x1, width);
    const uint16_t bottom = std::min(y1, height);
    for (uint16_t y = std::min(y0, bottom); y < bottom; ++y) {
        for (uint16_t x = std::min(x0, right); x < right; ++x) {
            image[static_cast<std::size_t>(y) * width + x] = value;
        }
    }
}

}  // namespace

void PayloadController::render_image() {
    image_.assign(static_cast<std::size_t>(width_) * height_, 0);
    for (uint16_t y = 0; y < height_; ++y) {
        for (uint16_t x = 0; x < width_; ++x) {
            const uint8_t terrain = static_cast<uint8_t>((3u * x + 2u * y) % 180u);
            image_[static_cast<std::size_t>(y) * width_ + x] = terrain;
        }
    }
    // Two synthetic "buildings" and a road, so the decoded image is visually
    // distinguishable from noise when opened as PGM. Coordinates are clipped:
    // the same routine is used for any synthetic frame size.
    fill_rect(image_, width_, height_, 20, 18, 44, 46, 240);
    fill_rect(image_, width_, height_, 46, 12, 58, 20, 190);
    fill_rect(image_, width_, height_, 4, 50, 60, 54, 80);
}

bool PayloadController::load_pgm(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        return false;
    }

    std::string magic;
    std::string width_token;
    std::string height_token;
    std::string maxval_token;
    char delimiter = '\0';
    if (!read_token(in, magic, delimiter) || magic != "P5" ||
        !read_token(in, width_token, delimiter) ||
        !read_token(in, height_token, delimiter) ||
        !read_token(in, maxval_token, delimiter)) {
        return false;
    }

    int width = 0;
    int height = 0;
    int maxval = 0;
    try {
        width = std::stoi(width_token);
        height = std::stoi(height_token);
        maxval = std::stoi(maxval_token);
    } catch (...) {
        return false;
    }
    if (width <= 0 || height <= 0 || width > 4096 || height > 4096 || maxval != 255) {
        return false;
    }

    const std::size_t size = static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
    // chunk_count is a uint16_t on the wire.
    constexpr std::size_t kMaxChunks = 0xFFFF;
    if (size > kMaxChunks * kChunkSize) {
        return false;
    }

    // read_token already consumed the whitespace after maxval. In a CRLF file
    // that was '\r' and the '\n' must be skipped, but in an LF file a first
    // pixel equal to 10 must not be eaten.
    if (delimiter == '\r' && in.peek() == '\n') {
        in.get();
    }

    std::vector<uint8_t> pixels(size);
    in.read(reinterpret_cast<char*>(pixels.data()), static_cast<std::streamsize>(size));
    if (in.gcount() != static_cast<std::streamsize>(size)) {
        return false;
    }

    image_ = std::move(pixels);
    width_ = static_cast<uint16_t>(width);
    height_ = static_cast<uint16_t>(height);
    loaded_ = true;
    return true;
}

bool PayloadController::start_capture(uint16_t frame_id) {
    frame_id_ = frame_id;
    if (!loaded_) {
        render_image();
    }
    if (image_.empty()) {
        return false;
    }
    chunk_count_ = static_cast<uint16_t>((image_.size() + kChunkSize - 1) / kChunkSize);
    next_index_ = 0;
    offset_ = 0;
    busy_ = true;
    done_ = false;
    return true;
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
    out.width = width_;
    out.height = height_;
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
