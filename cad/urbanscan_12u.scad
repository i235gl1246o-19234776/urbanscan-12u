// Urbanscan-12U engineering model
// 12U CubeSat: 226.3 x 226.3 x 340.5 mm, mass target <= 14 kg.
// Render: openscad -o build/urbanscan_12u.stl cad/urbanscan_12u.scad
// View:   openscad cad/urbanscan_12u.scad

$fn = 64;

// ---- primary dimensions, mm ----
sx = 226.3;
sy = 226.3;
sz = 340.5;
wall = 2.0;
rail = 6.0;

// ---- payload ----
aperture = 150.0;
tube_length = 300.0;
baffle_length = 40.0;

// ---- deployable solar panels ----
panel_x = 200.0;
panel_y = 300.0;
panel_t = 3.0;

module frame() {
    difference() {
        cube([sx, sy, sz], center = true);
        cube([sx - 2 * wall, sy - 2 * wall, sz - 2 * wall], center = true);
    }
    // corner rails
    for (x = [-1, 1], y = [-1, 1]) {
        translate([x * (sx / 2 - rail / 2), y * (sy / 2 - rail / 2), 0])
            cube([rail, rail, sz], center = true);
    }
    // internal payload deck
    translate([0, 0, 35])
        difference() {
            cube([sx - 2 * wall, sy - 2 * wall, 4], center = true);
            cylinder(h = 8, d = aperture + 12, center = true);
        }
}

module telescope() {
    color("Silver")
        translate([0, 0, 10])
            cylinder(h = tube_length, d = aperture, center = true);
    color("DimGray")
        translate([0, 0, 10 + tube_length / 2 + baffle_length / 2])
            cylinder(h = baffle_length, d = aperture + 18, center = true);
    color("Black")
        translate([0, 0, 10 - tube_length / 2 - 12])
            cylinder(h = 24, d = aperture + 8, center = true);
}

module solar_panel(side = 1) {
    // side = -1 or +1; panel is stowed against the body then rotated out.
    translate([side * (sx / 2 + panel_t / 2 + 8), 0, 0])
        rotate([0, side * 90, 0])
            color("RoyalBlue")
                cube([panel_x, panel_y, panel_t], center = true);
    // hinge
    color("Goldenrod")
        translate([side * (sx / 2 + 4), 0, 0])
            rotate([90, 0, 0])
                cylinder(h = panel_y, d = 8, center = true);
}

module radiator() {
    color("WhiteSmoke")
        translate([0, sy / 2 + 1.5, -20])
            cube([150, 3, 180], center = true);
}

module xband_antenna() {
    color("Gold")
        translate([0, 0, -sz / 2 - 18])
            cylinder(h = 36, d = 42, center = true);
    color("DarkGoldenrod")
        translate([0, 0, -sz / 2 - 42])
            cylinder(h = 12, d = 110, center = true);
}

module satellite() {
    frame();
    telescope();
    solar_panel(-1);
    solar_panel(1);
    radiator();
    xband_antenna();
}

module exploded() {
    translate([0, 0, 120]) telescope();
    translate([-150, 0, 0]) solar_panel(-1);
    translate([150, 0, 0]) solar_panel(1);
    frame();
    translate([0, 0, -120]) xband_antenna();
}

// Change to exploded(); to inspect the internal layout.
satellite();
