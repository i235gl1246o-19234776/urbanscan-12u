#pragma once

#include "frame.hpp"
#include "types.hpp"

namespace urbanscan {

class IClock {
public:
    virtual ~IClock() = default;
    virtual uint32_t now_ms() const = 0;
};

class IPowerHal {
public:
    virtual ~IPowerHal() = default;
    virtual double solar_power_w() const = 0;
    virtual double temperature_c() const = 0;
    virtual void set_payload_power(bool on) = 0;
};

class IAdcsHal {
public:
    virtual ~IAdcsHal() = default;
    virtual Vec3 attitude_deg() const = 0;
    virtual Vec3 rates_dps() const = 0;
    virtual void set_target(const Vec3& target_deg) = 0;
    virtual void tick(double dt_s) = 0;
};

class IRadio {
public:
    virtual ~IRadio() = default;
    virtual bool send(const Frame& frame) = 0;
    virtual bool ready() const = 0;
    virtual size_t pending() const = 0;
};

class IPayload {
public:
    virtual ~IPayload() = default;
    virtual bool start_capture(uint16_t frame_id) = 0;
    virtual bool next_chunk(ImageChunk& out) = 0;
    virtual bool busy() const = 0;
};

}  // namespace urbanscan
