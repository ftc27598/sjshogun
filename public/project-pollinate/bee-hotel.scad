// Project Pollinate v1.1 - printable housing, millimetres.
// CC BY 4.0, SJ Shogun. Natural nesting tubes are added separately.
// Choose "body_print" or "roof_print" to export an oriented STL.
part = "assembly"; // [assembly,body_print,roof_print]
width = 180; depth = 150; height = 160;
wall = 4; back = 3; pitch = 20;
roof_half = 100; roof_t = 4; front_overhang = 50;
clearance = 0.4; rail_t = 2.4; rear_seam = 0.5; front_gable_t = 4;
peak = height + width/2*tan(pitch) + roof_t + 0.5;
bolt_y = [50,110]; bolt_z = height-6;
$fn = 40;
function rh(x) = peak-abs(x)*tan(pitch);
module gable(bottom, setback) {
    polygon([[-width/2,bottom],[width/2,bottom],
        [width/2,rh(width/2)-setback],[0,peak-setback],[-width/2,rh(width/2)-setback]]);
}
module along_depth(front,rear) {
    translate([0,rear,0]) rotate([90,0,0]) linear_extrude(rear-front) children();
}
module bolt_holes() {
    for (y=bolt_y) translate([-width/2-20,y,bolt_z]) rotate([0,90,0]) cylinder(h=width+40,d=3.4);
}
module body() {
    difference() {
        union() {
            translate([-width/2,0,0]) cube([width,depth,height]);
            along_depth(depth-back,depth) gable(height-1,roof_t+rear_seam);
        }
        translate([-width/2+wall,-2,wall]) cube([width-2*wall,depth-back+2,height+2]);
        bolt_holes();
        for(z=[30,125]) translate([0,depth+2,z]) rotate([90,0,0]) cylinder(h=10,d=4.5);
        for(x=[-65,65]) translate([x,10,-2]) cylinder(h=8,d=3,$fn=32);
    }
}
module rail(a,b) { polygon([[a,height-12],[b,height-12],[b,rh(b)-1],[a,rh(a)-1]]); }
module rails(a,b) { for(s=[-1,1]) scale([s,1]) rail(a,b); }
module roof_sheet() {
    polygon([[-roof_half,rh(roof_half)],[0,peak],[roof_half,rh(roof_half)],
        [roof_half,rh(roof_half)-roof_t],[0,peak-roof_t],[-roof_half,rh(roof_half)-roof_t]]);
}
module roof() {
    difference() {
        union() {
            along_depth(-front_overhang,depth) {
                roof_sheet();
                rails(width/2+clearance,width/2+clearance+rail_t);
            }
            // Stop short of the rear gable so the rails do not restart above it.
            along_depth(-front_overhang,depth-back-clearance)
                rails(width/2-wall-clearance-rail_t,width/2-wall-clearance);
            along_depth(-front_overhang,-front_overhang+front_gable_t) gable(height-4,roof_t/2);
        }
        bolt_holes();
    }
}
if(part=="body_print") translate([width/2,0,depth]) rotate([-90,0,0]) body();
else if(part=="roof_print") translate([roof_half,peak,front_overhang]) rotate([90,0,0]) roof();
else { color("ivory") body(); color("goldenrod") roof(); }
