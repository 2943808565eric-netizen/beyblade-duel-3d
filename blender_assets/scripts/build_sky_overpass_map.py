"""
Blender 5.3 Lean, Zero-Overlap Dual-Tier "Sky Overpass" Beyblade Stadium (立交天桥盘 v2)
Exact Shared Coordinate System: 1 mm in Blender = 1.0 Game Unit (STADIUM_GLB_SCALE = 1000.0).

Key v2 Engineering Fixes:
  - True OPEN 234-deg Upper C-Horseshoe (-38 deg .. +196 deg) — ZERO overlap with Ramp_Up or Ramp_Down!
  - Edge-to-edge Bezier Ramp_Up (P3 exact match to +196 deg end) & Ramp_Down (Q0 exact match to -38 deg end,
    Q3 exact match to z_lower_main pit elevation!).
  - Lower Outer Wall skips [52 deg .. 150 deg] around C0 so NO wall slices across Under-Bridge Bay or Ramp_Up!
  - Slimmed Buff Pads: 13 crowded pads -> 5 clean, high-impact tactical pads (1 per element)!
  - Lean WebGL-friendly mesh (~7.5k-9.5k tris) with clean outward normals for fast backface culling.
"""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

MM = 0.001

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
BLEND_OUT = os.path.join(WORKSPACE, "blender_assets", "sky_overpass_stadium.blend")
RENDER_DIR = os.path.join(WORKSPACE, "blender_assets", "renders")
GLB_OUT = os.path.join(WORKSPACE, "assets", "models", "maps", "sky_overpass_stadium.glb")

os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)


# ==============================================================================
# SHARED EXACT GEOMETRY CONSTANTS (identical 1:1 to beyblade_duel_3d.html!)
# ==============================================================================
C0_X, C0_Y = 0.0, -70.0
R0 = 315.0
R_PIT = 148.0

C1_X, C1_Y = 24.0, 148.0
R_UNDER = 150.0
Z_UNDER = 28.0
R1_IN = 96.0
R1_OUT = 216.0
R1_MID = 0.5 * (R1_IN + R1_OUT)  # 156.0
UPPER_ANG_MIN_DEG = -38.0
UPPER_ANG_MAX_DEG = 196.0


def z_lower_main(r0):
    if r0 <= R_PIT:
        u = r0 / R_PIT
        return -30.0 + 54.0 * (u * u)
    u = max(0.0, min(1.0, (r0 - R_PIT) / (R0 - R_PIT)))
    return 24.0 + 26.0 * (u ** 1.6)


def z_upper(r1):
    u = max(0.0, min(1.0, (r1 - R1_IN) / (R1_OUT - R1_IN)))
    return 134.0 + 16.0 * (u ** 1.4)


# Exact horseshoe endpoint midpoints (r1 = 156, z ≈ 140.0)
Z_UP_MID = z_upper(R1_MID)  # ~140.06
P3_EXACT = (
    C1_X + R1_MID * math.cos(math.radians(UPPER_ANG_MAX_DEG)),
    C1_Y + R1_MID * math.sin(math.radians(UPPER_ANG_MAX_DEG)),
    Z_UP_MID,
)
Q0_EXACT = (
    C1_X + R1_MID * math.cos(math.radians(UPPER_ANG_MIN_DEG)),
    C1_Y + R1_MID * math.sin(math.radians(UPPER_ANG_MIN_DEG)),
    Z_UP_MID,
)

# Exact pit exit elevation at Q3 = (108, -22)
Q3_X, Q3_Y = 108.0, -22.0
Q3_Z = z_lower_main(math.hypot(Q3_X - C0_X, Q3_Y - C0_Y))

RAMP_UP_PTS = [
    (-222.0, -48.0, 34.0),
    (-218.0,  16.0, 68.0),
    (-146.0,  52.0, 114.0),
    P3_EXACT,
]
RAMP_UP_HW = 58.0

RAMP_DN_PTS = [
    Q0_EXACT,
    (128.0,  18.0, 96.0),
    (116.0,  -4.0, 46.0),
    (Q3_X, Q3_Y, Q3_Z),
]
RAMP_DN_HW = 54.0

# Lower Knockout Gaps around C0 (rad, halfWidth)
LOWER_GAPS = [
    (2.83, 0.20),   # Front-left U-cutout dip (~162 deg)
    (-0.56, 0.20),  # Front-right dip (~-32 deg)
]

# Lower wall skip arc around C0 (completely clear of Under-Bridge Bay & Ramp_Up!)
LOWER_WALL_SKIP_DEG_MIN = 52.0
LOWER_WALL_SKIP_DEG_MAX = 150.0

# Slimmed 5 Tactical Buff Pads (1 per element, wide open uncluttered deck!)
BUFF_PADS = [
    ( -78.0,  268.0, 1, "lightning"),  # Upper-left sky-loop
    (  78.0,  294.0, 1, "flame"),      # Upper rear-right peak
    (-176.0, -214.0, 0, "shield"),     # Lower front-left outer track
    ( 176.0, -214.0, 0, "gear"),       # Lower front-right outer track
    (  24.0,  148.0, 0, "vortex"),     # Directly beneath upper sky-hole
]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def angle_diff(a, b):
    d = a - b
    while d > math.pi:
        d -= 2.0 * math.pi
    while d < -math.pi:
        d += 2.0 * math.pi
    return d


def bezier3(pts, t):
    u = 1.0 - t
    c0, c1, c2, c3 = u * u * u, 3.0 * u * u * t, 3.0 * u * t * t, t * t * t
    return (
        c0 * pts[0][0] + c1 * pts[1][0] + c2 * pts[2][0] + c3 * pts[3][0],
        c0 * pts[0][1] + c1 * pts[1][1] + c2 * pts[2][1] + c3 * pts[3][1],
        c0 * pts[0][2] + c1 * pts[1][2] + c2 * pts[2][2] + c3 * pts[3][2],
    )


def bezier3_tan(pts, t):
    u = 1.0 - t
    c0, c1, c2 = 3.0 * u * u, 6.0 * u * t, 3.0 * t * t
    return (
        c0 * (pts[1][0] - pts[0][0]) + c1 * (pts[2][0] - pts[1][0]) + c2 * (pts[3][0] - pts[2][0]),
        c0 * (pts[1][1] - pts[0][1]) + c1 * (pts[2][1] - pts[1][1]) + c2 * (pts[3][1] - pts[2][1]),
        c0 * (pts[1][2] - pts[0][2]) + c1 * (pts[2][2] - pts[1][2]) + c2 * (pts[3][2] - pts[2][2]),
    )


def z_lower(x, y):
    r0 = math.hypot(x - C0_X, y - C0_Y)
    zl = z_lower_main(r0)
    r1 = math.hypot(x - C1_X, y - C1_Y)
    if r1 < R_UNDER:
        zu = Z_UNDER + 12.0 * ((r1 / R_UNDER) ** 2.2)
        if r0 <= R0:
            w = clamp((r0 - (R0 - 55.0)) / 55.0, 0.0, 1.0)
            return zl * (1.0 - w) + zu * w
        return zu
    return zl


# ==============================================================================
# SCENE & PBR MATERIAL HELPERS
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
    for c in list(bpy.data.cameras):
        bpy.data.cameras.remove(c)
    for l in list(bpy.data.lights):
        bpy.data.lights.remove(l)


def get_col(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def set_bsdf(bsdf, names, val):
    if isinstance(names, str):
        names = [names]
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = val
            return


def make_mat(name, color, metallic=0.0, roughness=0.32, coat=0.0, emission=None, emission_str=0.0):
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


def build_materials():
    return {
        "deck":       make_mat("Mat_Deck_Gunmetal",  (0.24, 0.29, 0.36), metallic=0.78, roughness=0.30, coat=0.14),
        "pit":        make_mat("Mat_Pit_DarkSteel",  (0.17, 0.22, 0.29), metallic=0.82, roughness=0.26, coat=0.18),
        "hull":       make_mat("Mat_Hull_DarkSlate", (0.14, 0.18, 0.24), metallic=0.72, roughness=0.38),
        "trim":       make_mat("Mat_Wall_Trim",      (0.38, 0.44, 0.52), metallic=0.86, roughness=0.24, coat=0.20),
        "neon_amber": make_mat("Mat_Neon_Amber",     (1.00, 0.56, 0.14), metallic=0.10, roughness=0.15, emission=(1.00, 0.55, 0.12), emission_str=2.8),
        "neon_cyan":  make_mat("Mat_Neon_Cyan",      (0.16, 0.84, 1.00), metallic=0.10, roughness=0.15, emission=(0.12, 0.82, 1.00), emission_str=2.8),
        "pad_light":  make_mat("Mat_Pad_Lightning",  (0.22, 0.86, 1.00), metallic=0.15, roughness=0.15, emission=(0.20, 0.85, 1.00), emission_str=3.0),
        "pad_flame":  make_mat("Mat_Pad_Flame",      (1.00, 0.30, 0.18), metallic=0.15, roughness=0.15, emission=(1.00, 0.28, 0.14), emission_str=3.0),
        "pad_shield": make_mat("Mat_Pad_Shield",     (0.98, 0.76, 0.16), metallic=0.20, roughness=0.15, emission=(0.98, 0.72, 0.14), emission_str=2.8),
        "pad_gear":   make_mat("Mat_Pad_Gear",       (0.28, 0.90, 0.48), metallic=0.15, roughness=0.15, emission=(0.26, 0.88, 0.44), emission_str=2.8),
        "pad_vortex": make_mat("Mat_Pad_Vortex",     (0.14, 0.92, 0.42), metallic=0.15, roughness=0.15, emission=(0.14, 0.94, 0.42), emission_str=3.2),
    }


def finish_obj(bm, name, mat, col, smooth_deg=38.0, force_up=False):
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


def apply_and_join(objs, name, col):
    clean = [o for o in objs if o is not None]
    for o in clean:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        for mod in list(o.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass
        o.select_set(False)
    bpy.ops.object.select_all(action="DESELECT")
    for o in clean:
        o.select_set(True)
    bpy.context.view_layer.objects.active = clean[0]
    if len(clean) > 1:
        bpy.ops.object.join()
    out = bpy.context.active_object
    out.name = name
    out.data.name = name + "_Mesh"
    out.select_set(False)
    return out


def make_ribbon(name, inner_pts_mm, outer_pts_mm, z_thick_mm, mat, col, closed=False, smooth_deg=42.0):
    bm = bmesh.new()
    n = len(inner_pts_mm)
    ib, it, ob, ot = [], [], [], []
    for i in range(n):
        ix, iy, iz = inner_pts_mm[i]
        ox, oy, oz = outer_pts_mm[i]
        ib.append(bm.verts.new((ix * MM, iy * MM, iz * MM)))
        it.append(bm.verts.new((ix * MM, iy * MM, (iz + z_thick_mm) * MM)))
        ob.append(bm.verts.new((ox * MM, oy * MM, oz * MM)))
        ot.append(bm.verts.new((ox * MM, oy * MM, (oz + z_thick_mm) * MM)))
    end = n if closed else n - 1
    for i in range(end):
        ni = (i + 1) % n
        bm.faces.new((it[i], ot[i], ot[ni], it[ni]))
        bm.faces.new((ob[i], ib[i], ib[ni], ob[ni]))
        bm.faces.new((ib[i], it[i], it[ni], ib[ni]))
        bm.faces.new((ot[i], ob[i], ob[ni], ot[ni]))
    if not closed:
        bm.faces.new((ib[0], ob[0], ot[0], it[0]))
        bm.faces.new((ob[-1], ib[-1], it[-1], ot[-1]))
    return finish_obj(bm, name, mat, col, smooth_deg=smooth_deg)


def add_box(name, sx, sy, sz, center_mm, rot_deg, mat, col):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    m = (
        Matrix.Translation((center_mm[0] * MM, center_mm[1] * MM, center_mm[2] * MM))
        @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx * MM, sy * MM, sz * MM, 1.0))
    )
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return finish_obj(bm, name, mat, col, smooth_deg=32.0)


def add_cyl(name, r_mm, z0_mm, z1_mm, segs, xy_mm, mat, col):
    bm = bmesh.new()
    cx, cy = xy_mm[0] * MM, xy_mm[1] * MM
    bot, top = [], []
    for i in range(segs):
        a = (2.0 * math.pi * i) / segs
        x, y = cx + r_mm * MM * math.cos(a), cy + r_mm * MM * math.sin(a)
        bot.append(bm.verts.new((x, y, z0_mm * MM)))
        top.append(bm.verts.new((x, y, z1_mm * MM)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    return finish_obj(bm, name, mat, col, smooth_deg=36.0)


# ==============================================================================
# 1. LOWER MAIN DECK, PIT, HULL, RIBS & UNDER-BRIDGE BAY (LEAN!)
# ==============================================================================
def build_lower_deck(mats, col):
    parts = []
    segs = 64

    def build_radial_band(bm, r_start, r_end, n_r):
        grid = []
        for ri in range(n_r + 1):
            r = r_start + (r_end - r_start) * (ri / n_r)
            z = z_lower_main(r)
            ring = []
            for si in range(segs):
                a = (2.0 * math.pi * si) / segs
                ring.append(bm.verts.new(((C0_X + r * math.cos(a)) * MM, (C0_Y + r * math.sin(a)) * MM, z * MM)))
            grid.append(ring)
        for ri in range(n_r):
            for si in range(segs):
                nsi = (si + 1) % segs
                bm.faces.new((grid[ri][si], grid[ri + 1][si], grid[ri + 1][nsi], grid[ri][nsi]))

    bm_pit = bmesh.new()
    build_radial_band(bm_pit, 0.0, R_PIT, 7)
    parts.append(finish_obj(bm_pit, "Lower_CentralPit", mats["pit"], col, smooth_deg=48.0, force_up=True))

    bm_top = bmesh.new()
    build_radial_band(bm_top, R_PIT, R0 + 6.0, 6)
    parts.append(finish_obj(bm_top, "Lower_OuterTerrace", mats["deck"], col, smooth_deg=42.0, force_up=True))

    # Exterior dark-slate hull bowl
    bm_hull = bmesh.new()
    hull_prof = [
        (0.0,   -48.0),
        (195.0, -48.0),
        (278.0, -32.0),
        (322.0,   6.0),
        (338.0,  28.0),
        (338.0,  52.0),
        (315.0,  52.0),
    ]
    h_rings = []
    for r_mm, z_mm in hull_prof:
        if r_mm < 0.1:
            h_rings.append([bm_hull.verts.new((C0_X * MM, C0_Y * MM, z_mm * MM))])
        else:
            h_rings.append([
                bm_hull.verts.new(((C0_X + r_mm * math.cos(2 * math.pi * i / segs)) * MM,
                                   (C0_Y + r_mm * math.sin(2 * math.pi * i / segs)) * MM,
                                   z_mm * MM))
                for i in range(segs)
            ])
    for k in range(len(h_rings) - 1):
        r0, r1 = h_rings[k], h_rings[k + 1]
        if len(r0) == 1:
            for i in range(segs):
                bm_hull.faces.new((r0[0], r1[i], r1[(i + 1) % segs]))
        else:
            for i in range(segs):
                ni = (i + 1) % segs
                bm_hull.faces.new((r0[i], r1[i], r1[ni], r0[ni]))
    parts.append(finish_obj(bm_hull, "Lower_HullSkirt", mats["hull"], col, smooth_deg=38.0))

    # Lower Outer Bumper Wall — strictly SKIPS [52 deg .. 150 deg] so ZERO overlap w/ Under-Bridge or Ramp_Up!
    bm_wall = bmesh.new()
    bm_trim = bmesh.new()
    for si in range(segs):
        a0 = (2.0 * math.pi * si) / segs
        a1 = (2.0 * math.pi * (si + 1)) / segs
        am = 0.5 * (a0 + a1)
        deg = math.degrees(am)
        if LOWER_WALL_SKIP_DEG_MIN <= deg <= LOWER_WALL_SKIP_DEG_MAX:
            continue
        am_n = math.atan2(math.sin(am), math.cos(am))
        h_wall = 36.0
        for ga, hw in LOWER_GAPS:
            d = abs(angle_diff(am_n, ga))
            if d < hw + 0.14:
                t = clamp((d - hw * 0.65) / (hw * 0.35 + 0.14), 0.0, 1.0)
                h_wall = min(h_wall, 6.0 + 30.0 * (t * t))

        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        z0 = z_lower_main(R0)
        ri, ro = R0, R0 + 22.0
        p = [
            bm_wall.verts.new(((C0_X + ri * c0) * MM, (C0_Y + ri * s0) * MM, (z0 - 2.0) * MM)),
            bm_wall.verts.new(((C0_X + ro * c0) * MM, (C0_Y + ro * s0) * MM, (z0 - 2.0) * MM)),
            bm_wall.verts.new(((C0_X + ro * c1) * MM, (C0_Y + ro * s1) * MM, (z0 - 2.0) * MM)),
            bm_wall.verts.new(((C0_X + ri * c1) * MM, (C0_Y + ri * s1) * MM, (z0 - 2.0) * MM)),
            bm_wall.verts.new(((C0_X + ri * c0) * MM, (C0_Y + ri * s0) * MM, (z0 + h_wall) * MM)),
            bm_wall.verts.new(((C0_X + ro * c0) * MM, (C0_Y + ro * s0) * MM, (z0 + h_wall) * MM)),
            bm_wall.verts.new(((C0_X + ro * c1) * MM, (C0_Y + ro * s1) * MM, (z0 + h_wall) * MM)),
            bm_wall.verts.new(((C0_X + ri * c1) * MM, (C0_Y + ri * s1) * MM, (z0 + h_wall) * MM)),
        ]
        bm_wall.faces.new((p[4], p[5], p[6], p[7]))
        bm_wall.faces.new((p[3], p[2], p[6], p[7]))
        bm_wall.faces.new((p[0], p[3], p[7], p[4]))
        bm_wall.faces.new((p[1], p[2], p[6], p[5]))
        qt = [
            bm_trim.verts.new(((C0_X + (ri - 1.5) * c0) * MM, (C0_Y + (ri - 1.5) * s0) * MM, (z0 + h_wall - 2.0) * MM)),
            bm_trim.verts.new(((C0_X + (ro + 2.5) * c0) * MM, (C0_Y + (ro + 2.5) * s0) * MM, (z0 + h_wall - 2.0) * MM)),
            bm_trim.verts.new(((C0_X + (ro + 2.5) * c1) * MM, (C0_Y + (ro + 2.5) * s1) * MM, (z0 + h_wall - 2.0) * MM)),
            bm_trim.verts.new(((C0_X + (ri - 1.5) * c1) * MM, (C0_Y + (ri - 1.5) * s1) * MM, (z0 + h_wall - 2.0) * MM)),
            bm_trim.verts.new(((C0_X + (ri - 1.5) * c0) * MM, (C0_Y + (ri - 1.5) * s0) * MM, (z0 + h_wall + 5.5) * MM)),
            bm_trim.verts.new(((C0_X + (ro + 2.5) * c0) * MM, (C0_Y + (ro + 2.5) * s0) * MM, (z0 + h_wall + 5.5) * MM)),
            bm_trim.verts.new(((C0_X + (ro + 2.5) * c1) * MM, (C0_Y + (ro + 2.5) * s1) * MM, (z0 + h_wall + 5.5) * MM)),
            bm_trim.verts.new(((C0_X + (ri - 1.5) * c1) * MM, (C0_Y + (ri - 1.5) * s1) * MM, (z0 + h_wall + 5.5) * MM)),
        ]
        bm_trim.faces.new((qt[4], qt[5], qt[6], qt[7]))
        bm_trim.faces.new((qt[0], qt[3], qt[7], qt[4]))
        bm_trim.faces.new((qt[1], qt[2], qt[6], qt[5]))
    parts.append(finish_obj(bm_wall, "Lower_BumperWall", mats["deck"], col, smooth_deg=34.0))
    parts.append(finish_obj(bm_trim, "Lower_WallTrim", mats["trim"], col, smooth_deg=32.0))

    # 8 Exterior Structural Buttress Ribs along solid front/side hull arc
    for i, deg in enumerate([-162.0, -132.0, -104.0, -76.0, -48.0, -18.0, 12.0, 38.0]):
        a = math.radians(deg)
        rx = C0_X + 332.0 * math.cos(a)
        ry = C0_Y + 332.0 * math.sin(a)
        parts.append(add_box(f"Lower_HullRib_{i}", 26.0, 20.0, 96.0, (rx, ry, 28.0), (0.0, 12.0, deg), mats["trim"], col))

    # Under-bridge circular catch bay directly beneath upper sky-hole
    bm_ub = bmesh.new()
    ub_segs, ub_rings = 44, 5
    ug = []
    for ri in range(ub_rings + 1):
        r = R_UNDER * (ri / ub_rings)
        z = Z_UNDER + 12.0 * ((r / R_UNDER) ** 2.2)
        ug.append([bm_ub.verts.new(((C1_X + r * math.cos(2 * math.pi * si / ub_segs)) * MM,
                                    (C1_Y + r * math.sin(2 * math.pi * si / ub_segs)) * MM,
                                    z * MM)) for si in range(ub_segs)])
    for ri in range(ub_rings):
        for si in range(ub_segs):
            nsi = (si + 1) % ub_segs
            bm_ub.faces.new((ug[ri][si], ug[ri + 1][si], ug[ri + 1][nsi], ug[ri][nsi]))
    parts.append(finish_obj(bm_ub, "Lower_UnderBridgeDeck", mats["deck"], col, smooth_deg=42.0))
    parts.append(add_cyl("Lower_UnderBridgeBase", R_UNDER + 8.0, -48.0, Z_UNDER - 2.0, 36, (C1_X, C1_Y), mats["hull"], col))

    ub_in, ub_out = [], []
    for i in range(30):
        a = math.radians(-10.0 + 200.0 * (i / 29.0))
        ub_in.append((C1_X + R_UNDER * math.cos(a), C1_Y + R_UNDER * math.sin(a), Z_UNDER + 2.0))
        ub_out.append((C1_X + (R_UNDER + 16.0) * math.cos(a), C1_Y + (R_UNDER + 16.0) * math.sin(a), Z_UNDER + 2.0))
    parts.append(make_ribbon("Lower_UnderBridgeWall", ub_in, ub_out, 36.0, mats["hull"], col, closed=False, smooth_deg=34.0))

    return parts


# ==============================================================================
# 2. TRUE OPEN 234-DEG UPPER HORSESHOE SKY-LOOP + SKY-HOLE + 3 OUTER PIERS
# ==============================================================================
def build_upper_horseshoe(mats, col):
    parts = []
    arc_segs = 44
    r_steps = 5
    deck_thick = 16.0

    bm_up = bmesh.new()
    top_g, bot_g = [], []
    for ri in range(r_steps + 1):
        r = R1_IN + (R1_OUT - R1_IN) * (ri / r_steps)
        zt = z_upper(r)
        zb = zt - deck_thick
        tr, br = [], []
        for si in range(arc_segs + 1):
            a = math.radians(UPPER_ANG_MIN_DEG + (UPPER_ANG_MAX_DEG - UPPER_ANG_MIN_DEG) * (si / arc_segs))
            x = C1_X + r * math.cos(a)
            y = C1_Y + r * math.sin(a)
            tr.append(bm_up.verts.new((x * MM, y * MM, zt * MM)))
            br.append(bm_up.verts.new((x * MM, y * MM, zb * MM)))
        top_g.append(tr)
        bot_g.append(br)

    for ri in range(r_steps):
        for si in range(arc_segs):
            bm_up.faces.new((top_g[ri][si], top_g[ri + 1][si], top_g[ri + 1][si + 1], top_g[ri][si + 1]))
            bm_up.faces.new((bot_g[ri][si + 1], bot_g[ri + 1][si + 1], bot_g[ri + 1][si], bot_g[ri][si]))
    # Inner & outer curved skirts
    for si in range(arc_segs):
        bm_up.faces.new((bot_g[0][si], top_g[0][si], top_g[0][si + 1], bot_g[0][si + 1]))
        bm_up.faces.new((top_g[-1][si], bot_g[-1][si], bot_g[-1][si + 1], top_g[-1][si + 1]))
    # End caps (seam faces where ramps attach flush!)
    for ri in range(r_steps):
        bm_up.faces.new((bot_g[ri][0], bot_g[ri + 1][0], top_g[ri + 1][0], top_g[ri][0]))
        bm_up.faces.new((top_g[ri][-1], top_g[ri + 1][-1], bot_g[ri + 1][-1], bot_g[ri][-1]))
    parts.append(finish_obj(bm_up, "Upper_HorseshoeDeck", mats["deck"], col, smooth_deg=42.0))

    # Beveled low rim lip around the open sky-hole arc
    hole_in, hole_out = [], []
    for si in range(arc_segs + 1):
        a = math.radians(UPPER_ANG_MIN_DEG + (UPPER_ANG_MAX_DEG - UPPER_ANG_MIN_DEG) * (si / arc_segs))
        hole_in.append((C1_X + (R1_IN - 2.0) * math.cos(a), C1_Y + (R1_IN - 2.0) * math.sin(a), 132.0))
        hole_out.append((C1_X + (R1_IN + 8.0) * math.cos(a), C1_Y + (R1_IN + 8.0) * math.sin(a), 132.0))
    parts.append(make_ribbon("Upper_SkyHoleLip", hole_in, hole_out, 8.0, mats["trim"], col, closed=False, smooth_deg=38.0))

    # Outer elevated horseshoe guard wall
    uw_in, uw_out, ut_in, ut_out = [], [], [], []
    zu = z_upper(R1_OUT) - 2.0
    for si in range(arc_segs + 1):
        a = math.radians(UPPER_ANG_MIN_DEG + (UPPER_ANG_MAX_DEG - UPPER_ANG_MIN_DEG) * (si / arc_segs))
        c, s = math.cos(a), math.sin(a)
        uw_in.append((C1_X + (R1_OUT - 2.0) * c, C1_Y + (R1_OUT - 2.0) * s, zu))
        uw_out.append((C1_X + (R1_OUT + 18.0) * c, C1_Y + (R1_OUT + 18.0) * s, zu))
        ut_in.append((C1_X + (R1_OUT - 3.5) * c, C1_Y + (R1_OUT - 3.5) * s, zu + 36.0))
        ut_out.append((C1_X + (R1_OUT + 20.5) * c, C1_Y + (R1_OUT + 20.5) * s, zu + 36.0))
    parts.append(make_ribbon("Upper_OuterWall", uw_in, uw_out, 38.0, mats["deck"], col, closed=False, smooth_deg=34.0))
    parts.append(make_ribbon("Upper_OuterWallTrim", ut_in, ut_out, 6.0, mats["trim"], col, closed=False, smooth_deg=32.0))

    # 3 Structural Support Piers strictly outside Under-Bridge Bay (R = 204 around C1!)
    for idx, deg in enumerate([25.0, 92.0, 160.0]):
        a = math.radians(deg)
        px = C1_X + 204.0 * math.cos(a)
        py = C1_Y + 204.0 * math.sin(a)
        parts.append(add_box(f"Upper_Pier_{idx}", 34.0, 26.0, 184.0, (px, py, 44.0), (0.0, 0.0, deg), mats["hull"], col))
        parts.append(add_box(f"Upper_PierRib_{idx}", 40.0, 14.0, 184.0, (px + 12 * math.cos(a), py + 12 * math.sin(a), 44.0), (0.0, 0.0, deg), mats["trim"], col))

    return parts


# ==============================================================================
# 3. EDGE-TO-EDGE BEZIER RAMPS (LEAN: 16 STATIONS x 6 CROSS STEPS)
# ==============================================================================
def build_ramp_loft(name, pts, hw, concave_depth, wall_h, thick, mats, col, taper_start=False, taper_end=False):
    parts = []
    n_st = 16
    u_steps = 6
    bm_deck = bmesh.new()
    top_g, bot_g = [], []

    left_in, left_out, right_in, right_out = [], [], [], []
    neon_l_in, neon_l_out, neon_r_in, neon_r_out = [], [], [], []

    for s in range(n_st):
        t = s / (n_st - 1)
        px, py, pz = bezier3(pts, t)
        tx, ty, _ = bezier3_tan(pts, t)
        tlen = math.hypot(tx, ty) or 1.0
        nx, ny = ty / tlen, -tx / tlen

        tr, br = [], []
        for ui in range(u_steps + 1):
            u = -1.0 + 2.0 * (ui / u_steps)
            x = px + nx * hw * u
            y = py + ny * hw * u
            z = pz + concave_depth * (u * u)
            tr.append(bm_deck.verts.new((x * MM, y * MM, z * MM)))
            br.append(bm_deck.verts.new((x * MM, y * MM, (z - thick) * MM)))
        top_g.append(tr)
        bot_g.append(br)

        z_edge = pz + concave_depth
        left_in.append((px - nx * (hw - 2.0), py - ny * (hw - 2.0), z_edge - 2.0))
        left_out.append((px - nx * (hw + 14.0), py - ny * (hw + 14.0), z_edge - 2.0))
        right_in.append((px + nx * (hw - 2.0), py + ny * (hw - 2.0), z_edge - 2.0))
        right_out.append((px + nx * (hw + 14.0), py + ny * (hw + 14.0), z_edge - 2.0))
        neon_l_in.append((px - nx * (hw - 8.5), py - ny * (hw - 8.5), z_edge + 0.6))
        neon_l_out.append((px - nx * (hw - 4.8), py - ny * (hw - 4.8), z_edge + 0.6))
        neon_r_in.append((px + nx * (hw - 8.5), py + ny * (hw - 8.5), z_edge + 0.6))
        neon_r_out.append((px + nx * (hw - 4.8), py + ny * (hw - 4.8), z_edge + 0.6))

    for s in range(n_st - 1):
        for ui in range(u_steps):
            bm_deck.faces.new((top_g[s][ui], top_g[s][ui + 1], top_g[s + 1][ui + 1], top_g[s + 1][ui]))
            bm_deck.faces.new((bot_g[s][ui + 1], bot_g[s][ui], bot_g[s + 1][ui], bot_g[s + 1][ui + 1]))
        bm_deck.faces.new((bot_g[s][0], top_g[s][0], top_g[s + 1][0], bot_g[s + 1][0]))
        bm_deck.faces.new((top_g[s][-1], bot_g[s][-1], bot_g[s + 1][-1], top_g[s + 1][-1]))
    parts.append(finish_obj(bm_deck, f"{name}_Deck", mats["deck"], col, smooth_deg=42.0))

    def make_tapered_wall(w_name, in_pts, out_pts):
        bm_w = bmesh.new()
        n = len(in_pts)
        ib, it, ob, ot = [], [], [], []
        for i in range(n):
            t = i / (n - 1)
            mult = 1.0
            if taper_start and t < 0.22:
                mult = clamp(t / 0.22, 0.14, 1.0)
            if taper_end and t > 0.76:
                mult = min(mult, clamp((1.0 - t) / 0.24, 0.14, 1.0))
            hh = wall_h * mult
            ix, iy, iz = in_pts[i]
            ox, oy, oz = out_pts[i]
            ib.append(bm_w.verts.new((ix * MM, iy * MM, iz * MM)))
            it.append(bm_w.verts.new((ix * MM, iy * MM, (iz + hh) * MM)))
            ob.append(bm_w.verts.new((ox * MM, oy * MM, oz * MM)))
            ot.append(bm_w.verts.new((ox * MM, oy * MM, (oz + hh) * MM)))
        for i in range(n - 1):
            bm_w.faces.new((it[i], ot[i], ot[i + 1], it[i + 1]))
            bm_w.faces.new((ob[i], ib[i], ib[i + 1], ob[i + 1]))
            bm_w.faces.new((ib[i], it[i], it[i + 1], ib[i + 1]))
            bm_w.faces.new((ot[i], ob[i], ob[i + 1], ot[i + 1]))
        bm_w.faces.new((ib[0], ob[0], ot[0], it[0]))
        bm_w.faces.new((ob[-1], ib[-1], it[-1], ot[-1]))
        return finish_obj(bm_w, w_name, mats["trim"], col, smooth_deg=34.0)

    parts.append(make_tapered_wall(f"{name}_WallL", left_in, left_out))
    parts.append(make_tapered_wall(f"{name}_WallR", right_in, right_out))
    parts.append(make_ribbon(f"{name}_NeonL", neon_l_in, neon_l_out, 2.0, mats["neon_cyan"], col, closed=False, smooth_deg=42.0))
    parts.append(make_ribbon(f"{name}_NeonR", neon_r_in, neon_r_out, 2.0, mats["neon_amber"], col, closed=False, smooth_deg=42.0))
    return parts


# ==============================================================================
# 4. DUAL-TONE NEON TRACKS & 5 CLEAN ELEMENTAL BUFF PAD SOCKETS
# ==============================================================================
def build_neon_and_pads(mats, col):
    parts = []
    z_off = 1.2

    def add_circle_neon(name, cx, cy, r_mm, width, z_fn, mat, segs=48, a0_deg=0.0, a1_deg=360.0):
        closed = abs(a1_deg - a0_deg) >= 359.5
        cnt = segs if closed else segs + 1
        in_p, out_p = [], []
        for i in range(cnt):
            frac = i / segs
            a = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
            ri, ro = r_mm - width * 0.5, r_mm + width * 0.5
            in_p.append((cx + ri * math.cos(a), cy + ri * math.sin(a), z_fn(r_mm) + z_off))
            out_p.append((cx + ro * math.cos(a), cy + ro * math.sin(a), z_fn(r_mm) + z_off))
        parts.append(make_ribbon(name, in_p, out_p, 1.8, mat, col, closed=closed, smooth_deg=45.0))

    add_circle_neon("Neon_PitLip_Amber", C0_X, C0_Y, R_PIT, 6.2, z_lower_main, mats["neon_amber"], segs=48)
    add_circle_neon("Neon_LowerRace_Cyan", C0_X, C0_Y, 224.0, 5.0, z_lower_main, mats["neon_cyan"], segs=44, a0_deg=155.0, a1_deg=420.0)
    add_circle_neon("Neon_LowerOuter_Amber", C0_X, C0_Y, 294.0, 4.4, z_lower_main, mats["neon_amber"], segs=44, a0_deg=172.0, a1_deg=406.0)
    add_circle_neon("Neon_UnderBridge_Cyan", C1_X, C1_Y, 108.0, 4.8, lambda r: Z_UNDER + 12.0 * ((r / R_UNDER) ** 2.2), mats["neon_cyan"], segs=36)
    add_circle_neon("Neon_UpperInner_Cyan", C1_X, C1_Y, 124.0, 4.6, z_upper, mats["neon_cyan"], segs=40, a0_deg=UPPER_ANG_MIN_DEG + 3.0, a1_deg=UPPER_ANG_MAX_DEG - 3.0)
    add_circle_neon("Neon_UpperOuter_Amber", C1_X, C1_Y, 196.0, 4.6, z_upper, mats["neon_amber"], segs=40, a0_deg=UPPER_ANG_MIN_DEG + 3.0, a1_deg=UPPER_ANG_MAX_DEG - 3.0)

    pad_mat_map = {
        "lightning": mats["pad_light"],
        "flame":     mats["pad_flame"],
        "shield":    mats["pad_shield"],
        "gear":      mats["pad_gear"],
        "vortex":    mats["pad_vortex"],
    }
    for idx, (px, py, tier, kind) in enumerate(BUFF_PADS):
        rp = 24.0 if kind != "vortex" else 34.0
        in_p, out_p = [], []
        for s in range(18):
            a = (2.0 * math.pi * s) / 18.0
            xi, yi = px + (rp - 5.0) * math.cos(a), py + (rp - 5.0) * math.sin(a)
            xo, yo = px + rp * math.cos(a), py + rp * math.sin(a)
            if tier == 0:
                zi = z_lower(xi, yi) + 2.0
                zo = z_lower(xo, yo) + 2.0
            else:
                zi = z_upper(math.hypot(xi - C1_X, yi - C1_Y)) + 2.0
                zo = z_upper(math.hypot(xo - C1_X, yo - C1_Y)) + 2.0
            in_p.append((xi, yi, zi))
            out_p.append((xo, yo, zo))
        parts.append(make_ribbon(f"Pad_{idx}_{kind}", in_p, out_p, 2.2, pad_mat_map[kind], col, closed=True, smooth_deg=45.0))

    return parts


# ==============================================================================
# 5. STUDIO LIGHTING, EXPORT & CYCLES RENDERS
# ==============================================================================
def setup_studio(col_studio):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.032
    scene.cycles.time_limit = 0.0
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 2.0
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.45

    world = bpy.data.worlds.new("StadiumWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.045, 0.058, 0.080, 1.0)
    wb.inputs["Strength"].default_value = 0.65
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    def add_area(name, loc, target, energy, sx, sy, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        col_studio.objects.link(lo)

    tc = (0.0, 0.02, 0.06)
    add_area("Key", (-0.65, -0.75, 0.90), tc, 18.0, 0.90, 0.60, (1.0, 0.98, 0.95))
    add_area("Rim", (0.70, 0.72, 0.68), tc, 16.0, 0.95, 0.50, (0.65, 0.88, 1.0))
    add_area("Fill", (0.75, -0.65, 0.45), tc, 8.0, 0.80, 0.50, (0.85, 0.92, 1.0))

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 42.0
    cd.clip_start = 0.01
    cd.clip_end = 15.0
    co = bpy.data.objects.new("Cam", cd)
    col_studio.objects.link(co)
    scene.camera = co
    return co


def aim(cam, loc, target, lens=42.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def main():
    clear_scene()
    mats = build_materials()
    col_arena = get_col("Sky_Overpass_Arena")
    col_studio = get_col("Studio_Rig")

    all_parts = []
    all_parts.extend(build_lower_deck(mats, col_arena))
    all_parts.extend(build_upper_horseshoe(mats, col_arena))
    all_parts.extend(build_ramp_loft("Ramp_Up", RAMP_UP_PTS, RAMP_UP_HW, 2.5, 28.0, 12.0, mats, col_arena, taper_start=False, taper_end=True))
    all_parts.extend(build_ramp_loft("Ramp_Down", RAMP_DN_PTS, RAMP_DN_HW, 6.0, 24.0, 12.0, mats, col_arena, taper_start=True, taper_end=True))
    all_parts.extend(build_neon_and_pads(mats, col_arena))

    stadium = apply_and_join(all_parts, "Sky_Overpass_Stadium", col_arena)
    print(f"=== SKY OVERPASS v2 BUILT: polys={len(stadium.data.polygons)} P3={P3_EXACT} Q0={Q0_EXACT} Q3_Z={Q3_Z:.2f} ===")

    bpy.ops.object.select_all(action="DESELECT")
    stadium.select_set(True)
    bpy.context.view_layer.objects.active = stadium
    bpy.ops.export_scene.gltf(
        filepath=GLB_OUT,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_yup=True,
    )
    bpy.ops.object.select_all(action="DESELECT")

    cam = setup_studio(col_studio)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)

    aim(cam, (-0.56, -1.06, 0.78), (0.01, 0.02, 0.048), lens=42.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "sky_overpass_hero.png")
    bpy.ops.render.render(write_still=True)

    aim(cam, (0.0, -0.02, 1.72), (0.0, 0.01, 0.04), lens=44.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "sky_overpass_top.png")
    bpy.ops.render.render(write_still=True)

    aim(cam, (-0.56, -1.06, 0.78), (0.01, 0.02, 0.048), lens=42.0)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("=== SKY OVERPASS v2 COMPLETE ===")


main()
