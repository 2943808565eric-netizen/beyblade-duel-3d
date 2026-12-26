#!/usr/bin/env python3
"""Pure-Python zero-dependency glTF 2.0 (.glb) PBR builder for the 3 non-circular stadiums.

Generates:
  - assets/models/maps/twin_valley_stadium.glb  (∞ 双核裂谷)
  - assets/models/maps/hex_wave_stadium.glb     (✦ 六芒星波纹)
  - assets/models/maps/quad_dome_stadium.glb    (❖ 四叶丘陵)

Uses the exact same 1:1 mathematical definitions as beyblade_duel_3d.html and
blender_assets/scripts/build_other_stadiums.py (1 mm = 1.0 game unit, STADIUM_GLB_SCALE = 1000.0).
Outputs glTF Y-up coordinates matching Blender's export_yup=True so parseGLBToSubmeshes maps
(x, z, -y) back to exact game (x, y, z).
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
MAPS_DIR = os.path.join(WORKSPACE, "assets", "models", "maps")
os.makedirs(MAPS_DIR, exist_ok=True)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def angle_diff(a, b):
    d = a - b
    while d > math.pi:
        d -= 2.0 * math.pi
    while d < -math.pi:
        d += 2.0 * math.pi
    return d


def in_gap(angle, gaps, margin=0.0):
    for ga, hw in gaps:
        if abs(angle_diff(angle, ga)) < (hw - margin):
            return True
    return False


def to_gltf_yup_pos(x, y, z):
    return (x * MM, z * MM, -y * MM)


def to_gltf_yup_nrm(nx, ny, nz):
    l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / l, nz / l, -ny / l)


def surf_normal(height_z, x, y, eps=2.5):
    dzdx = (height_z(x + eps, y) - height_z(x - eps, y)) / (2.0 * eps)
    dzdy = (height_z(x, y + eps) - height_z(x, y - eps)) / (2.0 * eps)
    return (-dzdx, -dzdy, 1.0)


def tri_normal(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    return (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


class MeshBucket:
    def __init__(self, mat_def):
        self.mat_def = mat_def
        self.positions = []  # glTF Y-up float32 triples
        self.normals = []    # glTF Y-up float32 triples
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


def write_glb(path, mesh_name, buckets):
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

    for b in buckets:
        if not b.indices:
            continue
        mat_idx = len(materials)
        materials.append(b.mat_def)
        for k in b.mat_def.get("extensions", {}):
            used_exts.add(k)

        # POSITION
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

        # NORMAL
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

        # INDICES (uint32)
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
        "asset": {"version": "2.0", "generator": "beyblade-duel-3d pure-python glTF builder"},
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

    tris = sum(len(b.indices) // 3 for b in buckets)
    return total_len, tris


# Exact formulas shared 1:1 with beyblade_duel_3d.html and build_other_stadiums.py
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
            "deck": (0.20, 0.28, 0.39),
            "inner": (0.14, 0.20, 0.31),
            "hull": (0.14, 0.19, 0.27),
            "trim": (0.42, 0.50, 0.62),
            "rail": (0.14, 0.86, 1.00),
            "accent": (1.00, 0.54, 0.16),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 18,
        "buttress_count": 12,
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
            "deck": (0.22, 0.26, 0.39),
            "inner": (0.17, 0.20, 0.33),
            "hull": (0.14, 0.17, 0.26),
            "trim": (0.68, 0.54, 0.32),
            "rail": (0.30, 0.88, 1.00),
            "accent": (0.78, 0.44, 1.00),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 20,
        "buttress_count": 12,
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
            "deck": (0.18, 0.29, 0.34),
            "inner": (0.13, 0.22, 0.29),
            "hull": (0.12, 0.19, 0.24),
            "trim": (0.50, 0.60, 0.54),
            "rail": (0.20, 0.94, 0.62),
            "accent": (0.98, 0.78, 0.20),
            "hazard": (1.00, 0.24, 0.18),
        },
        "segs": 96,
        "rings": 18,
        "buttress_count": 12,
    },
]


def add_surface_ring(bucket, bound_r, height_z, u_center, half_u, segs, z_off=0.9):
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        R0, R1 = bound_r(a0), bound_r(a1)
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        ua = max(0.01, u_center - half_u)
        ub = min(1.01, u_center + half_u)
        xy = [
            (c0 * R0 * ua, s0 * R0 * ua),
            (c0 * R0 * ub, s0 * R0 * ub),
            (c1 * R1 * ub, s1 * R1 * ub),
            (c1 * R1 * ua, s1 * R1 * ua),
        ]
        pts = [(x, y, height_z(x, y) + z_off) for x, y in xy]
        nrms = [surf_normal(height_z, x, y) for x, y in xy]
        bucket.add_quad(*pts, *nrms, force_up=True)


def add_circle_ring(bucket, cx, cy, r_in, r_out, height_z, segs=36, z_off=1.0):
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        xy = [
            (cx + r_in * math.cos(a0), cy + r_in * math.sin(a0)),
            (cx + r_out * math.cos(a0), cy + r_out * math.sin(a0)),
            (cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)),
            (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)),
        ]
        pts = [(x, y, height_z(x, y) + z_off) for x, y in xy]
        nrms = [surf_normal(height_z, x, y) for x, y in xy]
        bucket.add_quad(*pts, *nrms, force_up=True)


def add_radial_strut(bucket, bound_r, height_z, angle, width_mm, u0=0.08, u1=0.95, steps=12, z_off=1.0):
    ca, sa = math.cos(angle), math.sin(angle)
    nx, ny = -sa, ca
    R = bound_r(angle)
    hw = width_mm * 0.5
    for k in range(steps):
        ua = u0 + (u1 - u0) * (k / steps)
        ub = u0 + (u1 - u0) * ((k + 1) / steps)
        ax, ay = ca * R * ua, sa * R * ua
        bx, by = ca * R * ub, sa * R * ub
        xy = [
            (ax + nx * hw, ay + ny * hw),
            (bx + nx * hw, by + ny * hw),
            (bx - nx * hw, by - ny * hw),
            (ax - nx * hw, ay - ny * hw),
        ]
        pts = [(x, y, height_z(x, y) + z_off) for x, y in xy]
        nrms = [surf_normal(height_z, x, y) for x, y in xy]
        bucket.add_quad(*pts, *nrms, force_up=True)


def build_stadium_glb(spec):
    sid = spec["id"]
    pal = spec["palette"]
    bound_r = spec["bound_r"]
    height_z = spec["height_z"]
    gaps = spec["gaps"]
    segs = spec["segs"]
    rings = spec["rings"]

    b_inner = MeshBucket(make_mat_def(f"{sid}_Inner", pal["inner"], metallic=0.80, roughness=0.28, coat=0.18))
    b_deck = MeshBucket(make_mat_def(f"{sid}_Deck", pal["deck"], metallic=0.76, roughness=0.32, coat=0.14))
    b_hull = MeshBucket(make_mat_def(f"{sid}_Hull", pal["hull"], metallic=0.70, roughness=0.38, coat=0.08))
    b_trim = MeshBucket(make_mat_def(f"{sid}_Trim", pal["trim"], metallic=0.86, roughness=0.22, coat=0.22))
    b_rail = MeshBucket(make_mat_def(f"{sid}_Rail", pal["rail"], metallic=0.12, roughness=0.18, emission=pal["rail"], emission_str=1.6))
    b_accent = MeshBucket(make_mat_def(f"{sid}_Accent", pal["accent"], metallic=0.15, roughness=0.18, emission=pal["accent"], emission_str=1.6))
    b_haz = MeshBucket(make_mat_def(f"{sid}_Hazard", pal["hazard"], metallic=0.10, roughness=0.22, emission=pal["hazard"], emission_str=2.0))

    # 1. Sculpted Bowl (two-tone concentric bands with smooth analytical normals!)
    split_u = 0.56
    for u_start, u_end, n_r, bucket in [
        (0.0, split_u, rings // 2, b_inner),
        (split_u, 1.01, rings - rings // 2, b_deck),
    ]:
        for ri in range(n_r):
            u0 = u_start + (u_end - u_start) * (ri / n_r)
            u1 = u_start + (u_end - u_start) * ((ri + 1) / n_r)
            for si in range(segs):
                a0 = 2.0 * math.pi * si / segs
                a1 = 2.0 * math.pi * (si + 1) / segs
                R0, R1 = bound_r(a0), bound_r(a1)
                c0, s0 = math.cos(a0), math.sin(a0)
                c1, s1 = math.cos(a1), math.sin(a1)
                if ri == 0 and u_start == 0.0:
                    p0 = (0.0, 0.0, height_z(0.0, 0.0))
                    p1 = (c0 * R0 * u1, s0 * R0 * u1, height_z(c0 * R0 * u1, s0 * R0 * u1))
                    p2 = (c1 * R1 * u1, s1 * R1 * u1, height_z(c1 * R1 * u1, s1 * R1 * u1))
                    bucket.add_tri(
                        p0, p1, p2,
                        surf_normal(height_z, 0.0, 0.0),
                        surf_normal(height_z, p1[0], p1[1]),
                        surf_normal(height_z, p2[0], p2[1]),
                        force_up=True,
                    )
                else:
                    xy = [
                        (c0 * R0 * u0, s0 * R0 * u0),
                        (c0 * R0 * u1, s0 * R0 * u1),
                        (c1 * R1 * u1, s1 * R1 * u1),
                        (c1 * R1 * u0, s1 * R1 * u0),
                    ]
                    pts = [(x, y, height_z(x, y)) for x, y in xy]
                    nrms = [surf_normal(height_z, x, y) for x, y in xy]
                    bucket.add_quad(*pts, *nrms, force_up=True)

    # 2. Outer Flange, Skirt, Bumper Walls, Neon Rails & Gap Hazards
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
            b_haz.add_quad(
                (c0 * (R0 - 6.0), s0 * (R0 - 6.0), z0 + 2.5),
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 + 2.5),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 + 2.5),
                (c1 * (R1 - 6.0), s1 * (R1 - 6.0), z1 + 2.5),
                force_up=True,
            )
            b_haz.add_quad(
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 - 12.0),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 - 12.0),
                (c1 * (R1 + 8.0), s1 * (R1 + 8.0), z1 + 2.5),
                (c0 * (R0 + 8.0), s0 * (R0 + 8.0), z0 + 2.5),
            )
            continue

        # Outer flange & skirt
        b_hull.add_quad(
            (c0 * R0, s0 * R0, z0 + 2.0),
            (c0 * (R0 + 36.0), s0 * (R0 + 36.0), z0 + 2.0),
            (c1 * (R1 + 36.0), s1 * (R1 + 36.0), z1 + 2.0),
            (c1 * R1, s1 * R1, z1 + 2.0),
            force_up=True,
        )
        b_hull.add_quad(
            (c0 * (R0 + 36.0), s0 * (R0 + 36.0), z0 + 2.0),
            (c0 * (R0 + 18.0), s0 * (R0 + 18.0), z0 - 44.0),
            (c1 * (R1 + 18.0), s1 * (R1 + 18.0), z1 - 44.0),
            (c1 * (R1 + 36.0), s1 * (R1 + 36.0), z1 + 2.0),
        )

        # Bumper wall top cap + inner + outer
        w_in0, w_in1 = R0 + 1.0, R1 + 1.0
        w_out0, w_out1 = R0 + 19.0, R1 + 19.0
        b_trim.add_quad(
            (c0 * w_in0, s0 * w_in0, z0 + h_wall),
            (c0 * w_out0, s0 * w_out0, z0 + h_wall),
            (c1 * w_out1, s1 * w_out1, z1 + h_wall),
            (c1 * w_in1, s1 * w_in1, z1 + h_wall),
            force_up=True,
        )
        b_hull.add_quad(
            (c1 * w_in1, s1 * w_in1, z1),
            (c0 * w_in0, s0 * w_in0, z0),
            (c0 * w_in0, s0 * w_in0, z0 + h_wall),
            (c1 * w_in1, s1 * w_in1, z1 + h_wall),
        )
        b_hull.add_quad(
            (c0 * w_out0, s0 * w_out0, z0),
            (c1 * w_out1, s1 * w_out1, z1),
            (c1 * w_out1, s1 * w_out1, z1 + h_wall),
            (c0 * w_out0, s0 * w_out0, z0 + h_wall),
        )

        # Neon inner rail strip
        ri0, ri1 = R0 - 0.4, R1 - 0.4
        ro0, ro1 = R0 + 3.0, R1 + 3.0
        b_rail.add_quad(
            (c1 * ri1, s1 * ri1, z1 + 14.0),
            (c0 * ri0, s0 * ri0, z0 + 14.0),
            (c0 * ri0, s0 * ri0, z0 + 21.5),
            (c1 * ri1, s1 * ri1, z1 + 21.5),
        )
        b_rail.add_quad(
            (c0 * ri0, s0 * ri0, z0 + 21.5),
            (c0 * ro0, s0 * ro0, z0 + 21.5),
            (c1 * ro1, s1 * ro1, z1 + 21.5),
            (c1 * ri1, s1 * ri1, z1 + 21.5),
            force_up=True,
        )

    # 3. Exterior Buttresses
    n_but = spec["buttress_count"]
    for bi in range(n_but):
        ang = (2.0 * math.pi * bi) / n_but + (math.pi / n_but if sid == "twin_valley" else 0.0)
        if in_gap(ang, gaps, margin=-0.06):
            continue
        R = bound_r(ang)
        z_rim = height_z(math.cos(ang) * R, math.sin(ang) * R)
        hw = 0.032
        p_in, p_out = R + 16.0, R + 42.0
        z_bot, z_top = z_rim - 38.0, z_rim + h_wall + 5.0
        cm, sm = math.cos(ang - hw), math.sin(ang - hw)
        cp, sp = math.cos(ang + hw), math.sin(ang + hw)
        v = [
            (cm * p_in, sm * p_in, z_bot),
            (cp * p_in, sp * p_in, z_bot),
            (cp * p_out, sp * p_out, z_bot),
            (cm * p_out, sm * p_out, z_bot),
            (cm * p_in, sm * p_in, z_top),
            (cp * p_in, sp * p_in, z_top),
            (cp * p_out, sp * p_out, z_top - 12.0),
            (cm * p_out, sm * p_out, z_top - 12.0),
        ]
        b_trim.add_quad(v[0], v[3], v[2], v[1])
        b_trim.add_quad(v[4], v[5], v[6], v[7], force_up=True)
        b_trim.add_quad(v[1], v[2], v[6], v[5])
        b_trim.add_quad(v[2], v[3], v[7], v[6])
        b_trim.add_quad(v[3], v[0], v[4], v[7])
        b_trim.add_quad(v[0], v[1], v[5], v[4])

    # 4. Signature Arena Surface Neon Lines
    add_surface_ring(b_accent, bound_r, height_z, split_u, 0.011, segs, z_off=0.95)
    add_surface_ring(b_rail, bound_r, height_z, 0.84, 0.008, segs, z_off=0.95)

    if sid == "twin_valley":
        for cx in (-172.0, 172.0):
            add_circle_ring(b_rail, cx, 0.0, 82.0, 90.0, height_z, segs=36, z_off=1.05)
            add_circle_ring(b_accent, cx, 0.0, 38.0, 44.0, height_z, segs=28, z_off=1.05)
        for side in (-1.0, 1.0):
            add_radial_strut(b_accent, bound_r, height_z, side * math.pi * 0.5, 10.0, u0=0.05, u1=0.84, steps=10, z_off=1.1)
    elif sid == "hex_wave":
        for k in range(6):
            add_radial_strut(b_accent, bound_r, height_z, k * math.pi / 3.0, 8.0, u0=0.14, u1=0.92, steps=12, z_off=1.05)
        add_surface_ring(b_rail, bound_r, height_z, 0.34, 0.009, segs, z_off=1.05)
        add_circle_ring(b_accent, 0.0, 0.0, 44.0, 52.0, height_z, segs=36, z_off=1.05)
    elif sid == "quad_dome":
        add_circle_ring(b_accent, 0.0, 0.0, 56.0, 66.0, height_z, segs=40, z_off=1.1)
        add_circle_ring(b_rail, 0.0, 0.0, 102.0, 110.0, height_z, segs=44, z_off=1.05)
        for k in range(4):
            ang = k * math.pi * 0.5
            vx, vy = math.cos(ang) * 208.0, math.sin(ang) * 208.0
            add_circle_ring(b_rail, vx, vy, 34.0, 40.0, height_z, segs=24, z_off=1.05)
            add_radial_strut(b_accent, bound_r, height_z, ang + math.pi * 0.25, 7.5, u0=0.22, u1=0.88, steps=10, z_off=1.0)

    # 5. Machined Sockets for Spring Pads & Energy Crystals
    for px, py, prad in spec["spring_pads"]:
        add_circle_ring(b_trim, px, py, prad * 0.92, prad * 1.18, height_z, segs=24, z_off=0.85)
        add_circle_ring(b_rail, px, py, prad * 1.18, prad * 1.28, height_z, segs=24, z_off=0.95)
    for cx, cy, crad in spec["crystals"]:
        add_circle_ring(b_trim, cx, cy, crad * 0.85, crad * 1.26, height_z, segs=20, z_off=0.85)
        add_circle_ring(b_accent, cx, cy, crad * 1.26, crad * 1.42, height_z, segs=20, z_off=0.95)

    out_path = os.path.join(MAPS_DIR, f"{sid}_stadium.glb")
    size_bytes, tris = write_glb(
        out_path, spec["name"],
        [b_inner, b_deck, b_hull, b_trim, b_rail, b_accent, b_haz],
    )
    print(f"OK  {out_path}  ({size_bytes/1024:.1f} KB, {tris} tris)")


def main():
    for spec in STADIUM_SPECS:
        build_stadium_glb(spec)


if __name__ == "__main__":
    main()
