#pragma once

#include "types.hpp"

namespace urbanscan {

class AdcsController {
public:
    void set_target(const Vec3& target_deg);
    void update(double dt_s, const Vec3& attitude_deg, const Vec3& rates_dps);
    bool settled() const { return settled_; }
    Vec3 torque() const { return torque_; }

private:
    Vec3 target_deg_{};
    Vec3 torque_{};
    bool settled_ = false;
};

}  // namespace urbanscan
