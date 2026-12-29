"""
Full Scene Builder for EduEquip Smart Chemistry Lab (ChemLab).
Builds:
  - Room Architecture (9.2 m x 12.0 m x 3.55 m): tiled floor, walls with real window cutouts,
    pleated blue & white sheer curtains, campus exterior, classroom doors, baseboards,
    Ref 2 micro-perforated acoustic ceiling + rectangular LED panels + linear light strips.
  - Teacher Demo Desk (desk_01) with embedded control panel, sink, cable grommets & demo props.
  - Seewo Interactive Whiteboard (board_01) with slim bezel, pen tray, styluses, speaker grille,
    wall mount, crisp Chinese courseware slide, and flanking dry-erase boards.
  - 4 Back Wall Teaching Instrument Cabinets (cabinet_01 .. cabinet_04) with upper glass doors,
    shelves, glassware/bins/books, enclosed lower cupboards, and restrained Ref 2 blue architectural trim.
  - 6 Student Lab Stations (station_01 .. station_06), 6 Varied Universal Extraction Arms (arm_01 .. arm_06),
    and 6 Glassware Instrument Kits (kit_01 .. kit_06).
  - Exports chem_lab.blend, chem_lab.glb, and high-detail individual closeup GLBs for instrument inspection.
"""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Euler

from lab_materials import build_all_materials
from lab_assets import (
    _new_empty,
    _finalize_bm,
    add_bevel_box,
    add_cylinder,
    add_uv_plane,
    add_tube_along_points,
    build_student_station,
    build_extraction_arm,
    build_glassware_kit,
    build_test_tube_rack_assembly,
    build_beaker_assembly,
    build_conical_flask_assembly,
    build_retort_stand_assembly,
    build_reagent_bottle,
)


def _clear_collection(col):
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def _add_tiled_uv_plane(name, width, height, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), uv_rep=(1.0, 1.0)):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, -hh, 0))
    v1 = bm.verts.new((hw, -hh, 0))
    v2 = bm.verts.new((hw, hh, 0))
    v3 = bm.verts.new((-hw, hh, 0))
    f = bm.faces.new((v0, v1, v2, v3))
    f.loops[0][uv].uv = (0, 0)
    f.loops[1][uv].uv = (uv_rep[0], 0)
    f.loops[2][uv].uv = (uv_rep[0], uv_rep[1])
    f.loops[3][uv].uv = (0, uv_rep[1])
    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=False)


def _build_pleated_curtain(name, width, height, depth_amp, pleats, mat, collection, parent, location=(0, 0, 0), rotation=(0, 0, 0)):
    """Build a realistic sinusoidal pleated fabric curtain along X with hanging Z height."""
    bm = bmesh.new()
    nx = pleats * 6
    nz = 6
    grid = []
    for iz in range(nz + 1):
        vz = -height * (iz / nz)
        # Gentle natural flare toward bottom
        amp = depth_amp * (0.78 + 0.28 * (iz / nz))
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            vx = (u - 0.5) * width
            vy = amp * math.sin(u * pleats * 2.0 * math.pi)
            row.append(bm.verts.new((vx, vy, vz)))
        grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=True)


# =============================================================================
# 1. ROOM ARCHITECTURE (Floor, Walls, Real Windows, Curtains, Doors, Ceiling, Campus)
# Room interior: X in [-4.60, +4.60] (9.20 m), Y in [-5.60, +6.40] (12.0 m), Z in [0.0, 3.55]
# =============================================================================
def build_architecture(M, col):
    root = _new_empty("Architecture_Root", col)
    rx = 4.60
    y_back, y_front = -5.60, 6.40
    room_w = rx * 2.0
    room_l = y_front - y_back
    y_mid = (y_back + y_front) * 0.5
    H = 3.55
    wt = 0.18

    # Floor (satin light grey-beige porcelain tiles)
    _add_tiled_uv_plane("Arch_Floor", room_w, room_l, M["floor_tile"], col, root, location=(0, y_mid, 0.0), uv_rep=(1.0, 1.0))

    # Front wall (+Y = 6.40) & Back wall (-Y = -5.60)
    add_bevel_box("Arch_WallFront", (room_w + wt * 2, wt, H), M["wall_white"], col, root, location=(0, y_front + wt / 2, H / 2), bevel=0.0)
    add_bevel_box("Arch_WallBack", (room_w + wt * 2, wt, H), M["wall_white"], col, root, location=(0, y_back - wt / 2, H / 2), bevel=0.0)

    # Lower wainscot & baseboard trim along Front, Back, and Side walls
    add_bevel_box("Arch_BaseFront", (room_w, 0.022, 0.11), M["baseboard"], col, root, location=(0, y_front - 0.011, 0.055), bevel=0.002)
    add_bevel_box("Arch_BaseBack", (room_w, 0.022, 0.11), M["baseboard"], col, root, location=(0, y_back + 0.011, 0.055), bevel=0.002)

    # Side walls (X = -4.60 and X = +4.60) WITH REAL WINDOW OPENINGS (3 bays per side: Y=[-3.3..-1.1], [-0.5..+1.7], [+2.3..+4.5])
    win_bays = [(-3.30, -1.10), (-0.50, 1.70), (2.30, 4.50)]
    win_z0, win_z1 = 0.88, 2.86
    for sgn, side_lbl in ((-1, "L"), (1, "R")):
        wx = sgn * (rx + wt / 2)
        in_x = sgn * rx
        # Continuous lower wall below windows (Z = 0 .. 0.88)
        add_bevel_box(f"Arch_SideLow_{side_lbl}", (wt, room_l, win_z0), M["wall_white"], col, root, location=(wx, y_mid, win_z0 / 2), bevel=0.0)
        # Continuous upper wall above windows (Z = 2.86 .. 3.55)
        add_bevel_box(f"Arch_SideTop_{side_lbl}", (wt, room_l, H - win_z1), M["wall_white"], col, root, location=(wx, y_mid, (win_z1 + H) / 2), bevel=0.0)
        # Baseboard & lower subtle wainscot strip
        add_bevel_box(f"Arch_Base_{side_lbl}", (0.022, room_l, 0.11), M["baseboard"], col, root, location=(in_x - sgn * 0.011, y_mid, 0.055), bevel=0.002)
        add_bevel_box(f"Arch_Wainscot_{side_lbl}", (0.014, room_l, 0.76), M["wall_wainscot"], col, root, location=(in_x - sgn * 0.007, y_mid, 0.49), bevel=0.002)

        # Solid wall piers between & outside window bays
        pier_spans = [(y_back, win_bays[0][0]), (win_bays[0][1], win_bays[1][0]), (win_bays[1][1], win_bays[2][0]), (win_bays[2][1], y_front)]
        for pidx, (ya, yb) in enumerate(pier_spans):
            pl = yb - ya
            add_bevel_box(f"Arch_Pier_{side_lbl}_{pidx}", (wt, pl, win_z1 - win_z0), M["wall_white"], col, root, location=(wx, (ya + yb) / 2, (win_z0 + win_z1) / 2), bevel=0.0)
            # Subtle interior structural pilaster on inner piers
            if pidx in (1, 2):
                add_bevel_box(f"Arch_Pilaster_{side_lbl}_{pidx}", (0.10, pl + 0.04, H), M["wall_white"], col, root, location=(in_x - sgn * 0.05, (ya + yb) / 2, H / 2), bevel=0.004)

        # Windows, black frames, mullions, white stone sills, pleated blue curtains & sheer voile
        for bidx, (ya, yb) in enumerate(win_bays):
            bw = yb - ya
            by = (ya + yb) * 0.5
            bh = win_z1 - win_z0
            bz = (win_z0 + win_z1) * 0.5
            # White stone windowsill (recessed cleanly inside window opening so curtains never clip!)
            add_bevel_box(f"Arch_WinSill_{side_lbl}_{bidx}", (wt + 0.02, bw + 0.04, 0.036), M["window_sill"], col, root, location=(in_x + sgn * 0.09, by, win_z0 - 0.01), bevel=0.004)
            # Black aluminum outer frame (4 bars)
            fx = in_x + sgn * 0.08
            ft = 0.048
            add_bevel_box(f"Arch_WinFrmB_{side_lbl}_{bidx}", (0.065, bw, ft), M["window_frame"], col, root, location=(fx, by, win_z0 + ft / 2), bevel=0.003)
            add_bevel_box(f"Arch_WinFrmT_{side_lbl}_{bidx}", (0.065, bw, ft), M["window_frame"], col, root, location=(fx, by, win_z1 - ft / 2), bevel=0.003)
            add_bevel_box(f"Arch_WinFrmL_{side_lbl}_{bidx}", (0.065, ft, bh), M["window_frame"], col, root, location=(fx, ya + ft / 2, bz), bevel=0.003)
            add_bevel_box(f"Arch_WinFrmR_{side_lbl}_{bidx}", (0.065, ft, bh), M["window_frame"], col, root, location=(fx, yb - ft / 2, bz), bevel=0.003)
            # Central vertical mullion + upper transom bar (Ref 2 authentic grid!)
            add_bevel_box(f"Arch_WinMulV_{side_lbl}_{bidx}", (0.055, 0.038, bh), M["window_frame"], col, root, location=(fx, by, bz), bevel=0.002)
            add_bevel_box(f"Arch_WinMulH_{side_lbl}_{bidx}", (0.055, bw, 0.038), M["window_frame"], col, root, location=(fx, by, win_z1 - 0.56), bevel=0.002)
            # Subtle window glass pane
            add_uv_plane(
                f"Arch_WinGlass_{side_lbl}_{bidx}",
                bw - 0.08,
                bh - 0.08,
                M["window_glass"],
                col,
                root,
                location=(fx + sgn * 0.01, by, bz),
                rotation=(math.radians(90), 0, math.radians(90 * sgn)),
            )

            # Pleated medium-blue side curtains & white sheer voile curtains framing each window bay!
            curt_x = in_x - sgn * 0.145
            sheer_x = in_x - sgn * 0.065
            crot = (0, 0, math.radians(-90 * sgn))
            for end_sgn, end_y in ((-1, ya + 0.16), (1, yb - 0.16)):
                _build_pleated_curtain(
                    f"Arch_CurtainBlue_{side_lbl}_{bidx}_{end_sgn}",
                    0.46,
                    2.98,
                    0.042,
                    5,
                    M["curtain_blue"],
                    col,
                    root,
                    location=(curt_x, end_y, 3.06),
                    rotation=crot,
                )
                _build_pleated_curtain(
                    f"Arch_CurtainSheer_{side_lbl}_{bidx}_{end_sgn}",
                    0.34,
                    2.92,
                    0.022,
                    4,
                    M["curtain_sheer"],
                    col,
                    root,
                    location=(sheer_x, end_y - end_sgn * 0.24, 3.04),
                    rotation=crot,
                )

        # Curtain cornice valance rail along window span
        add_bevel_box(f"Arch_CurtainValance_{side_lbl}", (0.18, 8.30, 0.14), M["ceiling_soffit"], col, root, location=(in_x - sgn * 0.09, 0.60, 3.12), bevel=0.004)

        # Exterior Campus Backdrop outside windows (sunlit trees & school buildings!)
        add_uv_plane(
            f"Arch_CampusBackdrop_{side_lbl}",
            15.0,
            5.6,
            M["campus_backdrop"],
            col,
            root,
            location=(sgn * (rx + 2.65), y_mid, 2.05),
            rotation=(math.radians(90), 0, math.radians(90 if sgn > 0 else -90)),
        )

    # Classroom Doors on Left Wall (front-left near podium + rear-left near back aisle, like Ref 2!)
    for d_idx, dy in enumerate((5.45, -4.45)):
        dx = -rx + 0.015
        dw, dh = 0.96, 2.22
        # Dark door frame (门套)
        add_bevel_box(f"Arch_DoorFrmL_{d_idx}", (0.08, 0.07, dh), M["door_frame"], col, root, location=(dx, dy - dw / 2, dh / 2), bevel=0.004)
        add_bevel_box(f"Arch_DoorFrmR_{d_idx}", (0.08, 0.07, dh), M["door_frame"], col, root, location=(dx, dy + dw / 2, dh / 2), bevel=0.004)
        add_bevel_box(f"Arch_DoorFrmT_{d_idx}", (0.08, dw + 0.14, 0.08), M["door_frame"], col, root, location=(dx, dy, dh + 0.03), bevel=0.004)
        # Door leaf + recessed glass vision strip + chrome lever handle
        add_bevel_box(f"Arch_DoorLeaf_{d_idx}", (0.045, dw - 0.06, dh - 0.02), M["door_frame"], col, root, location=(dx - 0.015, dy, dh / 2), bevel=0.004)
        add_bevel_box(f"Arch_DoorVision_{d_idx}", (0.052, 0.28, 0.92), M["window_glass"], col, root, location=(dx - 0.012, dy + 0.14, 1.48), bevel=0.002)
        add_bevel_box(f"Arch_DoorHandle_{d_idx}", (0.055, 0.13, 0.022), M["chrome"], col, root, location=(dx + 0.028, dy - 0.34, 1.02), bevel=0.004)

    # Micro-Perforated Acoustic Ceiling (Z = 3.55 m) + Ref 2 Perimeter Stepped Soffit + Recessed Lights
    _add_tiled_uv_plane(
        "Arch_CeilingMain",
        room_w,
        room_l,
        M["ceiling_perf"],
        col,
        root,
        location=(0, y_mid, H),
        rotation=(math.radians(180), 0, 0),
        uv_rep=(1.0, 1.0),
    )
    # Perimeter stepped ceiling soffit & subtle linear side cove (Ref 2!)
    soff_h = 0.22
    soff_z = H - soff_h / 2
    add_bevel_box("Arch_SoffitL", (0.58, room_l, soff_h), M["ceiling_soffit"], col, root, location=(-rx + 0.29, y_mid, soff_z), bevel=0.006)
    add_bevel_box("Arch_SoffitR", (0.58, room_l, soff_h), M["ceiling_soffit"], col, root, location=(rx - 0.29, y_mid, soff_z), bevel=0.006)
    add_bevel_box("Arch_SoffitF", (room_w, 0.52, soff_h), M["ceiling_soffit"], col, root, location=(0, y_front - 0.26, soff_z), bevel=0.006)
    add_bevel_box("Arch_SoffitB", (room_w, 0.52, soff_h), M["ceiling_soffit"], col, root, location=(0, y_back + 0.26, soff_z), bevel=0.006)

    # Recessed Rectangular LED Light Panels (3 cols x 4 rows) matching Ref 2 ceiling rhythm!
    for lx in (-2.75, 0.0, 2.75):
        for ly in (-3.60, -1.00, 1.60, 4.20):
            add_bevel_box(f"Arch_LightPanel_{lx}_{ly}", (1.18, 0.26, 0.022), M["led_panel"], col, root, location=(lx, ly, H - 0.012), bevel=0.003)

    # Transverse Recessed White Linear Light Strips (Ref 2 signature horizontal perspective lines!)
    for sy in (-4.40, -2.20, 0.20, 2.60, 4.90):
        add_bevel_box(f"Arch_LightStrip_{sy}", (room_w - 1.25, 0.065, 0.018), M["led_strip"], col, root, location=(0, sy, H - 0.010), bevel=0.002)
    # Longitudinal side cove linear strips
    for sx in (-rx + 0.60, rx - 0.60):
        add_bevel_box(f"Arch_CoveStrip_{sx}", (0.045, room_l - 1.10, 0.018), M["led_strip"], col, root, location=(sx, y_mid, H - soff_h + 0.015), bevel=0.002)

    return root


# =============================================================================
# 2. TEACHER DEMO DESK (desk_01 -> desk)
# Located at X = 0.0, Y = +4.65 m, facing students (-Y), leaving podium standing space behind!
# =============================================================================
def build_teacher_desk(name, M, col, location=(0.0, 4.65, 0.0)):
    root = _new_empty(name, col, location=location)
    W, D, H = 2.60, 0.85, 0.88
    top_t = 0.036

    # Chemical-resistant white-grey rounded tabletop
    add_bevel_box(f"{name}_Top", (W, D, top_t), M["desk_top_white"], col, root, location=(0, 0, H - top_t / 2), bevel=0.010, segments=2)
    # Recessed black plinth
    add_bevel_box(f"{name}_Plinth", (W - 0.14, D - 0.12, 0.07), M["rubber_black"], col, root, location=(0, 0, 0.035), bevel=0.003)

    # Left & Right partitioned cabinets (leaving open center knee-space for teacher on +Y side!)
    cab_h = H - top_t - 0.07
    cab_z = 0.07 + cab_h / 2
    for sgn, lbl in ((-1, "L"), (1, "R")):
        cx = sgn * 0.86
        cw = 0.78
        add_bevel_box(f"{name}_Cab_{lbl}", (cw, D - 0.08, cab_h), M["cabinet_body_white"], col, root, location=(cx, 0, cab_z), bevel=0.005)
        # Front student-facing decorative panel + subtle dark grey inset strip
        add_bevel_box(f"{name}_FrontPanel_{lbl}", (cw - 0.02, 0.022, cab_h - 0.02), M["cabinet_door_grey"], col, root, location=(cx, -D / 2 + 0.032, cab_z), bevel=0.003)
        # Teacher-facing (+Y) double cabinet doors with seam & handles
        for ds in (-1, 1):
            add_bevel_box(f"{name}_Door_{lbl}_{ds}", (cw * 0.48, 0.020, cab_h - 0.024), M["cabinet_door_grey"], col, root, location=(cx + ds * cw * 0.25, D / 2 - 0.032, cab_z), bevel=0.003)
            add_bevel_box(f"{name}_Handle_{lbl}_{ds}", (0.012, 0.024, 0.12), M["chrome"], col, root, location=(cx + ds * 0.045, D / 2 - 0.015, cab_z + 0.14), bevel=0.003)

    # Center student-facing modesty panel with modern dark-grey accent inlay
    add_bevel_box(f"{name}_CenterFront", (0.94, 0.032, cab_h), M["cabinet_body_white"], col, root, location=(0, -D / 2 + 0.04, cab_z), bevel=0.004)
    add_bevel_box(f"{name}_AccentBar", (2.36, 0.018, 0.095), M["desk_accent_grey"], col, root, location=(0, -D / 2 + 0.020, H - top_t - 0.095), bevel=0.003)

    # Integrated recessed Teacher Control Touch Console (angled slightly toward teacher +Y, inspired by Ref 2 foreground!)
    add_bevel_box(f"{name}_ConsoleBezel", (0.50, 0.34, 0.022), M["board_bezel"], col, root, location=(0.0, 0.08, H + 0.006), rotation=(math.radians(-6), 0, 0), bevel=0.004)
    add_uv_plane(f"{name}_ConsoleScreen", 0.44, 0.28, M["board_screen"], col, root, location=(0.0, 0.08, H + 0.018), rotation=(math.radians(-6), 0, 0))

    # Cable grommet ports (2) + power control buttons on tabletop
    for gx in (-0.42, 0.42):
        add_cylinder(f"{name}_Grommet_{gx}", 0.026, 0.008, M["rubber_black"], col, root, location=(gx, 0.22, H + 0.003), segments=18)

    # Compact Teacher Demo Sink + Gooseneck Faucet on left end (-X = -0.96)
    sx, sy = -0.96, 0.04
    add_bevel_box(f"{name}_DemoSinkRim", (0.36, 0.30, 0.016), M["sink_dark_pp"], col, root, location=(sx, sy, H + 0.005), bevel=0.003)
    add_cylinder(f"{name}_DemoFaucetCol", 0.013, 0.14, M["faucet_white"], col, root, location=(sx, sy + 0.18, H + 0.07), segments=16)
    arch = [(sx, sy + 0.18, H + 0.14 + (i / 4) * 0.10) for i in range(5)]
    arch += [(sx, (sy + 0.10) + 0.08 * math.cos(i / 14 * math.pi), (H + 0.24) + 0.08 * math.sin(i / 14 * math.pi)) for i in range(1, 15)]
    add_tube_along_points(f"{name}_DemoFaucetSpout", arch, 0.008, M["faucet_white"], col, root, segments=14)

    # Demonstration props on right half of teacher desk (leaving generous open demo area!)
    build_test_tube_rack_assembly(f"{name}_DemoRack", M, col, root, location=(0.76, -0.06, H), rotation=(0, 0, math.radians(-10)))
    build_beaker_assembly(f"{name}_DemoBeaker", M, col, root, location=(0.48, -0.14, H), scale=1.08, liq_mat=M["liq_blue"], liq_ratio=0.58)
    build_conical_flask_assembly(f"{name}_DemoFlask", M, col, root, location=(1.02, -0.12, H), scale=1.02, liq_mat=M["liq_teal"])
    build_reagent_bottle(f"{name}_DemoReagent", M, col, root, location=(-0.58, -0.14, H), scale=0.95)

    return root


# =============================================================================
# 3. SEEWO INTERACTIVE WHITEBOARD (board_01 -> board)
# Mounted on Front Wall Y = +6.34 m, centered X = 0.0, Z = 1.05 .. 2.45 m
# Includes slim bezel, lower pen tray, 2 styluses, speaker strip, VESA mount,
# crisp Chinese courseware screen, plus flanking white sliding writing panels.
# =============================================================================
def build_seewo_whiteboard(name, M, col, location=(0.0, 6.32, 1.78)):
    root = _new_empty(name, col, location=location)
    sw, sh = 2.52, 1.42  # 16:9 interactive flat panel display (~98-inch classroom class)
    bz = 0.042
    depth = 0.068

    # Steel wall-mount bracket behind display
    add_bevel_box(f"{name}_WallMount", (1.65, 0.045, 0.72), M["frame_steel_mid"], col, root, location=(0, 0.055, 0), bevel=0.004)
    # Main aluminum display chassis + thin front bezel
    add_bevel_box(f"{name}_Chassis", (sw + bz * 2, depth, sh + bz * 2 + 0.045), M["board_bezel"], col, root, location=(0, 0.012, -0.018), bevel=0.008)
    # Lower full-width speaker grille / control bar
    add_bevel_box(f"{name}_SpeakerBar", (sw + bz * 2 - 0.04, 0.022, 0.052), M["board_tray"], col, root, location=(0, -depth / 2 + 0.004, -sh / 2 - 0.036), bevel=0.003)
    # Power LED indicator & front USB ports
    add_bevel_box(f"{name}_FrontButtons", (0.16, 0.014, 0.018), M["chrome"], col, root, location=(sw / 2 - 0.14, -depth / 2 - 0.006, -sh / 2 - 0.036), bevel=0.002)
    # Full-width metallic pen tray + 2 magnetic styluses (触控笔)
    add_bevel_box(f"{name}_PenTray", (1.15, 0.062, 0.018), M["board_tray"], col, root, location=(0, -depth / 2 - 0.028, -sh / 2 - 0.066), bevel=0.004)
    for sx, col_m in ((-0.22, M["faucet_white"]), (0.18, M["valve_blue"])):
        add_cylinder(
            f"{name}_Stylus_{sx}",
            0.006,
            0.155,
            col_m,
            col,
            root,
            location=(sx, -depth / 2 - 0.030, -sh / 2 - 0.052),
            rotation=(0, math.radians(90), 0),
            segments=12,
        )

    # Interactive Display Screen Plane facing -Y (into the classroom!)
    # Rotation X = +90 deg maps +Y_local -> +Z_world, +X_local -> +X_world, +Z_local -> -Y_world!
    add_uv_plane(
        f"{name}_Screen",
        sw,
        sh,
        M["board_screen"],
        col,
        root,
        location=(0, -depth / 2 + 0.008, 0.0),
        rotation=(math.radians(90), 0, 0),
    )

    # Flanking matte-white sliding dry-erase boards + top/bottom aluminum guide tracks (authentic Chinese smart classroom wall!)
    track_w = 5.60
    add_bevel_box(f"{name}_TrackTop", (track_w, 0.045, 0.038), M["frame_steel_light"], col, root, location=(0, 0.035, sh / 2 + 0.07), bevel=0.003)
    add_bevel_box(f"{name}_TrackBot", (track_w, 0.055, 0.042), M["frame_steel_light"], col, root, location=(0, 0.030, -sh / 2 - 0.088), bevel=0.003)
    for sgn, lbl in ((-1, "L"), (1, "R")):
        add_bevel_box(f"{name}_SideBoard_{lbl}", (1.36, 0.028, sh + 0.08), M["board_side_panel"], col, root, location=(sgn * 2.06, 0.036, -0.01), bevel=0.004)
        add_bevel_box(f"{name}_SideFrame_{lbl}", (1.40, 0.020, sh + 0.12), M["frame_steel_light"], col, root, location=(sgn * 2.06, 0.046, -0.01), bevel=0.003)

    return root


# =============================================================================
# 4. BACK WALL TEACHING INSTRUMENT CABINETS (cabinet_01 .. cabinet_04 -> cabinet)
# Plus Ref 2 chamfered blue architectural surround (brightness restrained!) & slogan.
# =============================================================================
def build_back_wall_accent(M, col):
    """Restrained Ref 2 chamfered blue architectural frame & slogan around the 4 back-wall cabinets."""
    root = _new_empty("BackWall_Accent", col, location=(0.0, -5.56, 0.0))
    # Outer architectural blue frame backing behind & slightly wider than the 4 cabinets (6.28 m total)
    add_bevel_box("BackWall_BlueFrameMain", (7.10, 0.06, 2.52), M["accent_blue_trim"], col, root, location=(0, 0.03, 1.30), bevel=0.025)
    # Recessed inner warm-white cavity backing
    add_bevel_box("BackWall_InnerPanel", (6.52, 0.04, 2.38), M["cabinet_body_white"], col, root, location=(0, 0.055, 1.24), bevel=0.006)
    # Side chamfer wings (Ref 2 geometric accent, muted blue!)
    for sgn in (-1, 1):
        add_bevel_box(f"BackWall_Wing_{sgn}", (0.34, 0.08, 1.65), M["accent_blue_trim"], col, root, location=(sgn * 3.68, 0.04, 1.30), bevel=0.02)
        # Subtle restrained indirect accent line along side wing
        add_bevel_box(f"BackWall_SoftStrip_{sgn}", (0.022, 0.025, 1.56), M["accent_blue_soft_glow"], col, root, location=(sgn * 3.84, 0.085, 1.30), bevel=0.003)
    # Top subtle soft strip
    add_bevel_box("BackWall_SoftStripTop", (6.95, 0.025, 0.022), M["accent_blue_soft_glow"], col, root, location=(0, 0.085, 2.56), bevel=0.003)

    # Slogan above cabinet ("学科学 爱科学 讲科学 用科学") facing +Y (into room!)
    add_uv_plane(
        "BackWall_Slogan",
        3.60,
        0.44,
        M["back_slogan"],
        col,
        root,
        location=(0, 0.08, 2.86),
        rotation=(math.radians(90), 0, math.radians(180)),
    )
    return root


def build_instrument_cabinet(name, M, col, location=(0.0, -5.28, 0.0), variant=0):
    """
    Teaching Instrument Cabinet: 1.54 m wide x 0.46 m deep x 2.30 m tall.
    Upper glazed display section with shelves, glassware, blue storage bins & books.
    Lower enclosed cabinet with double doors, recessed seam, handles & toe-kick plinth.
    Faces +Y (into the classroom).
    """
    root = _new_empty(name, col, location=location)
    W, D, H = 1.54, 0.46, 2.30
    plinth_h = 0.07
    low_h = 0.78
    up_z0 = plinth_h + low_h
    up_h = H - up_z0
    t = 0.024

    # Plinth
    add_bevel_box(f"{name}_Plinth", (W - 0.04, D - 0.06, plinth_h), M["rubber_black"], col, root, location=(0, -0.01, plinth_h / 2), bevel=0.002)
    # Outer cabinet carcass (back, left, right, top, bottom, mid-deck)
    add_bevel_box(f"{name}_Back", (W, 0.020, H - plinth_h), M["cabinet_dark_back"], col, root, location=(0, -D / 2 + 0.01, plinth_h + (H - plinth_h) / 2), bevel=0.002)
    add_bevel_box(f"{name}_SideL", (t, D, H - plinth_h), M["cabinet_body_white"], col, root, location=(-W / 2 + t / 2, 0, plinth_h + (H - plinth_h) / 2), bevel=0.003)
    add_bevel_box(f"{name}_SideR", (t, D, H - plinth_h), M["cabinet_body_white"], col, root, location=(W / 2 - t / 2, 0, plinth_h + (H - plinth_h) / 2), bevel=0.003)
    add_bevel_box(f"{name}_Top", (W, D, t), M["cabinet_body_white"], col, root, location=(0, 0, H - t / 2), bevel=0.003)
    add_bevel_box(f"{name}_MidDeck", (W - 2 * t, D - 0.02, t), M["cabinet_body_white"], col, root, location=(0, 0, up_z0), bevel=0.002)
    add_bevel_box(f"{name}_BotDeck", (W - 2 * t, D - 0.02, t), M["cabinet_body_white"], col, root, location=(0, 0, plinth_h + t / 2), bevel=0.002)

    # Lower enclosed double doors (+Y front) with crisp gap seam & metallic handles
    for ds in (-1, 1):
        add_bevel_box(
            f"{name}_LowDoor_{ds}",
            (W * 0.486, 0.020, low_h - 0.024),
            M["cabinet_door_grey"],
            col,
            root,
            location=(ds * W * 0.248, D / 2 - 0.008, plinth_h + low_h / 2),
            bevel=0.003,
        )
        add_bevel_box(
            f"{name}_LowHandle_{ds}",
            (0.012, 0.022, 0.13),
            M["chrome"],
            col,
            root,
            location=(ds * 0.048, D / 2 + 0.010, plinth_h + low_h - 0.16),
            bevel=0.003,
        )

    # Upper interior shelves (3 shelves dividing upper glass cabinet into 4 neat display bays)
    shelf_zs = [up_z0 + 0.36, up_z0 + 0.72, up_z0 + 1.08]
    for sidx, sz in enumerate(shelf_zs):
        add_bevel_box(f"{name}_Shelf_{sidx}", (W - 2 * t, D - 0.06, 0.020), M["cabinet_body_white"], col, root, location=(0, -0.01, sz), bevel=0.002)
    # Center vertical mullion inside upper cabinet
    add_bevel_box(f"{name}_CenterDiv", (0.020, D - 0.06, up_h - 0.02), M["cabinet_body_white"], col, root, location=(0, -0.01, up_z0 + up_h / 2), bevel=0.002)

    # Curated interior lab props (glassware, blue storage bins like Ref 1, colorful reference books like Ref 2!)
    book_mats = [M["book_blue"], M["book_red"], M["book_green"], M["book_amber"], M["book_white"]]
    # Bottom upper shelf (up_z0): Blue storage bins & reference books
    if variant % 2 == 0:
        for bx in (-0.50, -0.22):
            add_bevel_box(f"{name}_BinA_{bx}", (0.22, 0.30, 0.14), M["bin_blue"], col, root, location=(bx, -0.02, up_z0 + 0.08), bevel=0.006)
        for bi in range(8):
            bh = 0.20 + (bi % 3) * 0.03
            add_bevel_box(f"{name}_BookA_{bi}", (0.032, 0.20, bh), book_mats[(bi + variant) % len(book_mats)], col, root, location=(0.14 + bi * 0.042, -0.02, up_z0 + 0.012 + bh / 2), bevel=0.002)
    else:
        for bi in range(9):
            bh = 0.21 + ((bi + 1) % 3) * 0.025
            add_bevel_box(f"{name}_BookB_{bi}", (0.032, 0.20, bh), book_mats[(bi + variant * 2) % len(book_mats)], col, root, location=(-0.58 + bi * 0.040, -0.02, up_z0 + 0.012 + bh / 2), bevel=0.002)
        for bx in (0.24, 0.52):
            add_bevel_box(f"{name}_BinB_{bx}", (0.22, 0.30, 0.14), M["bin_blue"], col, root, location=(bx, -0.02, up_z0 + 0.08), bevel=0.006)

    # Shelf 0 (up_z0 + 0.36): Beakers, conical flasks & reagent bottles
    sz0 = shelf_zs[0] + 0.011
    build_beaker_assembly(f"{name}_DispBeaker1", M, col, root, location=(-0.52, -0.01, sz0), scale=1.05, liq_mat=M["liq_blue"], liq_ratio=0.50)
    build_conical_flask_assembly(f"{name}_DispFlask1", M, col, root, location=(-0.26, -0.01, sz0), scale=1.0, liq_mat=M["liq_teal"])
    build_reagent_bottle(f"{name}_DispReag1", M, col, root, location=(0.24, -0.01, sz0), scale=1.0)
    build_reagent_bottle(f"{name}_DispReag2", M, col, root, location=(0.44, -0.01, sz0), scale=0.92)
    build_beaker_assembly(f"{name}_DispBeaker2", M, col, root, location=(0.60, -0.01, sz0), scale=0.85, liq_mat=M["liq_amber"], liq_ratio=0.45)

    # Shelf 1 (up_z0 + 0.72): Blue storage bins & glassware
    sz1 = shelf_zs[1] + 0.011
    add_bevel_box(f"{name}_BinTop_{variant}", (0.26, 0.30, 0.15), M["bin_blue"], col, root, location=(-0.42, -0.02, sz1 + 0.075), bevel=0.006)
    build_conical_flask_assembly(f"{name}_DispFlask2", M, col, root, location=(0.22, -0.01, sz1), scale=1.05, liq_mat=M["liq_blue"])
    build_beaker_assembly(f"{name}_DispBeaker3", M, col, root, location=(0.48, -0.01, sz1), scale=1.0, liq_mat=M["liq_clear"], liq_ratio=0.4)

    # Shelf 2 (up_z0 + 1.08): Books & clean display vessels
    sz2 = shelf_zs[2] + 0.011
    for bi in range(6):
        bh = 0.20 + (bi % 2) * 0.03
        add_bevel_box(f"{name}_TopBook_{bi}", (0.034, 0.20, bh), book_mats[(bi + 2) % len(book_mats)], col, root, location=(-0.56 + bi * 0.044, -0.02, sz2 + bh / 2), bevel=0.002)
    add_bevel_box(f"{name}_TopBin", (0.28, 0.30, 0.14), M["bin_blue"], col, root, location=(0.38, -0.02, sz2 + 0.07), bevel=0.006)

    # Upper Aluminum-Framed Glass Doors (+Y front)
    for ds in (-1, 1):
        dw = W * 0.486
        dx = ds * W * 0.248
        dz = up_z0 + up_h / 2
        ft = 0.034
        dy = D / 2 - 0.008
        # 4 slim frame bars around clear glass
        add_bevel_box(f"{name}_GlFrmL_{ds}", (ft, 0.020, up_h - 0.02), M["frame_steel_light"], col, root, location=(dx - dw / 2 + ft / 2, dy, dz), bevel=0.002)
        add_bevel_box(f"{name}_GlFrmR_{ds}", (ft, 0.020, up_h - 0.02), M["frame_steel_light"], col, root, location=(dx + dw / 2 - ft / 2, dy, dz), bevel=0.002)
        add_bevel_box(f"{name}_GlFrmT_{ds}", (dw, 0.020, ft), M["frame_steel_light"], col, root, location=(dx, dy, up_z0 + up_h - ft / 2 - 0.01), bevel=0.002)
        add_bevel_box(f"{name}_GlFrmB_{ds}", (dw, 0.020, ft), M["frame_steel_light"], col, root, location=(dx, dy, up_z0 + ft / 2 + 0.01), bevel=0.002)
        # Clear glass pane
        add_uv_plane(f"{name}_GlPane_{ds}", dw - 2 * ft, up_h - 2 * ft - 0.02, M["window_glass"], col, root, location=(dx, dy, dz), rotation=(math.radians(90), 0, math.radians(180)))
        # Handle
        add_bevel_box(f"{name}_UpHandle_{ds}", (0.012, 0.022, 0.14), M["chrome"], col, root, location=(ds * 0.048, dy + 0.018, up_z0 + 0.26), bevel=0.003)

    return root


# =============================================================================
# 5. BUILD COMPLETE CHEMLAB SCENE + LIGHTING + CAMERAS + EXPORTS
# =============================================================================
def build_full_chemlab_scene():
    chem_scene = bpy.data.scenes["ChemLab"]
    M = build_all_materials()

    # Clear all working collections cleanly (leaving original 'Scene' 100% untouched!)
    for cname in [
        "Sample_Prototype",
        "Architecture",
        "Lighting",
        "Equipment_Stations",
        "Equipment_Arms",
        "Equipment_Kits",
        "Equipment_Desk",
        "Equipment_Board",
        "Equipment_Cabinets",
        "Cameras",
    ]:
        _clear_collection(bpy.data.collections[cname])

    col_arch = bpy.data.collections["Architecture"]
    col_light = bpy.data.collections["Lighting"]
    col_st = bpy.data.collections["Equipment_Stations"]
    col_arm = bpy.data.collections["Equipment_Arms"]
    col_kit = bpy.data.collections["Equipment_Kits"]
    col_desk = bpy.data.collections["Equipment_Desk"]
    col_board = bpy.data.collections["Equipment_Board"]
    col_cab = bpy.data.collections["Equipment_Cabinets"]
    col_cam = bpy.data.collections["Cameras"]

    # 1. Room Architecture + Back Wall Accent
    build_architecture(M, col_arch)
    build_back_wall_accent(M, col_arch)

    # 2. 6 Student Lab Stations, 6 Extraction Arms, 6 Glassware Kits
    # Layout: 2 columns (X = -2.10 left, X = +2.10 right) x 3 rows (Y = +2.20, +0.10, -2.00)
    # Central aisle: X in [-0.85, +0.85] (1.70 m wide!)
    station_layout = [
        ("01", -2.10,  2.20, -1, 0),
        ("02",  2.10,  2.20,  1, 1),
        ("03", -2.10,  0.10, -1, 2),
        ("04",  2.10,  0.10,  1, 3),
        ("05", -2.10, -2.00, -1, 4),
        ("06",  2.10, -2.00,  1, 5),
    ]
    for idx_str, sx, sy, side, var in station_layout:
        # Sink placed on inner-aisle end of each station (sink_side = -side)
        build_student_station(f"station_{idx_str}", M, col_st, location=(sx, sy, 0.0), sink_side=-side)
        build_extraction_arm(f"arm_{idx_str}", M, col_arm, location=(sx, sy, 0.0), variant=var, side=side)
        # Glassware kit neatly placed on workspace half of station (offset slightly toward center/outer from sink)
        kit_x = sx + side * 0.24
        build_glassware_kit(f"kit_{idx_str}", M, col_kit, location=(kit_x, sy - 0.02, 0.80), side=side)

    # 3. Teacher Demo Desk (desk_01) & Seewo Interactive Whiteboard (board_01)
    build_teacher_desk("desk_01", M, col_desk, location=(0.0, 4.65, 0.0))
    build_seewo_whiteboard("board_01", M, col_board, location=(0.0, 6.32, 1.78))

    # 4. 4 Back-Wall Teaching Instrument Cabinets (cabinet_01 .. cabinet_04)
    cab_xs = [-2.355, -0.785, 0.785, 2.355]
    for cidx, cx in enumerate(cab_xs):
        build_instrument_cabinet(f"cabinet_0{cidx+1}", M, col_cab, location=(cx, -5.28, 0.0), variant=cidx)

    # 5. Natural Sunlight + Soft Architectural Interior Lighting in Blender EEVEE
    sun_data = bpy.data.lights.new("Sun_Daylight", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.97, 0.92)
    sun_data.angle = math.radians(3.5)
    sun_obj = bpy.data.objects.new("Sun_Daylight", sun_data)
    # Daylight streaming from Right (+X) windows slightly toward front-left
    sun_obj.rotation_euler = (math.radians(52), math.radians(24), math.radians(-110))
    col_light.objects.link(sun_obj)

    for ly in (-2.6, 0.6, 3.8):
        adata = bpy.data.lights.new(f"CeilArea_{ly}", type="AREA")
        adata.shape = "RECTANGLE"
        adata.size = 4.6
        adata.size_y = 2.4
        adata.energy = 115.0
        adata.color = (0.97, 0.985, 1.0)
        aobj = bpy.data.objects.new(f"CeilArea_{ly}", adata)
        aobj.location = (0.0, ly, 3.38)
        col_light.objects.link(aobj)

    # World soft sky ambient
    if chem_scene.world is None:
        chem_scene.world = bpy.data.worlds.new("ChemLab_World")
    chem_scene.world.use_nodes = True
    bg = chem_scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.88, 0.92, 0.97, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    # 6. Entry Camera (后排中轴略偏右、高约 1.6 m，朝向教师演示台与希沃交互白板)
    cam_data = bpy.data.cameras.new("Cam_Entry")
    cam_data.lens = 26.0
    cam_obj = bpy.data.objects.new("Cam_Entry", cam_data)
    cam_obj.location = Vector((0.38, -3.72, 1.60))
    aim = Vector((0.0, 6.32, 1.48)) - cam_obj.location
    cam_obj.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    col_cam.objects.link(cam_obj)
    chem_scene.camera = cam_obj

    # Frame the boss's live ChemLab Blender window nicely on the full lab!
    for w in bpy.context.window_manager.windows:
        if w.scene == chem_scene:
            for area in w.screen.areas:
                if area.type == "VIEW_3D":
                    space = area.spaces.active
                    space.lens = 28.0
                    rv3d = space.region_3d
                    rv3d.view_perspective = "CAMERA"
                    break

    return chem_scene


def export_all_glbs_and_blend():
    """Save editable chem_lab.blend and export optimized chem_lab.glb + standalone close-up instrument GLBs."""
    chem_scene = bpy.data.scenes["ChemLab"]
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    blend_path = os.path.join(base_dir, "blender", "chem_lab.blend")
    models_dir = os.path.join(base_dir, "models")
    os.makedirs(models_dir, exist_ok=True)
    main_glb = os.path.join(models_dir, "chem_lab.glb")

    # Save a copy of the .blend file without overwriting/dirtying any unrelated user file
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, copy=True)

    # Export ChemLab scene to glTF Binary (.glb) using window override bound to ChemLab
    chem_win = next((w for w in bpy.context.window_manager.windows if w.scene == chem_scene), None)
    override_kw = {"window": chem_win, "scene": chem_scene} if chem_win else {"scene": chem_scene}

    with bpy.context.temp_override(**override_kw):
        # Select all mesh & empty objects inside ChemLab (excluding Cameras and Lights so Three.js owns lighting cleanly)
        for obj in chem_scene.objects:
            obj.select_set(obj.type in ("MESH", "EMPTY"))
        bpy.ops.export_scene.gltf(
            filepath=main_glb,
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_yup=True,
        )

    # Also export on-demand high-detail closeup instrument GLBs (rack, beaker, flask, retort, arm)
    closeup_specs = [
        ("closeup_rack.glb", lambda M, c: build_test_tube_rack_assembly("closeup_rack", M, c)),
        ("closeup_beaker.glb", lambda M, c: build_beaker_assembly("closeup_beaker", M, c, scale=1.25, liq_mat=M["liq_blue"], liq_ratio=0.58)),
        ("closeup_flask.glb", lambda M, c: build_conical_flask_assembly("closeup_flask", M, c, scale=1.18, liq_mat=M["liq_teal"])),
        ("closeup_retort.glb", lambda M, c: build_retort_stand_assembly("closeup_retort", M, c)),
    ]
    M = build_all_materials()
    tmp_col = bpy.data.collections.new("TmpCloseupExport")
    chem_scene.collection.children.link(tmp_col)
    exported = {"main_glb": main_glb, "blend_path": blend_path, "closeups": {}}
    try:
        for fname, builder in closeup_specs:
            _clear_collection(tmp_col)
            builder(M, tmp_col)
            out_p = os.path.join(models_dir, fname)
            with bpy.context.temp_override(**override_kw):
                for obj in chem_scene.objects:
                    obj.select_set(False)
                for obj in tmp_col.objects:
                    obj.select_set(True)
                bpy.ops.export_scene.gltf(
                    filepath=out_p,
                    export_format="GLB",
                    use_selection=True,
                    export_apply=True,
                    export_texcoords=True,
                    export_normals=True,
                    export_materials="EXPORT",
                    export_image_format="AUTO",
                    export_yup=True,
                )
            exported["closeups"][fname] = os.path.getsize(out_p)
    finally:
        _clear_collection(tmp_col)
        chem_scene.collection.children.unlink(tmp_col)
        bpy.data.collections.remove(tmp_col)

    exported["main_glb_bytes"] = os.path.getsize(main_glb)
    exported["blend_bytes"] = os.path.getsize(blend_path)
    return exported
