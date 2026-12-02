"""Generate Project Pollinate's printable housing, CAD, and matched drawings.

Requires trimesh and manifold3d. All dimensions are millimetres.
The STL files are exported in their intended print orientations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import manifold3d as m
import numpy as np
import trimesh

DEST = Path(__file__).resolve().parents[1] / "public" / "project-pollinate"
WIDTH, DEPTH, HEIGHT = 180.0, 150.0, 160.0
WALL, BACK = 4.0, 3.0
PITCH = 20.0
VERSION = "1.1"
ROOF_HALF, FRONT_OVERHANG = 100.0, 50.0
ROOF_THICKNESS, CLEARANCE = 4.0, 0.4
RAIL_THICKNESS, RAIL_BOTTOM = 2.4, HEIGHT - 12
FRONT_PANEL_DEPTH, FRONT_PANEL_BOTTOM = 4.0, HEIGHT - 4
REAR_SEAM = 0.5
PEAK = HEIGHT + WIDTH / 2 * math.tan(math.radians(PITCH)) + ROOF_THICKNESS + 0.5
ROOF_DEPTH = DEPTH + FRONT_OVERHANG
INNER_RAIL_END = DEPTH - BACK - CLEARANCE
BOLT_Y = (50.0, 110.0)
BOLT_Z = 154.0


def box(size: tuple[float, float, float], at: tuple[float, float, float]) -> m.Manifold:
    return m.Manifold.cube(size).translate(at)


def polygon(points: list[tuple[float, float]]) -> m.CrossSection:
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
    return m.CrossSection([np.asarray(points if area > 0 else points[::-1], dtype=np.float64)])


def roof_height(x: float) -> float:
    return PEAK - abs(x) * math.tan(math.radians(PITCH))


def roof_sheet() -> m.CrossSection:
    edge = roof_height(ROOF_HALF)
    return polygon([(-ROOF_HALF, edge), (0, PEAK), (ROOF_HALF, edge),
                    (ROOF_HALF, edge - ROOF_THICKNESS), (0, PEAK - ROOF_THICKNESS),
                    (-ROOF_HALF, edge - ROOF_THICKNESS)])


def roof_rails(left: float, right: float) -> m.CrossSection:
    rail = polygon([(left, RAIL_BOTTOM), (right, RAIL_BOTTOM),
                    (right, roof_height(right) - 1), (left, roof_height(left) - 1)])
    return rail + rail.mirror((1, 0))


def gable(bottom: float, below_roof_top: float) -> m.CrossSection:
    half = WIDTH / 2
    edge = roof_height(half) - below_roof_top
    return polygon([(-half, bottom), (half, bottom), (half, edge),
                    (0, PEAK - below_roof_top), (-half, edge)])


def along_depth(profile: m.CrossSection, front: float, rear: float) -> m.Manifold:
    return profile.extrude(rear - front).rotate((90, 0, 0)).translate((0, rear, 0))


def to_mesh(solid: m.Manifold) -> trimesh.Trimesh:
    raw = solid.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(raw.vert_properties)[:, :3],
                          faces=np.asarray(raw.tri_verts), process=True)


def make_parts() -> tuple[m.Manifold, m.Manifold]:
    body = box((WIDTH, DEPTH, HEIGHT), (-WIDTH / 2, 0, 0))
    body -= box((WIDTH - 2 * WALL, DEPTH - BACK + 2, HEIGHT + 2), (-WIDTH / 2 + WALL, -2, WALL))
    body += along_depth(gable(HEIGHT - 1, ROOF_THICKNESS + REAR_SEAM), DEPTH - BACK, DEPTH)
    for y in BOLT_Y:
        hole = m.Manifold.cylinder(220, 1.7, circular_segments=40).rotate((0, 90, 0)).translate((-110, y, BOLT_Z))
        body -= hole
    for z in (30.0, 125.0):
        hole = m.Manifold.cylinder(10, 2.25, circular_segments=40).rotate((90, 0, 0)).translate((0, DEPTH + 2, z))
        body -= hole
    for x in (-65.0, 65.0):
        body -= m.Manifold.cylinder(8, 1.5, circular_segments=32).translate((x, 10, -2))
    outer_edge = WIDTH / 2 + CLEARANCE
    inner_edge = WIDTH / 2 - WALL - CLEARANCE
    # End the inner rails before the rear gable, with no ledges added later in the print.
    roof = along_depth(roof_sheet() + roof_rails(outer_edge, outer_edge + RAIL_THICKNESS),
                       -FRONT_OVERHANG, DEPTH)
    roof += along_depth(roof_rails(inner_edge - RAIL_THICKNESS, inner_edge),
                        -FRONT_OVERHANG, INNER_RAIL_END)
    roof += along_depth(gable(FRONT_PANEL_BOTTOM, ROOF_THICKNESS / 2),
                        -FRONT_OVERHANG, -FRONT_OVERHANG + FRONT_PANEL_DEPTH)
    for y in BOLT_Y:
        roof -= m.Manifold.cylinder(220, 1.7, circular_segments=40).rotate((0, 90, 0)).translate((-110, y, BOLT_Z))
    return body, roof


def export_and_check(solid: m.Manifold, name: str, rotate_x: float) -> dict:
    mesh = to_mesh(solid)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(math.radians(rotate_x), (1, 0, 0)))
    mesh.apply_translation(-mesh.bounds[0])
    path = DEST / name
    mesh.export(path)
    # Re-import the actual delivered STL, including float32 STL quantization.
    delivered = trimesh.load_mesh(path, process=True)
    assert delivered.is_watertight, f"{name}: open mesh"
    assert delivered.is_winding_consistent and delivered.is_volume, f"{name}: invalid solid"
    assert len(delivered.split(only_watertight=False)) == 1, f"{name}: disconnected solids"
    assert np.all(delivered.extents <= np.array([220, 220, 250])), f"{name}: printer envelope exceeded"
    assert abs(delivered.bounds[0, 2]) < 0.001, f"{name}: not on build plate"
    bottom_faces = np.all(np.abs(delivered.vertices[delivered.faces][:, :, 2]) < 0.001, axis=1)
    contact_area = float(delivered.area_faces[bottom_faces].sum())
    assert contact_area > 500, f"{name}: insufficient build-plate contact"
    if name == "housing.stl":
        assert contact_area > WIDTH * HEIGHT * 0.9, "Housing back must face the build plate"
    print_solid = m.Manifold(m.Mesh(np.asarray(delivered.vertices, dtype=np.float32),
                                   np.asarray(delivered.faces, dtype=np.uint32)))
    if name == "roof.stl":
        assert np.all(delivered.extents[:2] + 10 <= [220, 220]), "Roof and brim exceed the bed"
        trim_layer = FRONT_OVERHANG + INNER_RAIL_END
        before = print_solid.slice(trim_layer - 0.1)
        after = print_solid.slice(trim_layer + 0.1)
        assert (after - before).area() < 0.01, "Inner rails leave a ledge at the rear gable"
    layer_heights = np.arange(0.1, delivered.extents[2], 0.2)
    assert all(print_solid.slice(float(z)).area() > 0 for z in layer_heights), f"{name}: empty print layers"
    return {"file": name, "watertight": True, "connected_solids": 1,
            "build_plate_contact_mm2": round(contact_area, 2),
            "nonempty_layers_at_0_2_mm": len(layer_heights),
            "bounds_mm": [round(float(v), 3) for v in delivered.extents],
            "volume_cm3": round(float(delivered.volume / 1000), 2),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def write_scad() -> None:
    source = '''// Project Pollinate VERSION - printable housing, millimetres.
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
'''
    (DEST / "bee-hotel.scad").write_text(source.replace("VERSION", f"v{VERSION}"), encoding="utf-8")


def drawing_path(section: m.CrossSection, x: float, y: float, scale: float) -> str:
    outlines = []
    for contour in section.to_polygons():
        points = " ".join(f"{x + u * scale:.2f},{y - v * scale:.2f}" for u, v in contour)
        outlines.append(f"M{points}Z")
    return " ".join(outlines)


def write_blueprints(body: m.Manifold, roof: m.Manifold) -> None:
    # Use the silhouettes of the actual solids. Positive depth runs front to rear.
    front_axes = ((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0))
    side_axes = ((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0))
    front_body = body.transform(front_axes)
    scale = 1.56
    front_x, side_x, floor = 280, 810, 425
    front_outline = drawing_path(front_body.project(), front_x, floor, scale)
    front_rim = drawing_path(front_body.slice(-1), front_x, floor, scale)
    front_roof = drawing_path(roof.transform(front_axes).project(), front_x, floor, scale)
    side_outline = drawing_path(body.transform(side_axes).project(), side_x, floor, scale)
    side_roof = drawing_path(roof.transform(side_axes).project(), side_x, floor, scale)
    front_left = front_x - WIDTH / 2 * scale
    front_right = front_x + WIDTH / 2 * scale
    side_start = side_x - FRONT_OVERHANG * scale
    side_end = side_x + DEPTH * scale
    ridge = floor - PEAK * scale
    eave = floor - roof_height(ROOF_HALF) * scale
    fascia = eave + ROOF_THICKNESS * scale
    body_peak = PEAK - ROOF_THICKNESS - REAR_SEAM
    roof_print_width = PEAK - RAIL_BOTTOM
    drawing = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 820" role="img" aria-labelledby="title">
<title id="title">Project Pollinate v{VERSION} front and right-side assembly drawings, in millimetres</title>
<rect width="1200" height="820" fill="BG"/>
<g font-family="Arial,sans-serif" fill="INK">
<text x="55" y="47" font-size="20" font-weight="bold">PROJECT POLLINATE / V{VERSION}</text>
<text x="55" y="71" font-size="12">All dimensions in mm. Both views use the same scale.</text>
<text x="{front_x}" y="500" text-anchor="middle" font-size="14" font-weight="bold">FRONT</text>
<text x="{(side_start + side_end) / 2}" y="500" text-anchor="middle" font-size="14" font-weight="bold">RIGHT SIDE</text>
</g>
<g fill-rule="evenodd" stroke="INK" stroke-width="1.3" stroke-linejoin="round">
<path d="{front_outline}" fill="BODY"/>
<path d="{front_rim}" fill="BG"/>
<path d="{front_roof}" fill="ROOF"/>
<path d="{side_outline}" fill="BODY"/>
<path d="{side_roof}" fill="ROOF"/>
<path d="M{side_start} {eave}H{side_end} M{side_start} {fascia}H{side_end}" fill="none"/>
</g>
<g fill="none" stroke="ACCENT" stroke-width=".9">
<path d="M{front_left} 433V470 M{front_right} 433V470 M{front_left} 458H{front_right}
    M{front_left-4} 454l8 8 M{front_right-4} 454l8 8
    M{side_start} {ridge-5}V91 M{side_end} {ridge-5}V91 M{side_start} 97H{side_end}
    M{side_start-4} 93l8 8 M{side_end-4} 93l8 8
    M{side_start} 435V470 M{side_x} 433V470 M{side_end} 433V470 M{side_start} 458H{side_end}
    M{side_start-4} 454l8 8 M{side_x-4} 454l8 8 M{side_end-4} 454l8 8"/>
</g>
<g font-family="Arial,sans-serif" fill="ACCENT" text-anchor="middle" font-size="12">
<text x="{front_x}" y="451">{WIDTH:g} housing width</text>
<text x="{(side_start+side_end)/2}" y="89">{ROOF_DEPTH:g} overall roof depth</text>
<text x="{(side_start+side_x)/2}" y="451">{FRONT_OVERHANG:g}</text>
<text x="{(side_x+side_end)/2}" y="451">{DEPTH:g} housing depth</text>
</g>
<path d="M55 523H1145" fill="none" stroke="INK" stroke-opacity=".35"/>
<g font-family="Arial,sans-serif" fill="INK" font-size="12">
<text x="55" y="558" font-weight="bold">PRINT ORIENTATIONS</text>
<text x="55" y="584">Housing: closed back on the bed.</text>
<text x="55" y="606">Print envelope: {WIDTH:g} × {body_peak:.1f} × {DEPTH:g}.</text>
<text x="55" y="634">Roof: front gable on the bed. Use a 5 mm brim and zero skirts.</text>
<text x="55" y="656">Print envelope: {2*ROOF_HALF:g} × {roof_print_width:.1f} × {ROOF_DEPTH:g}.</text>
<text x="55" y="684">Use a 220 × 220 × 250 mm or larger printer.</text>
<text x="55" y="706">The STL files already use these orientations.</text>
<text x="655" y="558" font-weight="bold">ASSEMBLY DETAILS</text>
<text x="655" y="584">Housing eave height {HEIGHT:g}. Assembled height {PEAK:.1f}.</text>
<text x="655" y="606">Roof width {2*ROOF_HALF:g}. Roof pitch {PITCH:g}°. Rear edge flush.</text>
<text x="655" y="628">Roof channels {WALL+2*CLEARANCE:g}. Clearance per side {CLEARANCE:g}.</text>
<text x="655" y="650">4 × M3 × 16 mm bolts. Centres: depth 50 / 110, height 154.</text>
<text x="655" y="672">2 × Ø4.5 rear mounting holes at heights 30 / 125.</text>
<text x="655" y="694">2 × Ø3 floor drains at x ±65, depth 10.</text>
<text x="55" y="771" font-size="11">SJ Shogun · CC BY 4.0 · Geometry checked digitally. Physical print and field testing pending.</text>
</g>
</svg>'''
    palettes = [
        ("blueprints.svg", "#ffffff", "#222222", "#72530b", "#f5f5f1", "#eee9db"),
        ("blueprints-dark.svg", "#161718", "#eeede7", "#f3cd45", "#202122", "#342c18"),
    ]
    for name, background, ink, accent, housing_fill, roof_fill in palettes:
        svg = (drawing.replace("BG", background).replace("INK", ink).replace("ACCENT", accent)
               .replace("BODY", housing_fill).replace("ROOF", roof_fill))
        (DEST / name).write_text(svg, encoding="utf-8")


def check_assembly(body: m.Manifold, roof: m.Manifold) -> dict:
    interference = (body ^ roof).volume()
    assert interference < 0.001, f"Assembly collision: {interference} mm3"
    full_lift = PEAK - ROOF_THICKNESS - REAR_SEAM - RAIL_BOTTOM
    for lift in np.arange(0.25, full_lift + 0.25, 0.25):
        assert (body ^ roof.translate((0, 0, float(lift)))).volume() < 0.001, f"Roof binds at lift {lift} mm"
    gap = body.min_gap(roof, 1)
    assert abs(gap - CLEARANCE) < 0.001, f"Unexpected roof gap: {gap} mm"

    assembly = body + roof
    for depth in BOLT_Y:
        for side in (-1, 1):
            bolt = m.Manifold.cylinder(16, 1.5, circular_segments=48).rotate((0, side * 90, 0))
            bolt = bolt.translate((side * (WIDTH / 2 - 9), depth, BOLT_Z))
            assert (assembly ^ bolt).volume() < 0.001, f"Blocked M3 bolt at {depth} mm depth"

    front_section = roof.rotate((-90, 0, 0)).slice(FRONT_OVERHANG - FRONT_PANEL_DEPTH / 2)
    rear_section = body.rotate((-90, 0, 0)).slice(-DEPTH + BACK / 2)
    assert (gable(FRONT_PANEL_BOTTOM, ROOF_THICKNESS) - front_section).area() < 0.01, "Open front gable"
    assert (gable(HEIGHT - 1, ROOF_THICKNESS + REAR_SEAM) - rear_section).area() < 0.01, "Open rear gable"
    assert assembly.ray_cast((0, DEPTH + 20, 185), (0, DEPTH - 45, 140)), "Direct rear path to reeds"
    assert not assembly.ray_cast((0, -FRONT_OVERHANG - 10, 140), (0, 20, 140)), "Blocked front entrance"

    return {
        "assembly_interference_mm3": interference,
        "roof_channel_clearance_per_side_mm": round(gap, 3),
        "rear_gable_vertical_seam_mm": REAR_SEAM,
        "m3_bolt_paths_checked": 4,
    }


def gcode_footprint(path: Path) -> tuple[int, list[float]]:
    """Measure deposited XY paths, including bead width and brim."""
    layers = 0
    width = 0.4
    position = [0.0, 0.0]
    lower = [math.inf, math.inf]
    upper = [-math.inf, -math.inf]
    with path.open(encoding="utf-8") as gcode:
        for line in gcode:
            if line.startswith(";LAYER_CHANGE"):
                layers += 1
            elif line.startswith(";WIDTH:"):
                width = float(line.removeprefix(";WIDTH:"))
            elif line.startswith("G1 "):
                move = {
                    field[0]: float(field[1:])
                    for field in line.partition(";")[0].split()[1:]
                    if field[0] in "XYE"
                }
                target = [move.get("X", position[0]), move.get("Y", position[1])]
                if layers and move.get("E", 0) > 0 and position != target:
                    for axis in range(2):
                        lower[axis] = min(lower[axis], min(position[axis], target[axis]) - width / 2)
                        upper[axis] = max(upper[axis], max(position[axis], target[axis]) + width / 2)
                position = target
    assert all(math.isfinite(value) for value in lower + upper), f"{path.name}: no extrusion paths"
    return layers, lower + upper


def check_slicing(slicer: Path, parts: list[dict]) -> dict:
    """Slice the shipped parts on the stated minimum bed without writing release G-code."""
    with TemporaryDirectory(prefix="pollinate-slice-") as scratch:
        work = Path(scratch)
        settings = [
            str(slicer.resolve(strict=True)), "--datadir", str(work / "config"), "--gcode",
            "--bed-shape", "0x0,220x0,220x220,0x220", "--center", "110,110", "--max-print-height", "250",
            "--nozzle-diameter", "0.4", "--layer-height", "0.2", "--first-layer-height", "0.2",
            "--perimeters", "4", "--top-solid-layers", "5", "--bottom-solid-layers", "5",
            "--fill-density", "20%", "--filament-type", "PETG", "--temperature", "235",
            "--first-layer-temperature", "235", "--bed-temperature", "80", "--first-layer-bed-temperature", "80",
            "--skirts", "0", "--no-support-material", "--no-binary-gcode",
            "--use-relative-e-distances", "--arc-fitting", "disabled", "--gcode-comments",
        ]
        results = []
        for part in parts:
            filename = part["file"]
            output = work / f"{Path(filename).stem}.gcode"
            brim = 5 if filename == "roof.stl" else 0
            run = subprocess.run(
                settings + ["--brim-width", str(brim), "--output", str(output), str(DEST / filename)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
            )
            if run.returncode:
                raise RuntimeError(f"PrusaSlicer failed for {filename}:\n{run.stdout}\n{run.stderr}")
            with output.open(encoding="utf-8") as gcode:
                slicer_version = gcode.readline().split(" generated by ", 1)[1].split(" on ", 1)[0]
            layer_count, bounds = gcode_footprint(output)
            assert layer_count == part["nonempty_layers_at_0_2_mm"], f"{filename}: layer count changed"
            assert min(bounds) >= 0 and max(bounds) <= 220, f"{filename}: extrusion outside bed {bounds}"
            results.append({
                "file": filename,
                "layer_count": layer_count,
                "brim_width_mm": brim,
                "extrusion_xy_bounds_mm": [round(value, 3) for value in bounds],
            })
    return {
        "slicer": slicer_version,
        "build_volume_mm": [220, 220, 250],
        "nozzle_diameter_mm": 0.4,
        "layer_height_mm": 0.2,
        "supports": False,
        "skirt_loops": 0,
        "parts": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slicer", type=Path, help="Run the print checks with a PrusaSlicer CLI executable")
    options = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    body, roof = make_parts()
    assembly = check_assembly(body, roof)
    results = [export_and_check(body, "housing.stl", -90), export_and_check(roof, "roof.stl", 90)]
    scene = trimesh.Scene()
    for solid, name, color in [(body, "housing", [203,204,190,255]), (roof,"roof",[206,168,73,255])]:
        mesh = to_mesh(solid)
        mesh.visual.vertex_colors = color
        scene.add_geometry(mesh, node_name=name, geom_name=name)
    (DEST / "bee-hotel-assembly.glb").write_bytes(scene.export(file_type="glb"))
    write_scad()
    write_blueprints(body, roof)
    report = {"version": VERSION, "units": "mm", **assembly, "parts": results,
              "physical_print_tested": False, "field_tested": False}
    if options.slicer:
        report["slicer_check"] = check_slicing(options.slicer, results)
    (DEST / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    files = ["housing.stl", "roof.stl", "bee-hotel.scad", "blueprints.svg", "README.txt", "validation.json"]
    with ZipFile(DEST / "project-pollinate-v1.zip", "w", ZIP_DEFLATED) as bundle:
        for name in files:
            bundle.write(DEST / name, arcname=f"project-pollinate-v1/{name}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
