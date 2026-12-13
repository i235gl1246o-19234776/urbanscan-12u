#include "power.hpp"

#include <algorithm>

namespace urbanscan {

PowerController::PowerController(double capacity_wh)
    : capacity_wh_(capacity_wh), energy_wh_(capacity_wh) {}

void PowerController::update(double dt_s, double solar_w, double load_w) {
    solar_w_ = solar_w;
    load_w_ = load_w;
    const double delta_wh = (solar_w - load_w) * (dt_s / 3600.0);
    energy_wh_ = std::clamp(energy_wh_ + delta_wh, 0.0, capacity_wh_);
    soc_pct_ = 100.0 * energy_wh_ / capacity_wh_;
    // 6S Li-ion pack approximation: 18.0 V empty, 25.2 V full.
    voltage_v_ = 18.0 + 7.2 * (soc_pct_ / 100.0);
}

bool PowerController::payload_allowed() const {
    return soc_pct_ >= 35.0 && voltage_v_ >= 21.0;
}

bool PowerController::low_battery() const {
    return soc_pct_ < 20.0 || voltage_v_ < 19.5;
}

}  // namespace urbanscan
