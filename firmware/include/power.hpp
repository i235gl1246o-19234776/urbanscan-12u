#pragma once

namespace urbanscan {

class PowerController {
public:
    explicit PowerController(double capacity_wh = 60.0);

    void update(double dt_s, double solar_w, double load_w);

    double soc_pct() const { return soc_pct_; }
    double voltage() const { return voltage_v_; }
    double load_w() const { return load_w_; }
    double solar_w() const { return solar_w_; }
    bool payload_allowed() const;
    bool low_battery() const;

private:
    double capacity_wh_;
    double energy_wh_;
    double soc_pct_ = 100.0;
    double voltage_v_ = 25.2;
    double solar_w_ = 0.0;
    double load_w_ = 0.0;
};

}  // namespace urbanscan
