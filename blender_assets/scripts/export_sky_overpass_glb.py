#!/usr/bin/env python3
"""Pure-Python zero-dependency glTF 2.0 (.glb) PBR builder for Sky Overpass Stadium (立交天桥盘 v3.1).

Generates:
  - assets/models/maps/sky_overpass_stadium.glb

v3.1 Seamless Sculpted Overpass Upgrade:
  - Completely FLAT enlarged lower arena (C0 = (0, 0), R0 = 455.0 mm, Z_LOWER = 20.0 mm).
  - ONE SINGLE UNIFIED CONTINUOUS RIBBON MESH for Ramp_Up -> Upper_Horseshoe -> Ramp_Down:
      * C1-smooth S-curve elevation (dz/ds = 0 at BOTH flat-floor ends AND both upper-bridge junctions!)
      * Exact matched half-width HW = 60.0 mm across the entire loop (zero step at P3/Q0!)
      * Smoothstep cross-section banking from 100% flat at Z_LOWER to exact upper radial bank (134..150 mm)
      * Single unbroken outer guard wall + metallic trim cap + continuous inner guardrail/sky-hole lip
      * Continuous unbroken neon track strips & averaged smooth vertex normals (no faceted blocks or seams!)
  - Full 360-deg solid outer lower bumper wall interrupted ONLY at the 2 red-marked knockout gaps.
"""

import json
import math
import os
import struct

MM = 0.001

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(
    os.path.join(_SCRIPT_DIR, "..", "..")
)
GLB_OUT = os.path.join(WORKSPACE, "assets", "models", "maps", "sky_overpass_stadium.glb")
os.makedirs(os.path.dirname(GLB_OUT), exist_ok=True)


# ==============================================================================
# SHARED EXACT GEOMETRY CONSTANTS (1:1 synced w/ beyblade_duel_3d.html & build_sky_overpass_map.py)
# ==============================================================================
C0_X, C0_Y = 0.0, 0.0
R0 = 455.0
R_PIT = 165.0
Z_LOWER = 20.0

C1_X, C1_Y = 0.0, 140.0
R_UNDER = 140.0
Z_UNDER = Z_LOWER
R1_IN = 96.0
R1_OUT = 216.0
R1_MID = 0.5 * (R1_IN + R1_OUT)  # 156.0
UPPER_ANG_MIN_DEG = -20.0
UPPER_ANG_MAX_DEG = 186.0


def z_lower_main(r0):
    return Z_LOWER


def z_lower(x, y):
    return Z_LOWER


def z_upper(r1):
    u = max(0.0, min(1.0, (r1 - R1_IN) / (R1_OUT - R1_IN)))
    return 134.0 + 16.0 * (u ** 1.4)


Z_UP_MID = z_upper(R1_MID)  # ~140.0629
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

Q3_X, Q3_Y = 98.0, -118.0
Q3_Z = Z_LOWER

# C1 S-curve ramps: P0.z = P1.z = Z_LOWER (0-deg takeoff) & P2.z = P3.z = Z_UP_MID (0-deg bridge entry)
RAMP_UP_PTS = [
    (-188.0, -130.0, Z_LOWER),
    (-176.0,  -40.0, Z_LOWER),
    (-146.2,   38.2, Z_UP_MID),
    P3_EXACT,
]
RAMP_UP_HW = 60.0

RAMP_DN_PTS = [
    Q0_EXACT,
    (121.3,   17.1, Z_UP_MID),
    (112.0,  -45.0, Z_LOWER),
    (Q3_X, Q3_Y, Q3_Z),
]
RAMP_DN_HW = 60.0

LOWER_GAPS = [
    (2.83, 0.15),   # Mid-left knockout gap (~162 deg)
    (-0.56, 0.15),  # Front-right knockout gap (~-32 deg)
]

PIER_DEGS = [25.0, 90.0, 155.0]
PIER_R = 204.0

BUFF_PADS = [
    ( -98.0,  258.0, 1, "lightning"),
    (  98.0,  258.0, 1, "flame"),
    (-320.0, -140.0, 0, "shield"),
    ( 320.0, -140.0, 0, "gear"),
    (   0.0,  140.0, 0, "vortex"),
]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def upper_bank_offset(u):
    """Cross-section offset relative to Z_UP_MID for u in [-1 (outer R1_OUT) .. +1 (inner R1_IN)]."""
    u_rad = clamp(0.5 * (1.0 - u), 0.0, 1.0)
    return (134.0 + 16.0 * (u_rad ** 1.4)) - Z_UP_MID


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


def in_lower_gap(ang_rad):
    for ga, hw in LOWER_GAPS:
        if abs(angle_diff(ang_rad, ga)) < hw:
            return True
    return False


# ==============================================================================
# PURE-PYTHON GLTF 2.0 (.GLB) MESH BUILDER WITH SMOOTH GRID NORMALS
# ==============================================================================
def to_gltf_yup_pos(x, y, z):
    return (x * MM, z * MM, -y * MM)


def to_gltf_yup_nrm(nx, ny, nz):
    l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / l, nz / l, -ny / l)


def tri_normal(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    return (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def v_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


class MeshBucket:
    def __init__(self, mat_def):
        self.mat_def = mat_def
        self.positions = []
        self.normals = []
        self.indices = []

    def add_tri(self, p0, p1, p2, n0=None, n1=None, n2=None, force_up=False):
        if n0 is None or n1 is None or n2 is None:
            fn = tri_normal(p0, p1, p2)
            if force_up and fn[2] < 0.0:
                p1, p2 = p2, p1
                fn = (-fn[0], -fn[1], -fn[2])
            n0 = n1 = n2 = fn
        elif force_up and (n0[2] + n1[2] + n2[2]) < 0.0:
            p1, p2 = p2, p1
            n1, n2 = n2, n1
            n0 = (-n0[0], -n0[1], -n0[2])
            n1 = (-n1[0], -n1[1], -n1[2])
            n2 = (-n2[0], -n2[1], -n2[2])
        base = len(self.positions)
        for p, n in ((p0, n0), (p1, n1), (p2, n2)):
            self.positions.append(to_gltf_yup_pos(*p))
            self.normals.append(to_gltf_yup_nrm(*n))
        self.indices.extend((base, base + 1, base + 2))

    def add_quad(self, p0, p1, p2, p3, n0=None, n1=None, n2=None, n3=None, force_up=False):
        if n0 is not None and n1 is not None and n2 is not None and n3 is not None:
            self.add_tri(p0, p1, p2, n0, n1, n2, force_up=force_up)
            self.add_tri(p0, p2, p3, n0, n2, n3, force_up=force_up)
        else:
            self.add_tri(p0, p1, p2, force_up=force_up)
            self.add_tri(p0, p2, p3, force_up=force_up)

    def add_smooth_grid(self, grid, flip=False, force_up=False):
        """Emit an (M x K) quad grid with shared vertices and smoothly averaged vertex normals."""
        m = len(grid)
        k = len(grid[0])
        nrm = [[(0.0, 0.0, 0.0) for _ in range(k)] for _ in range(m)]
        for i in range(m - 1):
            for j in range(k - 1):
                p00, p01 = grid[i][j], grid[i][j + 1]
                p11, p10 = grid[i + 1][j + 1], grid[i + 1][j]
                if flip:
                    fn = v_cross(v_sub(p10, p00), v_sub(p01, p00))
                else:
                    fn = v_cross(v_sub(p01, p00), v_sub(p10, p00))
                nrm[i][j] = v_add(nrm[i][j], fn)
                nrm[i][j + 1] = v_add(nrm[i][j + 1], fn)
                nrm[i + 1][j + 1] = v_add(nrm[i + 1][j + 1], fn)
                nrm[i + 1][j] = v_add(nrm[i + 1][j], fn)
        if force_up:
            avg_z = sum(nrm[i][j][2] for i in range(m) for j in range(k))
            if avg_z < 0.0:
                flip = not flip
                nrm = [[(-c[0], -c[1], -c[2]) for c in row] for row in nrm]
        base = len(self.positions)
        for i in range(m):
            for j in range(k):
                self.positions.append(to_gltf_yup_pos(*grid[i][j]))
                self.normals.append(to_gltf_yup_nrm(*v_norm(nrm[i][j])))
        for i in range(m - 1):
            for j in range(k - 1):
                v00 = base + i * k + j
                v01 = base + i * k + (j + 1)
                v10 = base + (i + 1) * k + j
                v11 = base + (i + 1) * k + (j + 1)
                if flip:
                    self.indices.extend((v00, v10, v11, v00, v11, v01))
                else:
                    self.indices.extend((v00, v01, v11, v00, v11, v10))


def make_mat_def(name, color, metallic=0.78, roughness=0.30, coat=0.0, emission=None, emission_str=1.0):
    m = {
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": [color[0], color[1], color[2], 1.0],
            "metallicFactor": metallic,
            "roughnessFactor": roughness,
        },
        "doubleSided": True,
    }
    exts = {}
    if coat > 0.0:
        exts["KHR_materials_clearcoat"] = {"clearcoatFactor": coat}
    if emission is not None:
        m["emissiveFactor"] = [emission[0], emission[1], emission[2]]
        if emission_str != 1.0:
            exts["KHR_materials_emissive_strength"] = {"emissiveStrength": emission_str}
    if exts:
        m["extensions"] = exts
    return m


def build_buckets():
    return {
        "deck":       MeshBucket(make_mat_def("Mat_Deck_Gunmetal",  (0.24, 0.29, 0.36), metallic=0.78, roughness=0.30, coat=0.14)),
        "pit":        MeshBucket(make_mat_def("Mat_Pit_DarkSteel",  (0.18, 0.23, 0.30), metallic=0.82, roughness=0.26, coat=0.18)),
        "hull":       MeshBucket(make_mat_def("Mat_Hull_DarkSlate", (0.14, 0.18, 0.24), metallic=0.72, roughness=0.38)),
        "trim":       MeshBucket(make_mat_def("Mat_Wall_Trim",      (0.38, 0.44, 0.52), metallic=0.86, roughness=0.24, coat=0.20)),
        "neon_amber": MeshBucket(make_mat_def("Mat_Neon_Amber",     (1.00, 0.56, 0.14), metallic=0.10, roughness=0.15, emission=(1.00, 0.55, 0.12), emission_str=2.8)),
        "neon_cyan":  MeshBucket(make_mat_def("Mat_Neon_Cyan",      (0.16, 0.84, 1.00), metallic=0.10, roughness=0.15, emission=(0.12, 0.82, 1.00), emission_str=2.8)),
        "hazard":     MeshBucket(make_mat_def("Mat_Gap_Hazard",     (1.00, 0.24, 0.16), metallic=0.10, roughness=0.18, emission=(1.00, 0.22, 0.14), emission_str=3.0)),
        "pad_light":  MeshBucket(make_mat_def("Mat_Pad_Lightning",  (0.22, 0.86, 1.00), metallic=0.15, roughness=0.15, emission=(0.20, 0.85, 1.00), emission_str=3.0)),
        "pad_flame":  MeshBucket(make_mat_def("Mat_Pad_Flame",      (1.00, 0.30, 0.18), metallic=0.15, roughness=0.15, emission=(1.00, 0.28, 0.14), emission_str=3.0)),
        "pad_shield": MeshBucket(make_mat_def("Mat_Pad_Shield",     (0.98, 0.76, 0.16), metallic=0.20, roughness=0.15, emission=(0.98, 0.72, 0.14), emission_str=2.8)),
        "pad_gear":   MeshBucket(make_mat_def("Mat_Pad_Gear",       (0.28, 0.90, 0.48), metallic=0.15, roughness=0.15, emission=(0.26, 0.88, 0.44), emission_str=2.8)),
        "pad_vortex": MeshBucket(make_mat_def("Mat_Pad_Vortex",     (0.14, 0.92, 0.42), metallic=0.15, roughness=0.15, emission=(0.14, 0.94, 0.42), emission_str=3.2)),
    }


def add_smooth_wall_strip(bucket, in_bot, in_top, out_bot, out_top, closed=False):
    """Build a continuous curved wall with smooth shading along its length and crisp top/side edges."""
    if closed:
        in_bot = in_bot + [in_bot[0]]
        in_top = in_top + [in_top[0]]
        out_bot = out_bot + [out_bot[0]]
        out_top = out_top + [out_top[0]]
    bucket.add_smooth_grid([[in_top[i], out_top[i]] for i in range(len(in_top))], force_up=True)
    bucket.add_smooth_grid([[out_bot[i], in_bot[i]] for i in range(len(in_bot))])
    bucket.add_smooth_grid([[in_bot[i], in_top[i]] for i in range(len(in_bot))])
    bucket.add_smooth_grid([[out_top[i], out_bot[i]] for i in range(len(out_bot))])
    if not closed:
        bucket.add_quad(in_bot[0], out_bot[0], out_top[0], in_top[0])
        bucket.add_quad(out_bot[-1], in_bot[-1], in_top[-1], out_top[-1])


def add_ribbon(bucket, inner_pts, outer_pts, z_thick, closed=False):
    ib = inner_pts
    it = [(p[0], p[1], p[2] + z_thick) for p in inner_pts]
    ob = outer_pts
    ot = [(p[0], p[1], p[2] + z_thick) for p in outer_pts]
    add_smooth_wall_strip(bucket, ib, it, ob, ot, closed=closed)


def add_box(bucket, sx, sy, sz, center, rot_z_deg=0.0, tilt_y_deg=0.0):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    local = [
        (-hx, -hy, -hz), ( hx, -hy, -hz), ( hx,  hy, -hz), (-hx,  hy, -hz),
        (-hx, -hy,  hz), ( hx, -hy,  hz), ( hx,  hy,  hz), (-hx,  hy,  hz),
    ]
    rz = math.radians(rot_z_deg)
    ry = math.radians(tilt_y_deg)
    cz, sz_ = math.cos(rz), math.sin(rz)
    cy, sy_ = math.cos(ry), math.sin(ry)
    cx0, cy0, cz0 = center
    pts = []
    for x, y, z in local:
        x1 = x * cy + z * sy_
        y1 = y
        z1 = -x * sy_ + z * cy
        x2 = x1 * cz - y1 * sz_
        y2 = x1 * sz_ + y1 * cz
        pts.append((cx0 + x2, cy0 + y2, cz0 + z1))
    for a, b, c, d in ((4, 5, 6, 7), (0, 3, 2, 1), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)):
        bucket.add_quad(pts[a], pts[b], pts[c], pts[d])


def add_cyl(bucket, r, z0, z1, segs, xy):
    cx, cy = xy
    bot, top = [], []
    for i in range(segs + 1):
        a = (2.0 * math.pi * (i % segs)) / segs
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        bot.append((x, y, z0))
        top.append((x, y, z1))
    bucket.add_smooth_grid([[bot[i], top[i]] for i in range(segs + 1)])
    c_bot = (cx, cy, z0)
    c_top = (cx, cy, z1)
    for i in range(segs):
        bucket.add_tri(c_bot, bot[i + 1], bot[i], (0, 0, -1), (0, 0, -1), (0, 0, -1))
        bucket.add_tri(c_top, top[i], top[i + 1], (0, 0, 1), (0, 0, 1), (0, 0, 1))


# ==============================================================================
# 1. FLAT ENLARGED LOWER DECK + FULL 360-DEG SOLID WALL + GAP POSTS & HAZARDS
# ==============================================================================
def build_lower_deck(buckets):
    segs = 96

    # Flat central dark-steel inlay disc (0 .. R_PIT) at Z_LOWER
    for si in range(segs):
        a0 = (2.0 * math.pi * si) / segs
        a1 = (2.0 * math.pi * (si + 1)) / segs
        p0 = (C0_X, C0_Y, Z_LOWER)
        p1 = (C0_X + R_PIT * math.cos(a0), C0_Y + R_PIT * math.sin(a0), Z_LOWER)
        p2 = (C0_X + R_PIT * math.cos(a1), C0_Y + R_PIT * math.sin(a1), Z_LOWER)
        buckets["pit"].add_tri(p0, p1, p2, (0, 0, 1), (0, 0, 1), (0, 0, 1))

    # Flat outer gunmetal deck (R_PIT .. R0 + 6) at Z_LOWER
    r_bands = [R_PIT, 260.0, 360.0, R0 + 6.0]
    for bi in range(len(r_bands) - 1):
        ra, rb = r_bands[bi], r_bands[bi + 1]
        for si in range(segs):
            a0 = (2.0 * math.pi * si) / segs
            a1 = (2.0 * math.pi * (si + 1)) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            buckets["deck"].add_quad(
                (C0_X + ra * c0, C0_Y + ra * s0, Z_LOWER),
                (C0_X + rb * c0, C0_Y + rb * s0, Z_LOWER),
                (C0_X + rb * c1, C0_Y + rb * s1, Z_LOWER),
                (C0_X + ra * c1, C0_Y + ra * s1, Z_LOWER),
                (0, 0, 1), (0, 0, 1), (0, 0, 1), (0, 0, 1),
            )

    # Exterior dark-slate hull skirt around enlarged R0 = 455
    hull_prof = [
        (0.0,      -36.0),
        (R0 - 80,  -36.0),
        (R0 - 15,  -22.0),
        (R0 + 18,    2.0),
        (R0 + 26,   22.0),
        (R0 + 24,   Z_LOWER),
        (R0,        Z_LOWER),
    ]
    for k in range(len(hull_prof) - 1):
        ra, za = hull_prof[k]
        rb, zb = hull_prof[k + 1]
        for si in range(segs):
            a0 = (2.0 * math.pi * si) / segs
            a1 = (2.0 * math.pi * (si + 1)) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            if ra < 0.1:
                buckets["hull"].add_tri(
                    (C0_X, C0_Y, za),
                    (C0_X + rb * c1, C0_Y + rb * s1, zb),
                    (C0_X + rb * c0, C0_Y + rb * s0, zb),
                )
            else:
                buckets["hull"].add_quad(
                    (C0_X + ra * c0, C0_Y + ra * s0, za),
                    (C0_X + rb * c0, C0_Y + rb * s0, zb),
                    (C0_X + rb * c1, C0_Y + rb * s1, zb),
                    (C0_X + ra * c1, C0_Y + ra * s1, za),
                )

    # Full 360-deg Solid Outer Bumper Wall — split cleanly into smooth arcs between LOWER_GAPS!
    wall_h = 42.0
    ri, ro = R0, R0 + 24.0
    # Build two continuous solid wall arcs spanning between the two gaps:
    # Gap 0: [2.83 - 0.15, 2.83 + 0.15] = [2.68, 2.98]
    # Gap 1: [-0.56 - 0.15, -0.56 + 0.15] = [-0.71, -0.41]
    solid_arcs = [
        (LOWER_GAPS[1][0] + LOWER_GAPS[1][1], LOWER_GAPS[0][0] - LOWER_GAPS[0][1]),
        (LOWER_GAPS[0][0] + LOWER_GAPS[0][1], LOWER_GAPS[1][0] - LOWER_GAPS[1][1] + 2.0 * math.pi),
    ]
    for a_start, a_end in solid_arcs:
        n_arc = max(24, int(round((a_end - a_start) / (2.0 * math.pi) * 128)))
        wb_i, wt_i, wb_o, wt_o = [], [], [], []
        tb_i, tt_i, tb_o, tt_o = [], [], [], []
        for k in range(n_arc + 1):
            a = a_start + (a_end - a_start) * (k / n_arc)
            c, s = math.cos(a), math.sin(a)
            wb_i.append((C0_X + ri * c, C0_Y + ri * s, Z_LOWER - 2.0))
            wb_o.append((C0_X + ro * c, C0_Y + ro * s, Z_LOWER - 2.0))
            wt_i.append((C0_X + ri * c, C0_Y + ri * s, Z_LOWER + wall_h))
            wt_o.append((C0_X + ro * c, C0_Y + ro * s, Z_LOWER + wall_h))
            tb_i.append((C0_X + (ri - 1.5) * c, C0_Y + (ri - 1.5) * s, Z_LOWER + wall_h - 1.5))
            tb_o.append((C0_X + (ro + 2.5) * c, C0_Y + (ro + 2.5) * s, Z_LOWER + wall_h - 1.5))
            tt_i.append((C0_X + (ri - 1.5) * c, C0_Y + (ri - 1.5) * s, Z_LOWER + wall_h + 6.0))
            tt_o.append((C0_X + (ro + 2.5) * c, C0_Y + (ro + 2.5) * s, Z_LOWER + wall_h + 6.0))
        add_smooth_wall_strip(buckets["deck"], wb_i, wt_i, wb_o, wt_o, closed=False)
        add_smooth_wall_strip(buckets["trim"], tb_i, tt_i, tb_o, tt_o, closed=False)

    # Solid Rounded Corner End-Posts + Glowing Red Hazard Threshold Strips at EACH Knockout Gap
    for ga, hw in LOWER_GAPS:
        for sgn in (-1.0, 1.0):
            pa = ga + sgn * hw
            px = C0_X + (R0 + 12.0) * math.cos(pa)
            py = C0_Y + (R0 + 12.0) * math.sin(pa)
            add_cyl(buckets["trim"], 15.0, Z_LOWER - 2.0, Z_LOWER + wall_h + 8.0, 18, (px, py))
            add_cyl(buckets["hazard"], 16.2, Z_LOWER + wall_h + 3.0, Z_LOWER + wall_h + 7.0, 18, (px, py))
        in_p, out_p = [], []
        for k in range(13):
            a = (ga - hw) + (2.0 * hw) * (k / 12.0)
            in_p.append((C0_X + (R0 - 16.0) * math.cos(a), C0_Y + (R0 - 16.0) * math.sin(a), Z_LOWER + 0.8))
            out_p.append((C0_X + (R0 + 4.0) * math.cos(a), C0_Y + (R0 + 4.0) * math.sin(a), Z_LOWER + 0.8))
        add_ribbon(buckets["hazard"], in_p, out_p, 1.8, closed=False)

    # 12 Exterior Structural Buttress Ribs
    for i in range(12):
        deg = i * 30.0 + 15.0
        a = math.radians(deg)
        am_n = math.atan2(math.sin(a), math.cos(a))
        if any(abs(angle_diff(am_n, ga)) < hw + 0.12 for ga, hw in LOWER_GAPS):
            continue
        rx = C0_X + (R0 + 26.0) * math.cos(a)
        ry = C0_Y + (R0 + 26.0) * math.sin(a)
        add_box(buckets["trim"], 26.0, 20.0, 92.0, (rx, ry, 20.0), rot_z_deg=deg, tilt_y_deg=10.0)


# ==============================================================================
# 2. UNIFIED SEAMLESS OVERPASS RIBBON (Ramp_Up -> Upper_Horseshoe -> Ramp_Down)
# ==============================================================================
def sample_unified_overpass_stations():
    """Return one unbroken sequence of stations along Ramp_Up -> Upper_Horseshoe -> Ramp_Down.

    Each station is a dict:
      px, py, pz      : centerline coordinates (C1-smooth S-curve Z!)
      nx, ny          : unit normal pointing toward INNER (+u, sky-hole) side
                        so -n is OUTER (-u, R1_OUT) side
      hw              : exact half-width (60.0 mm everywhere!)
      bank_w          : smoothstep weight in [0..1] blending flat (0) <-> upper radial bank (1)
      outer_wall_h    : height of continuous outer guard wall (sleek curved wing taper at floor ends)
      inner_wall_h    : height of continuous inner rail (tapers smoothly into 8mm sky-hole lip!)
    """
    stations = []
    n_up = 32
    n_arc = 64
    n_dn = 32

    # 1. Ramp_Up (t = 0 .. 1, excluding endpoint t=1 which is shared with Horseshoe start!)
    for i in range(n_up):
        t = i / n_up
        px, py, pz = bezier3(RAMP_UP_PTS, t)
        tx, ty, _ = bezier3_tan(RAMP_UP_PTS, t)
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = ty / tl, -tx / tl
        bw = smoothstep(t)
        # Sleek curved wall height ramp-up at bottom entrance (20 mm -> 38 mm)
        out_h = 20.0 + 18.0 * smoothstep(clamp(t / 0.28, 0.0, 1.0))
        # Inner guardrail rises from 20 -> 30 mm along low ramp, then smoothly blends to 8 mm sky-hole lip!
        in_low = 20.0 + 10.0 * smoothstep(clamp(t / 0.25, 0.0, 1.0))
        in_h = in_low * (1.0 - smoothstep(clamp((t - 0.58) / 0.42, 0.0, 1.0))) + 8.0 * smoothstep(clamp((t - 0.58) / 0.42, 0.0, 1.0))
        # Slight +0.35mm lift at floor entry fading out cleanly to avoid Z-fighting with flat deck
        z_lift = 0.35 * (1.0 - smoothstep(clamp(t / 0.15, 0.0, 1.0)))
        stations.append({
            "px": px, "py": py, "pz": pz + z_lift,
            "nx": nx, "ny": ny, "hw": RAMP_UP_HW,
            "bank_w": bw, "outer_wall_h": out_h, "inner_wall_h": in_h,
        })

    # 2. Upper Horseshoe (angle = UPPER_ANG_MAX_DEG -> UPPER_ANG_MIN_DEG, CW traversal)
    # Note: clockwise tangent is (sin a, -cos a), so right-normal (ty, -tx) = (-cos a, -sin a) = INWARD toward C1!
    for i in range(n_arc + 1):
        frac = i / n_arc
        a = math.radians(UPPER_ANG_MAX_DEG + (UPPER_ANG_MIN_DEG - UPPER_ANG_MAX_DEG) * frac)
        c, s = math.cos(a), math.sin(a)
        px = C1_X + R1_MID * c
        py = C1_Y + R1_MID * s
        stations.append({
            "px": px, "py": py, "pz": Z_UP_MID,
            "nx": -c, "ny": -s, "hw": 0.5 * (R1_OUT - R1_IN),
            "bank_w": 1.0, "outer_wall_h": 38.0, "inner_wall_h": 8.0,
        })

    # 3. Ramp_Down (t = 0 .. 1, skipping t=0 since it's exact same station as Horseshoe end!)
    for i in range(1, n_dn + 1):
        t = i / n_dn
        px, py, pz = bezier3(RAMP_DN_PTS, t)
        tx, ty, _ = bezier3_tan(RAMP_DN_PTS, t)
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = ty / tl, -tx / tl
        bw = smoothstep(1.0 - t)
        out_h = 20.0 + 18.0 * smoothstep(clamp((1.0 - t) / 0.28, 0.0, 1.0))
        in_low = 20.0 + 10.0 * smoothstep(clamp((1.0 - t) / 0.25, 0.0, 1.0))
        in_h = 8.0 * (1.0 - smoothstep(clamp(t / 0.42, 0.0, 1.0))) + in_low * smoothstep(clamp(t / 0.42, 0.0, 1.0))
        z_lift = 0.35 * (1.0 - smoothstep(clamp((1.0 - t) / 0.15, 0.0, 1.0)))
        stations.append({
            "px": px, "py": py, "pz": pz + z_lift,
            "nx": nx, "ny": ny, "hw": RAMP_DN_HW,
            "bank_w": bw, "outer_wall_h": out_h, "inner_wall_h": in_h,
        })

    return stations


def build_unified_overpass(buckets):
    stations = sample_unified_overpass_stations()
    u_steps = 8
    deck_thick = 16.0

    top_grid = []
    bot_grid = []

    # Outer guard wall (continuous deck body + continuous metallic trim cap)
    ow_ib, ow_it, ow_ob, ow_ot = [], [], [], []
    ot_ib, ot_it, ot_ob, ot_ot = [], [], [], []
    # Inner continuous guardrail / sky-hole rim lip
    iw_ib, iw_it, iw_ob, iw_ot = [], [], [], []
    # Continuous outer amber neon + inner cyan neon rails
    neon_out_i, neon_out_o = [], []
    neon_in_i, neon_in_o = [], []

    for st in stations:
        px, py, pz = st["px"], st["py"], st["pz"]
        nx, ny = st["nx"], st["ny"]
        hw = st["hw"]
        bw = st["bank_w"]
        out_h = st["outer_wall_h"]
        in_h = st["inner_wall_h"]

        tr, br = [], []
        for ui in range(u_steps + 1):
            u = -1.0 + 2.0 * (ui / u_steps)
            x = px + nx * hw * u
            y = py + ny * hw * u
            z = pz + bw * upper_bank_offset(u)
            zb = max(Z_LOWER - 1.5, z - deck_thick)
            tr.append((x, y, z))
            br.append((x, y, zb))
        top_grid.append(tr)
        bot_grid.append(br)

        z_outer = pz + bw * upper_bank_offset(-1.0)
        z_inner = pz + bw * upper_bank_offset(1.0)

        # Outer continuous guard wall (u = -1 side, matching Upper_OuterWall 20 mm width!)
        z_ow_bot = max(Z_LOWER - 1.5, z_outer - deck_thick)
        ow_ib.append((px - nx * (hw - 2.0),  py - ny * (hw - 2.0),  z_ow_bot))
        ow_ob.append((px - nx * (hw + 18.0), py - ny * (hw + 18.0), z_ow_bot))
        ow_it.append((px - nx * (hw - 2.0),  py - ny * (hw - 2.0),  z_outer + out_h))
        ow_ot.append((px - nx * (hw + 18.0), py - ny * (hw + 18.0), z_outer + out_h))
        # Continuous metallic trim cap crowning the entire outer wall
        ot_ib.append((px - nx * (hw - 3.5),  py - ny * (hw - 3.5),  z_outer + out_h - 1.5))
        ot_ob.append((px - nx * (hw + 20.5), py - ny * (hw + 20.5), z_outer + out_h - 1.5))
        ot_it.append((px - nx * (hw - 3.5),  py - ny * (hw - 3.5),  z_outer + out_h + 5.5))
        ot_ot.append((px - nx * (hw + 20.5), py - ny * (hw + 20.5), z_outer + out_h + 5.5))

        # Inner continuous guardrail / sky-hole rim lip (u = +1 side)
        z_iw_bot = max(Z_LOWER - 1.5, z_inner - deck_thick)
        iw_ib.append((px + nx * (hw - 4.0),  py + ny * (hw - 4.0),  z_iw_bot))
        iw_ob.append((px + nx * (hw + 10.0), py + ny * (hw + 10.0), z_iw_bot))
        iw_it.append((px + nx * (hw - 4.0),  py + ny * (hw - 4.0),  z_inner + in_h))
        iw_ot.append((px + nx * (hw + 10.0), py + ny * (hw + 10.0), z_inner + in_h))

        # Continuous neon tracks seated flush on the deck surface (18mm from outer edge, 26mm from inner edge)
        u_no = -(hw - 18.0) / hw
        u_ni =  (hw - 26.0) / hw
        z_no = pz + bw * upper_bank_offset(u_no) + 1.0
        z_ni = pz + bw * upper_bank_offset(u_ni) + 1.0
        neon_out_i.append((px - nx * (hw - 20.5), py - ny * (hw - 20.5), z_no))
        neon_out_o.append((px - nx * (hw - 15.5), py - ny * (hw - 15.5), z_no))
        neon_in_i.append((px + nx * (hw - 28.5),  py + ny * (hw - 28.5),  z_ni))
        neon_in_o.append((px + nx * (hw - 23.5),  py + ny * (hw - 23.5),  z_ni))

    # Emit ONE continuous smooth-shaded deck top, underside, and left/right fascia skirts!
    buckets["deck"].add_smooth_grid(top_grid, force_up=True)
    buckets["deck"].add_smooth_grid(bot_grid, flip=True)
    buckets["deck"].add_smooth_grid([[bot_grid[i][0], top_grid[i][0]] for i in range(len(stations))])
    buckets["deck"].add_smooth_grid([[top_grid[i][-1], bot_grid[i][-1]] for i in range(len(stations))])

    # Emit continuous unbroken outer guard wall, trim cap, inner rail/lip, and dual-tone neon tracks!
    add_smooth_wall_strip(buckets["deck"], ow_ib, ow_it, ow_ob, ow_ot, closed=False)
    add_smooth_wall_strip(buckets["trim"], ot_ib, ot_it, ot_ob, ot_ot, closed=False)
    add_smooth_wall_strip(buckets["trim"], iw_ib, iw_it, iw_ob, iw_ot, closed=False)
    add_ribbon(buckets["neon_amber"], neon_out_i, neon_out_o, 2.0, closed=False)
    add_ribbon(buckets["neon_cyan"],  neon_in_i,  neon_in_o,  2.0, closed=False)

    # 3 Structural Support Piers standing cleanly on flat Z_LOWER deck (exact match to OBB colliders!)
    for deg in PIER_DEGS:
        a = math.radians(deg)
        px = C1_X + PIER_R * math.cos(a)
        py = C1_Y + PIER_R * math.sin(a)
        z_bot = Z_LOWER - 2.0
        z_top = 142.0
        z_mid = 0.5 * (z_bot + z_top)
        h = z_top - z_bot
        add_box(buckets["hull"], 34.0, 26.0, h, (px, py, z_mid), rot_z_deg=deg)
        add_box(buckets["trim"], 40.0, 14.0, h, (px + 4.0 * math.cos(a), py + 4.0 * math.sin(a), z_mid), rot_z_deg=deg)
        add_box(buckets["neon_cyan"], 39.0, 31.0, 4.0, (px, py, Z_LOWER + 2.5), rot_z_deg=deg)


# ==============================================================================
# 3. FLAT LOWER DECK NEON TRACKS & 5 ELEMENTAL BUFF PAD SOCKETS
# ==============================================================================
def build_neon_and_pads(buckets):
    z_off = 1.0

    def add_circle_neon(cx, cy, r_mm, width, z_fn, bucket, segs=72):
        in_p, out_p = [], []
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            ri, ro = r_mm - width * 0.5, r_mm + width * 0.5
            z = z_fn(r_mm) + z_off
            in_p.append((cx + ri * math.cos(a), cy + ri * math.sin(a), z))
            out_p.append((cx + ro * math.cos(a), cy + ro * math.sin(a), z))
        add_ribbon(bucket, in_p, out_p, 1.8, closed=True)

    add_circle_neon(C0_X, C0_Y, R_PIT, 5.5, z_lower_main, buckets["neon_amber"], segs=72)
    add_circle_neon(C0_X, C0_Y, 310.0, 4.8, z_lower_main, buckets["neon_cyan"], segs=80)
    add_circle_neon(C0_X, C0_Y, R0 - 22.0, 4.4, z_lower_main, buckets["neon_amber"], segs=80)
    add_circle_neon(C1_X, C1_Y, 102.0, 4.8, z_lower_main, buckets["neon_cyan"], segs=48)

    pad_bucket_map = {
        "lightning": buckets["pad_light"],
        "flame":     buckets["pad_flame"],
        "shield":    buckets["pad_shield"],
        "gear":      buckets["pad_gear"],
        "vortex":    buckets["pad_vortex"],
    }
    for px, py, tier, kind in BUFF_PADS:
        rp = 24.0 if kind != "vortex" else 34.0
        in_p, out_p = [], []
        for s in range(24):
            a = (2.0 * math.pi * s) / 24.0
            xi, yi = px + (rp - 5.0) * math.cos(a), py + (rp - 5.0) * math.sin(a)
            xo, yo = px + rp * math.cos(a), py + rp * math.sin(a)
            if tier == 0:
                zi = Z_LOWER + 1.6
                zo = Z_LOWER + 1.6
            else:
                zi = z_upper(math.hypot(xi - C1_X, yi - C1_Y)) + 1.6
                zo = z_upper(math.hypot(xo - C1_X, yo - C1_Y)) + 1.6
            in_p.append((xi, yi, zi))
            out_p.append((xo, yo, zo))
        add_ribbon(pad_bucket_map[kind], in_p, out_p, 2.2, closed=True)


def write_glb(path, mesh_name, bucket_list):
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    materials = []
    primitives = []
    used_exts = set()

    def pad4():
        rem = len(bin_buf) % 4
        if rem:
            bin_buf.extend(b"\x00" * (4 - rem))

    for b in bucket_list:
        if not b.indices:
            continue
        mat_idx = len(materials)
        materials.append(b.mat_def)
        for k in b.mat_def.get("extensions", {}):
            used_exts.add(k)

        pad4()
        pos_off = len(bin_buf)
        xs = [p[0] for p in b.positions]
        ys = [p[1] for p in b.positions]
        zs = [p[2] for p in b.positions]
        for p in b.positions:
            bin_buf.extend(struct.pack("<fff", *p))
        pos_len = len(bin_buf) - pos_off
        bv_pos = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": pos_off, "byteLength": pos_len, "target": 34962})
        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos,
            "componentType": 5126,
            "count": len(b.positions),
            "type": "VEC3",
            "min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)],
        })

        pad4()
        nrm_off = len(bin_buf)
        for n in b.normals:
            bin_buf.extend(struct.pack("<fff", *n))
        nrm_len = len(bin_buf) - nrm_off
        bv_nrm = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": nrm_off, "byteLength": nrm_len, "target": 34962})
        acc_nrm = len(accessors)
        accessors.append({
            "bufferView": bv_nrm,
            "componentType": 5126,
            "count": len(b.normals),
            "type": "VEC3",
        })

        pad4()
        idx_off = len(bin_buf)
        for i in b.indices:
            bin_buf.extend(struct.pack("<I", i))
        idx_len = len(bin_buf) - idx_off
        bv_idx = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": idx_off, "byteLength": idx_len, "target": 34963})
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5125,
            "count": len(b.indices),
            "type": "SCALAR",
        })

        primitives.append({
            "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm},
            "indices": acc_idx,
            "material": mat_idx,
            "mode": 4,
        })

    pad4()
    gltf = {
        "asset": {"version": "2.0", "generator": "beyblade-duel-3d pure-python Sky Overpass v3.1 glTF builder"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": mesh_name, "mesh": 0}],
        "meshes": [{"name": mesh_name + "_Mesh", "primitives": primitives}],
        "materials": materials,
        "bufferViews": buffer_views,
        "accessors": accessors,
        "buffers": [{"byteLength": len(bin_buf)}],
    }
    if used_exts:
        gltf["extensionsUsed"] = sorted(used_exts)

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)

    tris = sum(len(b.indices) // 3 for b in bucket_list)
    return total_len, tris


def main():
    buckets = build_buckets()
    build_lower_deck(buckets)
    build_unified_overpass(buckets)
    build_neon_and_pads(buckets)

    nbytes, tris = write_glb(GLB_OUT, "Sky_Overpass_Stadium", list(buckets.values()))
    print(f"=== SKY OVERPASS v3.1 SEAMLESS GLB EXPORTED: {GLB_OUT} ({nbytes/1024:.1f} KB, {tris} tris) ===")


if __name__ == "__main__":
    main()
