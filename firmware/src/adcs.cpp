#include "adcs.hpp"

#include <algorithm>
#include <cmath>

namespace urbanscan {
namespace {

double clamp(double value, double low, double high) {
    return std::max(low, std::min(high, value));
}

double norm(const Vec3& v) {
    return std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
}

}  // namespace

void AdcsController::set_target(const Vec3& target_deg) {
    target_deg_ = target_deg;
}

void AdcsController::update(double dt_s, const Vec3& attitude_deg, const Vec3& rates_dps) {
    (void)dt_s;
    const Vec3 error{
        target_deg_.x - attitude_deg.x,
        target_deg_.y - attitude_deg.y,
        target_deg_.z - attitude_deg.z,
    };
    // PD law, deliberately simple.  The host simulator closes the loop through
    // IAdcsHal; on flight hardware this torque command would go to the magnetorquers.
    torque_.x = clamp(0.020 * error.x - 0.100 * rates_dps.x, -0.05, 0.05);
    torque_.y = clamp(0.020 * error.y - 0.100 * rates_dps.y, -0.05, 0.05);
    torque_.z = clamp(0.020 * error.z - 0.100 * rates_dps.z, -0.05, 0.05);
    settled_ = norm(error) < 0.10 && norm(rates_dps) < 0.02;
}

}  // namespace urbanscan
