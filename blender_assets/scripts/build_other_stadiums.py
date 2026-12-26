"""
Blender Procedural PBR Stadium Pipeline for the 3 Non-Circular Arenas:
  1. twin_valley  (∞ 双核裂谷)  -> assets/models/maps/twin_valley_stadium.glb
  2. hex_wave     (✦ 六芒星波纹) -> assets/models/maps/hex_wave_stadium.glb
  3. quad_dome    (❖ 四叶丘陵)  -> assets/models/maps/quad_dome_stadium.glb

Exact Shared Coordinate System: 1 mm in Blender = 1.0 Game Unit (STADIUM_GLB_SCALE = 1000.0).
Every boundR(th), heightZ(x, y), gap, springPad, and crystal matches beyblade_duel_3d.html 1:1.

Compatible with Blender 4.0.x and 5.x (uses safe Principled BSDF socket fallbacks and force_up=True
so single-sided sculpted bowls never have downward normals).
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

MM = 0.001

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(
    os.path.join(_SCRIPT_DIR, "..", "..")
)
BLEND_OUT = os.path.join(WORKSPACE, "blender_assets", "other_3_stadiums.blend")
RENDER_DIR = os.path.join(WORKSPACE, "blender_assets", "renders")
MAPS_DIR = os.path.join(WORKSPACE, "assets", "models", "maps")

os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(MAPS_DIR, exist_ok=True)

SKIP_RENDERS = os.environ.get("BEYBLADE_SKIP_RENDERS") == "1"


# ==============================================================================
# SHARED EXACT GEOMETRY DEFINITIONS (1:1 identical to beyblade_duel_3d.html!)
# ==============================================================================
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def angle_diff(a, b):
    d = a - b
    while d > math.pi:
        d -= 2.0 * math.pi
    while d < -math.pi:
        d += 2.0 * math.pi
    return d


def twin_bound_r(th):
    return 395.0 * (0.77 + 0.23 * math.cos(2.0 * th))


def twin_height_z(x, y):
    r = math.hypot(x, y)
    th = math.atan2(y, x)
    R = twin_bound_r(th)
    u = clamp(r / R, 0.0, 1.08)
    outer_bowl = 54.0 * (u ** 2.1)
    center_ridge = 28.0 * math.exp(-(x * x) / (95.0 * 95.0)) * math.exp(-(y * y) / (220.0 * 220.0))
    dx_l = x + 172.0
    dx_r = x - 172.0
    twin_pits = -15.0 * (
        math.exp(-(dx_l * dx_l + y * y) / (118.0 * 118.0))
        + math.exp(-(dx_r * dx_r + y * y) / (118.0 * 118.0))
    )
    return outer_bowl + center_ridge + twin_pits


def hex_bound_r(th):
    return 388.0 * (0.87 + 0.13 * math.cos(6.0 * th))


def hex_height_z(x, y):
    r = math.hypot(x, y)
    th = math.atan2(y, x)
    R = hex_bound_r(th)
    u = clamp(r / R, 0.0, 1.08)
    outer_bowl = 52.0 * (u ** 2.05)
    waves = 15.0 * math.sin(r / 44.0 - 0.5) * clamp(1.0 - (u ** 2.8), 0.0, 1.0)
    star_ribs = 12.0 * math.cos(6.0 * th) * math.sin(math.pi * clamp(u, 0.0, 1.0))
    return outer_bowl + waves + star_ribs


def quad_bound_r(th):
    return 386.0 * (0.83 + 0.17 * math.cos(4.0 * th))


def quad_height_z(x, y):
    r = math.hypot(x, y)
    th = math.atan2(y, x)
    R = quad_bound_r(th)
    u = clamp(r / R, 0.0, 1.08)
    outer_bowl = 58.0 * (u ** 2.15)
    center_dome = 34.0 * math.exp(-(r * r) / (108.0 * 108.0))
    clover_valleys = -11.0 * math.cos(4.0 * th) * math.sin(math.pi * clamp(u, 0.0, 1.0))
    return outer_bowl + center_dome + clover_valleys


STADIUM_SPECS = [
    {
        "id": "twin_valley",
        "name": "Twin_Valley_Stadium",
        "bound_r": twin_bound_r,
        "height_z": twin_height_z,
        "gaps": [(math.pi * 0.5, 0.24), (-math.pi * 0.5, 0.24)],
        "spring_pads": [(-202.0, 86.0, 34.0), (202.0, -86.0, 34.0)],
        "crystals": [(0.0, 92.0, 22.0), (0.0, -92.0, 22.0)],
        "palette": {
            "deck": (0.19, 0.25, 0.34),
            "inner": (0.12, 0.17, 0.26),
            "hull": (0.11, 0.15, 0.22),
            "trim": (0.36, 0.44, 0.54),
            "rail": (0.14, 0.86, 1.00),
            "accent": (1.00, 0.52, 0.16),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 18,
        "buttress_count": 12,
        "hero_cam": ((-0.58, -1.12, 0.72), (0.0, 0.0, 0.02), 40.0),
    },
    {
        "id": "hex_wave",
        "name": "Hex_Wave_Stadium",
        "bound_r": hex_bound_r,
        "height_z": hex_height_z,
        "gaps": [(0.0, 0.23), (math.pi, 0.23)],
        "spring_pads": [(-164.0, 124.0, 34.0), (164.0, -124.0, 34.0)],
        "crystals": [(0.0, 172.0, 22.0), (0.0, -172.0, 22.0)],
        "palette": {
            "deck": (0.20, 0.24, 0.35),
            "inner": (0.15, 0.18, 0.28),
            "hull": (0.12, 0.14, 0.22),
            "trim": (0.62, 0.50, 0.30),
            "rail": (0.30, 0.88, 1.00),
            "accent": (0.76, 0.42, 1.00),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 20,
        "buttress_count": 12,
        "hero_cam": ((-0.56, -1.10, 0.74), (0.0, 0.0, 0.025), 40.0),
    },
    {
        "id": "quad_dome",
        "name": "Quad_Dome_Stadium",
        "bound_r": quad_bound_r,
        "height_z": quad_height_z,
        "gaps": [(math.pi * 0.25, 0.22), (-math.pi * 0.75, 0.22)],
        "spring_pads": [(-24.0, 195.0, 34.0), (24.0, -195.0, 34.0)],
        "crystals": [(-135.0, 130.0, 22.0), (135.0, -130.0, 22.0)],
        "palette": {
            "deck": (0.17, 0.26, 0.31),
            "inner": (0.12, 0.20, 0.26),
            "hull": (0.10, 0.16, 0.20),
            "trim": (0.48, 0.56, 0.52),
            "rail": (0.20, 0.94, 0.62),
            "accent": (0.98, 0.78, 0.20),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 18,
        "buttress_count": 12,
        "hero_cam": ((-0.56, -1.10, 0.74), (0.0, 0.0, 0.025), 40.0),
    },
]


# ==============================================================================
# BLENDER HELPERS
# ==============================================================================
def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for lgt in list(bpy.data.lights):
        bpy.data.lights.remove(lgt)


def get_col(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def set_bsdf(bsdf, names, value):
    if isinstance(names, str):
        names = [names]
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return


def make_mat(name, color, metallic=0.75, roughness=0.30, coat=0.14, emission=None, emission_str=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    set_bsdf(bsdf, "Base Color", (*color, 1.0))
    set_bsdf(bsdf, "Metallic", metallic)
    set_bsdf(bsdf, "Roughness", roughness)
    set_bsdf(bsdf, ["Coat Weight", "Clearcoat"], coat)
    set_bsdf(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.14)
    if emission is not None and emission_str > 0.0:
        set_bsdf(bsdf, ["Emission Color", "Emission"], (*emission, 1.0))
        set_bsdf(bsdf, "Emission Strength", emission_str)
    return mat


def make_palette_mats(prefix, pal):
    return {
        "deck": make_mat(f"{prefix}_Deck", pal["deck"], metallic=0.78, roughness=0.30, coat=0.16),
        "inner": make_mat(f"{prefix}_Inner", pal["inner"], metallic=0.82, roughness=0.26, coat=0.20),
        "hull": make_mat(f"{prefix}_Hull", pal["hull"], metallic=0.70, roughness=0.38, coat=0.08),
        "trim": make_mat(f"{prefix}_Trim", pal["trim"], metallic=0.88, roughness=0.22, coat=0.24),
        "rail": make_mat(f"{prefix}_Rail", pal["rail"], metallic=0.12, roughness=0.16, emission=pal["rail"], emission_str=2.6),
        "accent": make_mat(f"{prefix}_Accent", pal["accent"], metallic=0.15, roughness=0.16, emission=pal["accent"], emission_str=2.6),
        "hazard": make_mat(f"{prefix}_Hazard", pal["hazard"], metallic=0.10, roughness=0.20, emission=pal["hazard"], emission_str=3.0),
    }


def finish_obj(bm, name, mat, col, smooth_deg=42.0, force_up=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if force_up and len(bm.faces) > 0:
        bm.normal_update()
        avg_nz = sum(f.normal.z for f in bm.faces) / len(bm.faces)
        if avg_nz < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth_deg < 179.0:
        es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(smooth_deg)
    return obj


def apply_and_join(objs, final_name, col):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        for mod in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = final_name
    joined.data.name = final_name + "_Mesh"
    if joined.name not in col.objects:
        col.objects.link(joined)
    return joined


def in_gap(angle, gaps, margin=0.0):
    for ga, hw in gaps:
        if abs(angle_diff(angle, ga)) < (hw - margin):
            return True
    return False


def add_surface_ring_strip(bm, bound_r, height_z, u_center, half_u, segs, z_off=0.75, filter_fn=None):
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        am = 0.5 * (a0 + a1)
        if filter_fn and not filter_fn(am):
            continue
        R0, R1 = bound_r(a0), bound_r(a1)
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        ua = max(0.01, u_center - half_u)
        ub = min(1.01, u_center + half_u)
        pts = [
            (c0 * R0 * ua, s0 * R0 * ua),
            (c0 * R0 * ub, s0 * R0 * ub),
            (c1 * R1 * ub, s1 * R1 * ub),
            (c1 * R1 * ua, s1 * R1 * ua),
        ]
        vs = [bm.verts.new((x * MM, y * MM, (height_z(x, y) + z_off) * MM)) for x, y in pts]
        bm.faces.new(vs)


def add_circle_ring(bm, cx, cy, r_in, r_out, height_z, segs=36, z_off=0.9):
    v_in = []
    v_out = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        xi, yi = cx + r_in * math.cos(a), cy + r_in * math.sin(a)
        xo, yo = cx + r_out * math.cos(a), cy + r_out * math.sin(a)
        v_in.append(bm.verts.new((xi * MM, yi * MM, (height_z(xi, yi) + z_off) * MM)))
        v_out.append(bm.verts.new((xo * MM, yo * MM, (height_z(xo, yo) + z_off) * MM)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((v_in[i], v_out[i], v_out[ni], v_in[ni]))


def add_radial_strut_band(bm, bound_r, height_z, angle, width_mm, u0=0.08, u1=0.96, steps=10, z_off=0.8):
    ca, sa = math.cos(angle), math.sin(angle)
    nx, ny = -sa, ca
    R = bound_r(angle)
    rows = []
    for k in range(steps + 1):
        u = u0 + (u1 - u0) * (k / steps)
        rx, ry = ca * R * u, sa * R * u
        xl, yl = rx + nx * width_mm * 0.5, ry + ny * width_mm * 0.5
        xr, yr = rx - nx * width_mm * 0.5, ry - ny * width_mm * 0.5
        rows.append((
            bm.verts.new((xl * MM, yl * MM, (height_z(xl, yl) + z_off) * MM)),
            bm.verts.new((xr * MM, yr * MM, (height_z(xr, yr) + z_off) * MM)),
        ))
    for k in range(steps):
        bm.faces.new((rows[k][0], rows[k + 1][0], rows[k + 1][1], rows[k][1]))


# ==============================================================================
# BUILD STADIUM FROM SPEC
# ==============================================================================
def build_stadium_meshes(spec, mats, col):
    parts = []
    sid = spec["id"]
    bound_r = spec["bound_r"]
    height_z = spec["height_z"]
    gaps = spec["gaps"]
    segs = spec["segs"]
    rings = spec["rings"]

    # 1. Main Sculpted Bowl (inner band + outer band for two-tone PBR contrast)
    split_u = 0.56
    for band_name, u_start, u_end, n_r, mat_key in [
        (f"{sid}_InnerBowl", 0.0, split_u, rings // 2, "inner"),
        (f"{sid}_OuterDeck", split_u, 1.01, rings - rings // 2, "deck"),
    ]:
        bm = bmesh.new()
        grid = []
        for ri in range(n_r + 1):
            u = u_start + (u_end - u_start) * (ri / n_r)
            ring = []
            for si in range(segs):
                a = 2.0 * math.pi * si / segs
                R = bound_r(a)
                x = math.cos(a) * R * u
                y = math.sin(a) * R * u
                z = height_z(x, y)
                ring.append(bm.verts.new((x * MM, y * MM, z * MM)))
            grid.append(ring)
        for ri in range(n_r):
            for si in range(segs):
                nsi = (si + 1) % segs
                if ri == 0 and u_start == 0.0:
                    bm.faces.new((grid[0][si], grid[1][si], grid[1][nsi]))
                else:
                    bm.faces.new((grid[ri][si], grid[ri + 1][si], grid[ri + 1][nsi], grid[ri][nsi]))
        parts.append(finish_obj(bm, band_name, mats[mat_key], col, smooth_deg=48.0, force_up=True))

    # 2. Outer Flange, Hull Skirt, Bumper Walls & Gap Hazard Thresholds
    bm_hull = bmesh.new()
    bm_trim = bmesh.new()
    bm_rail = bmesh.new()
    bm_haz = bmesh.new()
    h_wall = 38.0
    for si in range(segs):
        a0 = 2.0 * math.pi * si / segs
        a1 = 2.0 * math.pi * (si + 1) / segs
        am = 0.5 * (a0 + a1)
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        R0, R1 = bound_r(a0), bound_r(a1)
        z0 = height_z(c0 * R0, s0 * R0)
        z1 = height_z(c1 * R1, s1 * R1)

        if in_gap(am, gaps):
            # Crimson knockout abyss ledge
            pts_top = [
                (c0 * (R0 - 6.0), s0 * (R0 - 6.0), z0 + 2.5),
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 + 2.5),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 + 2.5),
                (c1 * (R1 - 6.0), s1 * (R1 - 6.0), z1 + 2.5),
            ]
            bm_haz.faces.new([bm_haz.verts.new((x * MM, y * MM, z * MM)) for x, y, z in pts_top])
            pts_lip = [
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 - 12.0),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 - 12.0),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 + 2.5),
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 + 2.5),
            ]
            bm_haz.faces.new([bm_haz.verts.new((x * MM, y * MM, z * MM)) for x, y, z in pts_lip])
            continue

        # Exterior armored flange & tapered hull skirt
        f_pts = [
            (c0 * R0, s0 * R0, z0 + 2.0),
            (c0 * (R0 + 36.0), s0 * (R0 + 36.0), z0 + 2.0),
            (c1 * (R1 + 36.0), s1 * (R1 + 36.0), z1 + 2.0),
            (c1 * R1, s1 * R1, z1 + 2.0),
        ]
        bm_hull.faces.new([bm_hull.verts.new((x * MM, y * MM, z * MM)) for x, y, z in f_pts])
        skirt_pts = [
            (c0 * (R0 + 36.0), s0 * (R0 + 36.0), z0 + 2.0),
            (c0 * (R0 + 18.0), s0 * (R0 + 18.0), z0 - 44.0),
            (c1 * (R1 + 18.0), s1 * (R1 + 18.0), z1 - 44.0),
            (c1 * (R1 + 36.0), s1 * (R1 + 36.0), z1 + 2.0),
        ]
        bm_hull.faces.new([bm_hull.verts.new((x * MM, y * MM, z * MM)) for x, y, z in skirt_pts])

        # Raised Bumper Wall (inner face + thick outer cap + outer wall)
        w_in = R0 + 1.0
        w_in1 = R1 + 1.0
        w_out = R0 + 19.0
        w_out1 = R1 + 19.0
        # Top cap
        bm_trim.faces.new([
            bm_trim.verts.new((c0 * w_in * MM, s0 * w_in * MM, (z0 + h_wall) * MM)),
            bm_trim.verts.new((c0 * w_out * MM, s0 * w_out * MM, (z0 + h_wall) * MM)),
            bm_trim.verts.new((c1 * w_out1 * MM, s1 * w_out1 * MM, (z1 + h_wall) * MM)),
            bm_trim.verts.new((c1 * w_in1 * MM, s1 * w_in1 * MM, (z1 + h_wall) * MM)),
        ])
        # Inner bounce wall
        bm_hull.faces.new([
            bm_hull.verts.new((c1 * w_in1 * MM, s1 * w_in1 * MM, z1 * MM)),
            bm_hull.verts.new((c0 * w_in * MM, s0 * w_in * MM, z0 * MM)),
            bm_hull.verts.new((c0 * w_in * MM, s0 * w_in * MM, (z0 + h_wall) * MM)),
            bm_hull.verts.new((c1 * w_in1 * MM, s1 * w_in1 * MM, (z1 + h_wall) * MM)),
        ])
        # Outer armor wall
        bm_hull.faces.new([
            bm_hull.verts.new((c0 * w_out * MM, s0 * w_out * MM, z0 * MM)),
            bm_hull.verts.new((c1 * w_out1 * MM, s1 * w_out1 * MM, z1 * MM)),
            bm_hull.verts.new((c1 * w_out1 * MM, s1 * w_out1 * MM, (z1 + h_wall) * MM)),
            bm_hull.verts.new((c0 * w_out * MM, s0 * w_out * MM, (z0 + h_wall) * MM)),
        ])

        # Glowing inner energy rail strip
        ri0 = R0 - 0.4
        ri1 = R1 - 0.4
        ro0 = R0 + 3.0
        ro1 = R1 + 3.0
        bm_rail.faces.new([
            bm_rail.verts.new((c1 * ri1 * MM, s1 * ri1 * MM, (z1 + 14.0) * MM)),
            bm_rail.verts.new((c0 * ri0 * MM, s0 * ri0 * MM, (z0 + 14.0) * MM)),
            bm_rail.verts.new((c0 * ri0 * MM, s0 * ri0 * MM, (z0 + 21.5) * MM)),
            bm_rail.verts.new((c1 * ri1 * MM, s1 * ri1 * MM, (z1 + 21.5) * MM)),
        ])
        bm_rail.faces.new([
            bm_rail.verts.new((c0 * ri0 * MM, s0 * ri0 * MM, (z0 + 21.5) * MM)),
            bm_rail.verts.new((c0 * ro0 * MM, s0 * ro0 * MM, (z0 + 21.5) * MM)),
            bm_rail.verts.new((c1 * ro1 * MM, s1 * ro1 * MM, (z1 + 21.5) * MM)),
            bm_rail.verts.new((c1 * ri1 * MM, s1 * ri1 * MM, (z1 + 21.5) * MM)),
        ])

    # 3. Structural Exterior Buttresses (skips gaps)
    n_but = spec["buttress_count"]
    for bi in range(n_but):
        ang = (2.0 * math.pi * bi) / n_but + (math.pi / n_but if sid == "twin_valley" else 0.0)
        if in_gap(ang, gaps, margin=-0.06):
            continue
        R = bound_r(ang)
        z_rim = height_z(math.cos(ang) * R, math.sin(ang) * R)
        hw = 0.032
        p_in = R + 16.0
        p_out = R + 42.0
        z_bot = z_rim - 38.0
        z_top = z_rim + h_wall + 5.0
        c_m, s_m = math.cos(ang - hw), math.sin(ang - hw)
        c_p, s_p = math.cos(ang + hw), math.sin(ang + hw)
        v = [
            bm_trim.verts.new((c_m * p_in * MM, s_m * p_in * MM, z_bot * MM)),
            bm_trim.verts.new((c_p * p_in * MM, s_p * p_in * MM, z_bot * MM)),
            bm_trim.verts.new((c_p * p_out * MM, s_p * p_out * MM, z_bot * MM)),
            bm_trim.verts.new((c_m * p_out * MM, s_m * p_out * MM, z_bot * MM)),
            bm_trim.verts.new((c_m * p_in * MM, s_m * p_in * MM, z_top * MM)),
            bm_trim.verts.new((c_p * p_in * MM, s_p * p_in * MM, z_top * MM)),
            bm_trim.verts.new((c_p * p_out * MM, s_p * p_out * MM, (z_top - 12.0) * MM)),
            bm_trim.verts.new((c_m * p_out * MM, s_m * p_out * MM, (z_top - 12.0) * MM)),
        ]
        bm_trim.faces.new((v[0], v[3], v[2], v[1]))
        bm_trim.faces.new((v[4], v[5], v[6], v[7]))
        bm_trim.faces.new((v[1], v[2], v[6], v[5]))
        bm_trim.faces.new((v[2], v[3], v[7], v[6]))
        bm_trim.faces.new((v[3], v[0], v[4], v[7]))
        bm_trim.faces.new((v[0], v[1], v[5], v[4]))

    # 4. Signature Arena-Specific Surface Neon Rings & Trim Details
    bm_accent = bmesh.new()
    # Shared contour ring separating inner bowl & outer deck
    add_surface_ring_strip(bm_accent, bound_r, height_z, split_u, 0.011, segs, z_off=0.85)
    add_surface_ring_strip(bm_rail, bound_r, height_z, 0.84, 0.008, segs, z_off=0.85)

    if sid == "twin_valley":
        # Twin crater target rings at x = ±172
        for cx in (-172.0, 172.0):
            add_circle_ring(bm_rail, cx, 0.0, 82.0, 90.0, height_z, segs=36, z_off=0.95)
            add_circle_ring(bm_accent, cx, 0.0, 38.0, 44.0, height_z, segs=28, z_off=0.95)
        # Central energy saddle spine along Y-axis
        for side in (-1.0, 1.0):
            add_radial_strut_band(bm_accent, bound_r, height_z, side * math.pi * 0.5, 10.0, u0=0.05, u1=0.84, steps=10, z_off=1.0)
    elif sid == "hex_wave":
        # 6-point star ridge energy ribs + wave contour crest rings
        for k in range(6):
            add_radial_strut_band(bm_accent, bound_r, height_z, k * math.pi / 3.0, 8.0, u0=0.14, u1=0.92, steps=12, z_off=0.95)
        add_surface_ring_strip(bm_rail, bound_r, height_z, 0.34, 0.009, segs, z_off=0.95)
        add_circle_ring(bm_accent, 0.0, 0.0, 44.0, 52.0, height_z, segs=36, z_off=0.95)
    elif sid == "quad_dome":
        # Central chrome-gold dome halo + 4 orbital clover valley arcs
        add_circle_ring(bm_accent, 0.0, 0.0, 56.0, 66.0, height_z, segs=40, z_off=1.0)
        add_circle_ring(bm_rail, 0.0, 0.0, 102.0, 110.0, height_z, segs=44, z_off=0.95)
        for k in range(4):
            ang = k * math.pi * 0.5
            vx, vy = math.cos(ang) * 208.0, math.sin(ang) * 208.0
            add_circle_ring(bm_rail, vx, vy, 34.0, 40.0, height_z, segs=24, z_off=0.95)
            add_radial_strut_band(bm_accent, bound_r, height_z, ang + math.pi * 0.25, 7.5, u0=0.22, u1=0.88, steps=10, z_off=0.9)

    # 5. Machined Sockets for Spring Pads & Energy Crystals (exact coords from MAPS!)
    for px, py, prad in spec["spring_pads"]:
        add_circle_ring(bm_trim, px, py, prad * 0.92, prad * 1.18, height_z, segs=24, z_off=0.7)
        add_circle_ring(bm_rail, px, py, prad * 1.18, prad * 1.28, height_z, segs=24, z_off=0.8)
    for cx, cy, crad in spec["crystals"]:
        add_circle_ring(bm_trim, cx, cy, crad * 0.85, crad * 1.26, height_z, segs=20, z_off=0.7)
        add_circle_ring(bm_accent, cx, cy, crad * 1.26, crad * 1.42, height_z, segs=20, z_off=0.8)

    parts.append(finish_obj(bm_hull, f"{sid}_HullWalls", mats["hull"], col, smooth_deg=38.0))
    parts.append(finish_obj(bm_trim, f"{sid}_ArmorTrim", mats["trim"], col, smooth_deg=34.0))
    parts.append(finish_obj(bm_rail, f"{sid}_NeonRails", mats["rail"], col, smooth_deg=45.0, force_up=True))
    parts.append(finish_obj(bm_accent, f"{sid}_NeonAccents", mats["accent"], col, smooth_deg=45.0, force_up=True))
    parts.append(finish_obj(bm_haz, f"{sid}_GapHazards", mats["hazard"], col, smooth_deg=34.0, force_up=True))

    return apply_and_join(parts, spec["name"], col)


# ==============================================================================
# STUDIO LIGHTING & CYCLES PREVIEW
# ==============================================================================
def setup_studio(col_studio):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 960
    scene.render.resolution_y = 600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.015, 0.022, 0.042, 1.0)
    wb.inputs["Strength"].default_value = 0.85
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    def add_area(name, loc, target, energy, sx, sy, col_rgb):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = col_rgb
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        col_studio.objects.link(lo)

    tc = (0.0, 0.0, 0.02)
    add_area("Key", (-0.70, -0.80, 0.95), tc, 22.0, 1.1, 0.7, (1.0, 0.98, 0.95))
    add_area("Rim", (0.75, 0.78, 0.72), tc, 18.0, 1.0, 0.6, (0.65, 0.88, 1.0))
    add_area("Fill", (0.80, -0.68, 0.50), tc, 10.0, 0.9, 0.6, (0.85, 0.92, 1.0))

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 40.0
    cd.clip_start = 0.01
    cd.clip_end = 15.0
    co = bpy.data.objects.new("Cam", cd)
    col_studio.objects.link(co)
    scene.camera = co
    return co


def aim(cam, loc, target, lens=40.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def main():
    clear_scene()
    col_studio = get_col("Studio_Rig")
    cam = setup_studio(col_studio)

    only = set(os.environ.get("BEYBLADE_ONLY", "").split(",")) - {""}
    built_objs = []

    for spec in STADIUM_SPECS:
        if only and spec["id"] not in only:
            continue
        col_arena = get_col(f"Arena_{spec['id']}")
        mats = make_palette_mats(spec["id"], spec["palette"])
        stadium = build_stadium_meshes(spec, mats, col_arena)
        built_objs.append((spec, stadium))
        print(f"=== BUILT {spec['id']}: polys={len(stadium.data.polygons)} ===")

        # Export GLB
        bpy.ops.object.select_all(action="DESELECT")
        stadium.select_set(True)
        bpy.context.view_layer.objects.active = stadium
        out_glb = os.path.join(MAPS_DIR, f"{spec['id']}_stadium.glb")
        bpy.ops.export_scene.gltf(
            filepath=out_glb,
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_normals=True,
            export_materials="EXPORT",
            export_yup=True,
        )
        print(f"    exported -> {out_glb}")

        # Hide while rendering other arenas so they don't overlap in the .blend
        if not SKIP_RENDERS:
            for _, other in built_objs:
                other.hide_render = True
            stadium.hide_render = False
            loc, tgt, lens = spec["hero_cam"]
            aim(cam, loc, tgt, lens=lens)
            bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, f"{spec['id']}_hero.png")
            bpy.ops.render.render(write_still=True)

    # Restore visibility cleanly & place arenas side-by-side inside the .blend for inspection
    for idx, (spec, obj) in enumerate(built_objs):
        obj.hide_render = False
        obj.location.x = idx * 1.15
    if built_objs:
        bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"=== DONE: {len(built_objs)} STADIUMS EXPORTED ===")


if __name__ == "__main__":
    main()
