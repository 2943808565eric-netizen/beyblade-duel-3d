"""
Blender 5.3 Unified 4-Series Modular Beyblade Modeling Pipeline (20 Detachable Parts + 4 Assembled GLBs)
Strictly designed from the 4 reference exploded-view concept designs:
  1. attack  (烈焰 BLAZE)  : Low-drag ruby hex-diamond crystal cap, obsidian/gold 6-claw energy ring,
                             crimson/silver 3-wing swept uppercut attack ring, compact 8-tooth star weight disk,
                             squat wide-flat rubber grip driver tip.
  2. defense (玄岩 AEGIS)  : Thick arched emerald-teal shield crystal cap, bronze/jade 4-shield energy ring,
                             spike-free thick steel armor ring w/ 8 black rubber shock blocks,
                             extra-wide solid antique brass heavy disk, chunky hemisphere ball tip.
  3. stamina (苍穹 AERO)   : Smooth circular low-drag sky-blue crystal cap, champagne-gold/pearl swirl energy ring,
                             large thin-wall spike-free silver/cyan flywheel, 8-spoke skeleton outer-mass disk,
                             tall slender stainless needle point tip.
  4. balance (烈风 GALE)   : Classic hex purple-gold crystal cap, amethyst/gold 4-wing emerald-gem energy ring,
                             silver/purple/gold 4-wing compound blade+arc attack ring,
                             6-gold-block balanced hex-rim disk, semi-flat compound driver tip with center nub.

Universal Modular Interface (all 20 parts cross-compatible in 5-layer workshop!):
  Z =  0.0 .. 13.5 mm : 05_Tip
  Z = 10.6 .. 15.4 mm : 04_WeightDisk
  Z = 14.6 .. 21.8 mm : 03_AttackRing
  Z = 20.4 .. 25.0 mm : 02_EnergyRing
  Z = 18.0 .. 28.8 mm : 01_Cap (head 23.8..28.8 + threaded locking stem 18.0..24.4)
"""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

MM = 0.001

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
BLEND_OUT = os.path.join(WORKSPACE, "blender_assets", "all_4_beyblades.blend")
RENDER_DIR = os.path.join(WORKSPACE, "blender_assets", "renders")
MODELS_ROOT = os.path.join(WORKSPACE, "assets", "models")

os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)
for _s in ("attack", "defense", "stamina", "balance"):
    os.makedirs(os.path.join(MODELS_ROOT, _s), exist_ok=True)


# ==============================================================================
# 1. CORE SCENE & MATERIAL HELPERS
# ==============================================================================
def clear_everything():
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


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_bsdf(bsdf, names, val):
    if isinstance(names, str):
        names = [names]
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = val
            return


def make_mat(
    name,
    color,
    metallic=0.0,
    roughness=0.32,
    coat=0.0,
    coat_rough=0.08,
    transmission=0.0,
    ior=1.54,
    alpha=1.0,
    emission=None,
    emission_str=0.0,
    bump_str=0.0,
    bump_scale=400.0,
):
    mat = bpy.data.materials.new(name=name)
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
    set_bsdf(bsdf, ["Coat Roughness", "Clearcoat Roughness"], coat_rough)
    set_bsdf(bsdf, ["Transmission Weight", "Transmission"], transmission)
    set_bsdf(bsdf, "IOR", ior)
    set_bsdf(bsdf, "Alpha", alpha)
    if emission is not None and emission_str > 0.0:
        set_bsdf(bsdf, ["Emission Color", "Emission"], (*emission, 1.0))
        set_bsdf(bsdf, "Emission Strength", emission_str)
    if bump_str > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = bump_scale
        ns.inputs["Detail"].default_value = 5.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump_str
        bp.inputs["Distance"].default_value = 0.00012
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_all_materials():
    return {
        # Shared precision metals & plastics
        "steel_bright": make_mat("Mat_Steel_Bright", (0.76, 0.81, 0.87), metallic=0.96, roughness=0.19, coat=0.2, bump_str=0.03),
        "steel_satin":  make_mat("Mat_Steel_Satin",  (0.56, 0.62, 0.69), metallic=0.94, roughness=0.27, bump_str=0.035),
        "gunmetal":     make_mat("Mat_Gunmetal",     (0.18, 0.21, 0.26), metallic=0.90, roughness=0.30, bump_str=0.03),
        "dark_iron":    make_mat("Mat_Dark_Iron",    (0.10, 0.12, 0.16), metallic=0.88, roughness=0.34),
        "rubber_black": make_mat("Mat_Rubber_Black", (0.045, 0.055, 0.072), metallic=0.02, roughness=0.62, coat=0.05),
        "chrome":       make_mat("Mat_Chrome",       (0.90, 0.93, 0.98), metallic=0.99, roughness=0.09, coat=0.3),

        # 1. Attack (Blaze) — Ruby crystal, obsidian black, crimson alloy, molten gold
        "atk_ruby_crystal": make_mat("Mat_Atk_RubyCrystal", (0.86, 0.04, 0.10), metallic=0.02, roughness=0.08, coat=1.0, coat_rough=0.03, transmission=0.76, ior=1.60, alpha=0.84),
        "atk_ruby_stem":    make_mat("Mat_Atk_RubyStem",    (0.68, 0.05, 0.09), metallic=0.15, roughness=0.26, coat=0.4),
        "atk_crimson":      make_mat("Mat_Atk_Crimson",     (0.66, 0.06, 0.08), metallic=0.78, roughness=0.24, coat=0.45),
        "atk_obsidian":     make_mat("Mat_Atk_Obsidian",    (0.06, 0.065, 0.08), metallic=0.25, roughness=0.30, coat=0.35),
        "atk_flame_gold":   make_mat("Mat_Atk_FlameGold",   (0.98, 0.68, 0.12), metallic=0.88, roughness=0.18, emission=(0.98, 0.56, 0.08), emission_str=0.95),
        "atk_ember_red":    make_mat("Mat_Atk_EmberRed",    (0.95, 0.16, 0.05), metallic=0.20, roughness=0.18, emission=(0.95, 0.22, 0.05), emission_str=1.3),

        # 2. Defense (Aegis) — Emerald-teal crystal, antique bronze, jade green, heavy antique brass
        "def_teal_crystal": make_mat("Mat_Def_TealCrystal", (0.04, 0.58, 0.64), metallic=0.02, roughness=0.09, coat=1.0, coat_rough=0.03, transmission=0.78, ior=1.58, alpha=0.82),
        "def_teal_stem":    make_mat("Mat_Def_TealStem",    (0.06, 0.44, 0.48), metallic=0.15, roughness=0.28, coat=0.35),
        "def_bronze":       make_mat("Mat_Def_Bronze",      (0.64, 0.44, 0.20), metallic=0.92, roughness=0.26, coat=0.25, bump_str=0.035),
        "def_brass_heavy":  make_mat("Mat_Def_BrassHeavy",  (0.68, 0.48, 0.18), metallic=0.95, roughness=0.24, bump_str=0.04),
        "def_jade":         make_mat("Mat_Def_Jade",        (0.05, 0.36, 0.24), metallic=0.30, roughness=0.22, coat=0.65),
        "def_gold_crest":   make_mat("Mat_Def_GoldCrest",   (0.92, 0.74, 0.24), metallic=0.96, roughness=0.14, emission=(0.85, 0.65, 0.18), emission_str=0.55),

        # 3. Stamina (Aero) — Sky-blue crystal, champagne gold, pearl white, cyan accent
        "sta_sky_crystal":  make_mat("Mat_Sta_SkyCrystal",  (0.06, 0.58, 0.94), metallic=0.02, roughness=0.07, coat=1.0, coat_rough=0.02, transmission=0.80, ior=1.56, alpha=0.80),
        "sta_sky_stem":     make_mat("Mat_Sta_SkyStem",     (0.08, 0.48, 0.82), metallic=0.15, roughness=0.25, coat=0.4),
        "sta_gold":         make_mat("Mat_Sta_ChampGold",   (0.82, 0.66, 0.26), metallic=0.94, roughness=0.20, coat=0.25),
        "sta_pearl":        make_mat("Mat_Sta_PearlWhite",  (0.88, 0.90, 0.92), metallic=0.18, roughness=0.16, coat=0.75),
        "sta_cyan_inlay":   make_mat("Mat_Sta_CyanInlay",   (0.08, 0.76, 0.92), metallic=0.35, roughness=0.16, emission=(0.12, 0.82, 0.98), emission_str=1.05),
        "sta_crest_glow":   make_mat("Mat_Sta_CrestGlow",   (0.55, 0.95, 1.0),  metallic=0.20, roughness=0.12, emission=(0.35, 0.92, 1.0),  emission_str=1.35),

        # 4. Balance (Gale — Purple & Gold 4-Wing Reference!)
        "bal_purple_cryst": make_mat("Mat_Bal_PurpleCryst", (0.44, 0.10, 0.82), metallic=0.02, roughness=0.08, coat=1.0, coat_rough=0.03, transmission=0.76, ior=1.59, alpha=0.84),
        "bal_purple_body":  make_mat("Mat_Bal_PurpleBody",  (0.38, 0.12, 0.68), metallic=0.45, roughness=0.22, coat=0.60),
        "bal_royal_gold":   make_mat("Mat_Bal_RoyalGold",   (0.84, 0.64, 0.20), metallic=0.95, roughness=0.20, coat=0.30, bump_str=0.025),
        "bal_emerald_gem":  make_mat("Mat_Bal_EmeraldGem",  (0.46, 0.92, 0.18), metallic=0.12, roughness=0.10, emission=(0.45, 0.96, 0.18), emission_str=1.25),
        "bal_gold_crest":   make_mat("Mat_Bal_GoldCrest",   (0.96, 0.78, 0.28), metallic=0.95, roughness=0.12, emission=(0.95, 0.72, 0.22), emission_str=0.80),
    }


# ==============================================================================
# 2. BMESH GEOMETRY PRIMITIVES (Watertight, Beveled, Clean Normals)
# ==============================================================================
def finalize_mesh(bm, name, mat, col, smooth_deg=35.0, bevel_mm=0.0, bevel_segs=2):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    if mat is not None:
        obj.data.materials.append(mat)
    if bevel_mm > 0.0:
        bev = obj.modifiers.new("Bevel", "BEVEL")
        bev.width = bevel_mm * MM
        bev.segments = bevel_segs
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(smooth_deg)
    if smooth_deg is not None and smooth_deg < 179.0:
        es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(smooth_deg)
    return obj


def apply_mods(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as exc:
            print(f"[warn] modifier_apply {obj.name}.{mod.name}: {exc}")
    obj.select_set(False)


def bool_diff(target, cutter):
    mod = target.modifiers.new("BoolDiff", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    try:
        mod.solver = "EXACT"
    except Exception:
        pass
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    target.select_set(False)
    bpy.data.objects.remove(cutter, do_unlink=True)


def join_parts(objs, new_name, col):
    clean = [o for o in objs if o is not None and o.name in bpy.data.objects]
    for o in clean:
        apply_mods(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in clean:
        o.select_set(True)
    bpy.context.view_layer.objects.active = clean[0]
    if len(clean) > 1:
        bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = new_name
    res.data.name = new_name + "_Mesh"
    link_to_collection(res, col)
    res.select_set(False)
    return res


def lathe(name, profile_rz_mm, segs, mat, col, close_bot=True, close_top=True, smooth_deg=36.0, rot_z=0.0):
    bm = bmesh.new()
    rings = []
    for r_mm, z_mm in profile_rz_mm:
        r, z = r_mm * MM, z_mm * MM
        if r <= 1e-7:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for i in range(segs):
                a = rot_z + (2.0 * math.pi * i) / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r0) == 1 and len(r1) == segs:
            for i in range(segs):
                bm.faces.new((r0[0], r1[(i + 1) % segs], r1[i]))
        elif len(r0) == segs and len(r1) == 1:
            for i in range(segs):
                bm.faces.new((r0[i], r0[(i + 1) % segs], r1[0]))
        elif len(r0) == segs and len(r1) == segs:
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if close_bot and len(rings[0]) == segs:
        bm.faces.new(list(reversed(rings[0])))
    if close_top and len(rings[-1]) == segs:
        bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return finalize_mesh(bm, name, mat, col, smooth_deg=smooth_deg)


def loft(name, sections_mm, mat, col, closed=False, smooth_deg=36.0):
    bm = bmesh.new()
    rings = [[bm.verts.new((p[0] * MM, p[1] * MM, p[2] * MM)) for p in sec] for sec in sections_mm]
    m, n = len(rings[0]), len(rings)
    end = n if closed else n - 1
    for i in range(end):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for j in range(m):
            nj = (j + 1) % m
            try:
                bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
            except ValueError:
                pass
    if not closed:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(rings[-1])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return finalize_mesh(bm, name, mat, col, smooth_deg=smooth_deg)


def cyl(name, r_mm, z0_mm, z1_mm, segs, mat, col, xy_mm=(0.0, 0.0), rot_z=0.0, bevel_mm=0.0):
    bm = bmesh.new()
    r, z0, z1 = r_mm * MM, z0_mm * MM, z1_mm * MM
    cx, cy = xy_mm[0] * MM, xy_mm[1] * MM
    bot, top = [], []
    for i in range(segs):
        a = rot_z + (2.0 * math.pi * i) / segs
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        bot.append(bm.verts.new((x, y, z0)))
        top.append(bm.verts.new((x, y, z1)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    return finalize_mesh(bm, name, mat, col, smooth_deg=34.0, bevel_mm=bevel_mm)


def box(name, sx, sy, sz, center_mm, rot_deg, mat, col, bevel_mm=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    m = (
        Matrix.Translation((center_mm[0] * MM, center_mm[1] * MM, center_mm[2] * MM))
        @ Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx * MM, sy * MM, sz * MM, 1.0))
    )
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return finalize_mesh(bm, name, mat, col, smooth_deg=35.0, bevel_mm=bevel_mm)


def annular_ring(name, r_in_mm, r_out_mm, z0_mm, z1_mm, segs, mat, col, chamfer_mm=0.45, rot_z=0.0):
    c = chamfer_mm
    prof = [
        (r_in_mm, z0_mm + c * 0.5),
        (r_in_mm + c * 0.5, z0_mm),
        (r_out_mm - c, z0_mm),
        (r_out_mm, z0_mm + c),
        (r_out_mm, z1_mm - c),
        (r_out_mm - c, z1_mm),
        (r_in_mm + c * 0.5, z1_mm),
        (r_in_mm, z1_mm - c * 0.5),
        (r_in_mm, z0_mm + c * 0.5),
    ]
    return lathe(name, prof, segs, mat, col, close_bot=False, close_top=False, smooth_deg=32.0, rot_z=rot_z)


def add_inner_lock_hub(parts, prefix, r_in, r_out, z0, z1, n_teeth, mat, col, n_bridges=4, bridge_r_out=15.5, bridge_w=2.8, rot_offset=0.0):
    """Standardized mechanical inner hub with gear-like lock teeth & structural bridges (matches all 4 concept arts!)."""
    parts.append(annular_ring(f"{prefix}_InnerRing", r_in, r_out, z0, z1, 48, mat, col, chamfer_mm=0.32))
    for i in range(n_teeth):
        a = math.radians(i * (360.0 / n_teeth) + rot_offset)
        tx = (r_out + 0.75) * math.cos(a)
        ty = (r_out + 0.75) * math.sin(a)
        parts.append(box(f"{prefix}_Tooth_{i}", 1.8, 1.8, (z1 - z0) * 0.86, (tx, ty, (z0 + z1) * 0.5), (0, 0, math.degrees(a)), mat, col, bevel_mm=0.14))
    if n_bridges > 0 and bridge_r_out > r_out + 1.0:
        blen = bridge_r_out - r_out + 1.4
        r_mid = (r_out + bridge_r_out) * 0.5
        for i in range(n_bridges):
            a = math.radians(i * (360.0 / n_bridges) + rot_offset)
            parts.append(
                box(f"{prefix}_Bridge_{i}", blen, bridge_w, (z1 - z0) * 0.82,
                    (r_mid * math.cos(a), r_mid * math.sin(a), (z0 + z1) * 0.5),
                    (0, 0, math.degrees(a)), mat, col, bevel_mm=0.20)
            )


def add_threaded_cap_stem(parts, prefix, z_bot, z_top, mat_stem, col):
    """Realistic threaded lower screw shaft visible in Exploded View (shared across all 4 Face Bolts)."""
    prof = [
        (0.0, z_bot),
        (2.85, z_bot),
        (3.35, z_bot + 0.5),
        (3.35, z_top - 0.8),
        (4.55, z_top - 0.3),
        (5.20, z_top),
        (0.0, z_top),
    ]
    parts.append(lathe(f"{prefix}_Stem", prof, 36, mat_stem, col, smooth_deg=34.0))
    for idx in range(3):
        zt = z_bot + 1.0 + idx * 1.35
        t_prof = [
            (3.25, zt - 0.38),
            (3.85, zt - 0.14),
            (3.85, zt + 0.14),
            (3.25, zt + 0.38),
            (3.25, zt - 0.38),
        ]
        parts.append(lathe(f"{prefix}_Thread_{idx}", t_prof, 36, mat_stem, col, close_bot=False, close_top=False, smooth_deg=36.0))


def add_curved_arc_cutout(target_obj, r_in_mm, r_out_mm, z0_mm, z1_mm, a0_deg, a1_deg, steps, col, name):
    a0, a1 = math.radians(a0_deg), math.radians(a1_deg)
    bm = bmesh.new()
    bot, top = [], []
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * (s / steps)
        bot.append(bm.verts.new((r_out_mm * MM * math.cos(a), r_out_mm * MM * math.sin(a), z0_mm * MM)))
        top.append(bm.verts.new((r_out_mm * MM * math.cos(a), r_out_mm * MM * math.sin(a), z1_mm * MM)))
    for s in range(steps, -1, -1):
        a = a0 + (a1 - a0) * (s / steps)
        bot.append(bm.verts.new((r_in_mm * MM * math.cos(a), r_in_mm * MM * math.sin(a), z0_mm * MM)))
        top.append(bm.verts.new((r_in_mm * MM * math.cos(a), r_in_mm * MM * math.sin(a), z1_mm * MM)))
    m = len(bot)
    for i in range(m):
        ni = (i + 1) % m
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    cutter = finalize_mesh(bm, name, None, col, smooth_deg=180.0)
    bool_diff(target_obj, cutter)


# ==============================================================================
# 3. SERIES 1: ATTACK TYPE — 【烈焰】BLAZE (Ref Image 1)
# ==============================================================================
def build_attack_series(mats, col):
    # --- 01 CAP: Faceted low-drag ruby-red hexagonal/diamond crystal cap + golden flame crest ---
    cap_parts = []
    add_threaded_cap_stem(cap_parts, "AtkCap", 18.2, 24.4, mats["atk_ruby_stem"], col)
    ruby_prof = [
        (0.0, 24.0),
        (5.4, 24.0),
        (8.6, 25.4),
        (9.1, 26.2),
        (7.4, 27.55),
        (4.8, 28.25),
        (0.0, 28.55),
    ]
    cap_parts.append(lathe("AtkCap_RubyDome", ruby_prof, 6, mats["atk_ruby_crystal"], col, smooth_deg=18.0, rot_z=math.radians(30)))
    cap_parts.append(cyl("AtkCap_CoreBed", 5.2, 24.6, 26.8, 6, mats["atk_crimson"], col, rot_z=math.radians(30)))
    for k in range(5):
        ang = math.radians(k * 72.0 - 18.0)
        secs = []
        for s in range(8):
            t = s / 7.0
            a = ang + math.radians(t * 28.0 * (1 if k % 2 == 0 else -1))
            r = 1.0 + 3.7 * t
            hw = 0.72 * (1.0 - 0.78 * t) * (0.45 + 0.55 * math.sin(t * math.pi))
            z0 = 27.6
            z1 = 28.58 - 0.55 * (t ** 1.3)
            ca, sa = math.cos(a), math.sin(a)
            secs.append([
                ((r - hw) * ca, (r - hw) * sa, z0),
                ((r + hw) * ca, (r + hw) * sa, z0),
                ((r + hw * 0.45) * ca, (r + hw * 0.45) * sa, z1),
                ((r - hw * 0.45) * ca, (r - hw * 0.45) * sa, z1),
            ])
        cap_parts.append(loft(f"AtkCap_FlameCrest_{k}", secs, mats["atk_flame_gold"], col, smooth_deg=30.0))
    cap_parts.append(lathe("AtkCap_GemCore", [(0, 27.8), (1.7, 27.8), (1.1, 28.62), (0, 28.75)], 6, mats["atk_flame_gold"], col, smooth_deg=18.0))
    cap = join_parts(cap_parts, "Atk_01_Cap", col)

    # --- 02 ENERGY RING: Obsidian black 6-claw swept flame-blade ring w/ molten gold & ember inlays ---
    er_parts = []
    add_inner_lock_hub(er_parts, "AtkER", 7.2, 10.6, 20.4, 24.2, 6, mats["atk_obsidian"], col, n_bridges=3, bridge_r_out=16.0, bridge_w=3.0)
    er_parts.append(annular_ring("AtkER_Carrier", 14.2, 18.8, 20.6, 24.0, 48, mats["atk_obsidian"], col, chamfer_mm=0.55))
    for k in range(6):
        is_major = (k % 2 == 0)
        base_a = math.radians(k * 60.0)
        secs = []
        gold_secs = []
        n_st = 14
        for s in range(n_st):
            t = s / (n_st - 1)
            ang = base_a + math.radians(t * (54.0 if is_major else 44.0))
            ca, sa = math.cos(ang), math.sin(ang)
            r_in = 15.2 + 2.5 * t
            reach = 25.4 if is_major else 22.8
            r_out = 18.2 + (reach - 18.2) * (t ** 0.72) * (1.0 - 0.14 * max(0.0, (t - 0.82) / 0.18))
            z_bot = 20.5 + 0.55 * t
            z_top = 24.2 + (1.0 if is_major else 0.55) * math.sin(t * math.pi) - 0.8 * (t ** 2)
            r_mid = r_in + (r_out - r_in) * 0.58
            secs.append([
                (r_in * ca, r_in * sa, z_bot),
                (r_mid * ca, r_mid * sa, z_bot + 0.2),
                (r_out * ca, r_out * sa, z_bot + 0.85),
                (r_out * ca, r_out * sa, z_top - 0.55),
                (r_mid * ca, r_mid * sa, z_top),
                (r_in * ca, r_in * sa, z_top - 0.4),
            ])
            if 0.12 <= t <= 0.84:
                tg = (t - 0.12) / 0.72
                hw = (0.85 if is_major else 0.65) * (math.sin(tg * math.pi) ** 0.55) + 0.15
                rg = r_in + (r_out - r_in) * 0.55
                zg = z_top + 0.12
                gold_secs.append([
                    ((rg - hw) * ca, (rg - hw) * sa, zg - 0.45),
                    ((rg + hw) * ca, (rg + hw) * sa, zg - 0.45),
                    ((rg + hw * 0.55) * ca, (rg + hw * 0.55) * sa, zg + 0.18),
                    ((rg - hw * 0.55) * ca, (rg - hw * 0.55) * sa, zg + 0.18),
                ])
        er_parts.append(loft(f"AtkER_Claw_{k}", secs, mats["atk_obsidian"], col, smooth_deg=32.0))
        er_parts.append(loft(f"AtkER_FlameGold_{k}", gold_secs, mats["atk_flame_gold"] if is_major else mats["atk_ember_red"], col, smooth_deg=32.0))
    er = join_parts(er_parts, "Atk_02_EnergyRing", col)

    # --- 03 ATTACK RING: Crimson frame + 3 MASSIVE swept-back hooked brushed-silver upper-smash blades! ---
    ar_parts = []
    add_inner_lock_hub(ar_parts, "AtkAR", 7.4, 10.8, 15.0, 20.6, 6, mats["atk_crimson"], col, n_bridges=3, bridge_r_out=17.4, bridge_w=3.6, rot_offset=18.0)
    ar_parts.append(annular_ring("AtkAR_CrimsonRing", 15.6, 20.8, 15.0, 20.6, 60, mats["atk_crimson"], col, chamfer_mm=0.7))

    for k in range(3):
        base_a = math.radians(k * 120.0)
        red_secs = []
        sil_secs = []
        n_st = 20
        for s in range(n_st):
            t = s / (n_st - 1)
            ang = base_a + math.radians(t * 102.0)
            ca, sa = math.cos(ang), math.sin(ang)
            r_in = 16.5 + 1.5 * math.sin(t * math.pi)
            r_out_red = 20.5 + 4.4 * (t ** 0.78) * (1.0 - 0.25 * max(0.0, (t - 0.80) / 0.20))
            z_b = 14.8 + 0.4 * (1.0 - t)
            z_t = 20.5 + 1.2 * (t ** 0.8)
            red_secs.append([
                (r_in * ca, r_in * sa, z_b),
                (r_out_red * ca, r_out_red * sa, z_b + 0.4),
                (r_out_red * ca, r_out_red * sa, z_t - 0.5),
                ((r_in + (r_out_red - r_in) * 0.65) * ca, (r_in + (r_out_red - r_in) * 0.65) * sa, z_t),
                (r_in * ca, r_in * sa, z_t - 0.4),
            ])
            if t >= 0.22:
                ts = (t - 0.22) / 0.78
                hook_tip = 1.0 - 0.16 * max(0.0, (ts - 0.86) / 0.14) ** 1.5
                r_s_in = 20.0 + 2.8 * (ts ** 1.2)
                r_s_out = (21.8 + 6.2 * (ts ** 0.68)) * hook_tip
                z_sb = 14.9 + 1.15 * ts
                z_st = 19.8 + 2.45 * (ts ** 0.82)
                r_crest = r_s_in + (r_s_out - r_s_in) * 0.62
                sil_secs.append([
                    (r_s_in * ca, r_s_in * sa, z_sb),
                    (r_crest * ca, r_crest * sa, z_sb + 0.35),
                    (r_s_out * ca, r_s_out * sa, (z_sb + z_st) * 0.52),
                    (r_crest * ca, r_crest * sa, z_st),
                    (r_s_in * ca, r_s_in * sa, z_st - 0.6),
                ])
        ar_parts.append(loft(f"AtkAR_CrimsonWing_{k}", red_secs, mats["atk_crimson"], col, smooth_deg=32.0))
        ar_parts.append(loft(f"AtkAR_SilverBlade_{k}", sil_secs, mats["steel_bright"], col, smooth_deg=28.0))

        for rib_i in range(3):
            ra = base_a + math.radians(14.0 + rib_i * 7.0)
            ar_parts.append(
                box(f"AtkAR_Rib_{k}_{rib_i}", 3.6, 1.1, 3.8,
                    (22.0 * math.cos(ra), 22.0 * math.sin(ra), 17.8),
                    (0, 0, math.degrees(ra) + 18.0), mats["steel_satin"], col, bevel_mm=0.14)
            )
    ar = join_parts(ar_parts, "Atk_03_AttackRing", col)

    # --- 04 WEIGHT DISK: Compact 8-tooth star-flared forged dark-gunmetal weight disk! ---
    wd_parts = []
    wd_base = annular_ring("AtkWD_Ring", 8.6, 17.6, 10.8, 15.0, 48, mats["gunmetal"], col, chamfer_mm=0.55)
    apply_mods(wd_base)
    for i in range(8):
        add_curved_arc_cutout(wd_base, 11.4, 15.2, 9.8, 16.2, i * 45.0 + 10.0, i * 45.0 + 35.0, 5, col, f"AtkWD_Cut_{i}")
    es = wd_base.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(32.0)
    wd_parts.append(wd_base)
    for i in range(8):
        a = math.radians(i * 45.0 + 22.5)
        wd_parts.append(
            box(f"AtkWD_StarLug_{i}", 4.6, 4.2, 4.1,
                (18.6 * math.cos(a), 18.6 * math.sin(a), 12.9),
                (0, 0, math.degrees(a)), mats["gunmetal"], col, bevel_mm=0.32)
        )
    for side in (0, 180):
        a = math.radians(side)
        wd_parts.append(
            box(f"AtkWD_LockBoss_{side}", 3.4, 5.0, 1.5,
                (11.0 * math.cos(a), 11.0 * math.sin(a), 15.2),
                (0, 0, side), mats["steel_satin"], col, bevel_mm=0.18)
        )
    wd = join_parts(wd_parts, "Atk_04_WeightDisk", col)

    # --- 05 TIP: Short squat WIDE-FLAT rubber grip attack driver! ---
    tip_parts = []
    flat_prof = [
        (0.0, 0.0),
        (4.75, 0.0),
        (5.25, 0.45),
        (5.25, 2.40),
        (4.80, 3.10),
        (0.0, 3.10),
    ]
    tip_parts.append(lathe("AtkTip_WideFlat", flat_prof, 48, mats["steel_satin"], col, smooth_deg=32.0))
    skirt_prof = [
        (4.80, 2.60),
        (9.20, 3.30),
        (9.85, 4.15),
        (9.85, 5.90),
        (9.10, 6.75),
        (6.40, 7.10),
        (4.80, 7.10),
    ]
    tip_parts.append(lathe("AtkTip_RubberSkirt", skirt_prof, 48, mats["rubber_black"], col, smooth_deg=36.0))
    house_prof = [
        (0.0, 6.5),
        (7.2, 6.5),
        (7.8, 7.2),
        (7.8, 10.6),
        (6.4, 11.4),
        (6.4, 13.2),
        (5.8, 13.5),
        (3.4, 13.5),
        (3.4, 11.0),
        (0.0, 11.0),
    ]
    tip_parts.append(lathe("AtkTip_Housing", house_prof, 48, mats["gunmetal"], col, smooth_deg=32.0))
    for i in range(4):
        a = math.radians(i * 90.0 + 45.0)
        tip_parts.append(
            box(f"AtkTip_Tab_{i}", 2.6, 2.4, 3.4,
                (7.9 * math.cos(a), 7.9 * math.sin(a), 8.9),
                (0, 0, math.degrees(a)), mats["steel_satin"], col, bevel_mm=0.18)
        )
    tip = join_parts(tip_parts, "Atk_05_Tip", col)
    return {"cap": cap, "energyRing": er, "attackRing": ar, "weightDisk": wd, "tip": tip}


# ==============================================================================
# 4. SERIES 2: DEFENSE TYPE — 【玄岩】AEGIS (Ref Image 2)
# ==============================================================================
def build_defense_series(mats, col):
    # --- 01 CAP: Thick arched emerald-teal faceted shield-crest crystal cap ---
    cap_parts = []
    add_threaded_cap_stem(cap_parts, "DefCap", 18.0, 24.0, mats["def_teal_stem"], col)
    dome_prof = [
        (0.0, 23.8),
        (6.2, 23.8),
        (9.0, 25.2),
        (9.2, 26.8),
        (7.6, 28.2),
        (5.8, 28.55),
        (0.0, 28.75),
    ]
    cap_parts.append(lathe("DefCap_Crystal", dome_prof, 8, mats["def_teal_crystal"], col, smooth_deg=20.0, rot_z=math.radians(22.5)))
    cap_parts.append(cyl("DefCap_GoldCore", 5.6, 24.4, 27.1, 8, mats["def_bronze"], col, rot_z=math.radians(22.5), bevel_mm=0.35))
    shield_pts = [(0, 3.6), (2.8, 2.0), (2.4, -1.6), (0, -3.5), (-2.4, -1.6), (-2.8, 2.0)]
    bm = bmesh.new()
    bot = [bm.verts.new((x * MM, y * MM, 28.15 * MM)) for x, y in shield_pts]
    top = [bm.verts.new((x * 0.82 * MM, y * 0.82 * MM, 28.88 * MM)) for x, y in shield_pts]
    for i in range(len(bot)):
        ni = (i + 1) % len(bot)
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    cap_parts.append(finalize_mesh(bm, "DefCap_ShieldCrest", mats["def_gold_crest"], col, smooth_deg=25.0))
    for side in (-1, 1):
        l_secs = []
        for s in range(9):
            t = s / 8.0
            a = math.radians(-65 + 130 * t) if side > 0 else math.radians(115 + 130 * t)
            r = 4.35
            hw = 0.45 * math.sin(t * math.pi) + 0.14
            ca, sa = math.cos(a), math.sin(a)
            l_secs.append([
                ((r - hw) * ca, (r - hw) * sa, 28.2),
                ((r + hw) * ca, (r + hw) * sa, 28.2),
                ((r + hw * 0.5) * ca, (r + hw * 0.5) * sa, 28.78),
                ((r - hw * 0.5) * ca, (r - hw * 0.5) * sa, 28.78),
            ])
        cap_parts.append(loft(f"DefCap_Laurel_{side}", l_secs, mats["def_gold_crest"], col, smooth_deg=32.0))
    cap = join_parts(cap_parts, "Def_01_Cap", col)

    # --- 02 ENERGY RING: Antique bronze & jade-green 4-shield thick rounded fortress ring ---
    er_parts = []
    add_inner_lock_hub(er_parts, "DefER", 7.2, 10.6, 20.4, 24.4, 8, mats["def_bronze"], col, n_bridges=4, bridge_r_out=17.0, bridge_w=3.8)
    er_parts.append(annular_ring("DefER_JadeTrack", 15.2, 21.8, 20.4, 23.6, 64, mats["def_jade"], col, chamfer_mm=0.45))
    er_parts.append(annular_ring("DefER_BronzeRim", 18.6, 23.4, 20.6, 24.6, 64, mats["def_bronze"], col, chamfer_mm=0.75))
    for k in range(4):
        a = math.radians(k * 90.0)
        deg = math.degrees(a)
        bx, by = 21.2 * math.cos(a), 21.2 * math.sin(a)
        er_parts.append(box(f"DefER_ShieldBoss_{k}", 6.2, 8.8, 4.2, (bx, by, 22.9), (0, 0, deg), mats["def_bronze"], col, bevel_mm=0.85))
        jx, jy = 21.6 * math.cos(a), 21.6 * math.sin(a)
        er_parts.append(box(f"DefER_JadeJewel_{k}", 3.6, 4.8, 1.4, (jx, jy, 24.7), (0, 0, deg), mats["def_jade"], col, bevel_mm=0.35))
        er_parts.append(cyl(f"DefER_Rivet_{k}", 0.95, 24.5, 25.5, 16, mats["def_gold_crest"], col, xy_mm=(jx, jy), bevel_mm=0.18))
        a2 = math.radians(k * 90.0 + 45.0)
        er_parts.append(cyl(f"DefER_SideRivet_{k}", 0.85, 23.8, 24.9, 16, mats["def_gold_crest"], col, xy_mm=(21.2 * math.cos(a2), 21.2 * math.sin(a2)), bevel_mm=0.14))
    er = join_parts(er_parts, "Def_02_EnergyRing", col)

    # --- 03 ATTACK RING: Thick SPIKE-FREE fully-circular brushed steel armor wall + 8 flush rubber shock blocks! ---
    ar_parts = []
    add_inner_lock_hub(ar_parts, "DefAR", 7.4, 11.0, 15.0, 20.8, 6, mats["steel_satin"], col, n_bridges=4, bridge_r_out=17.8, bridge_w=4.0, rot_offset=45.0)
    wall_prof = [
        (17.2, 15.1),
        (24.6, 15.1),
        (26.1, 16.4),
        (26.4, 18.2),
        (26.1, 20.2),
        (24.6, 21.5),
        (17.8, 21.5),
        (17.2, 20.6),
        (17.2, 15.1),
    ]
    ar_wall = lathe("DefAR_SteelWall", wall_prof, 72, mats["steel_bright"], col, close_bot=False, close_top=False, smooth_deg=34.0)
    apply_mods(ar_wall)
    for i in range(8):
        add_curved_arc_cutout(ar_wall, 19.2, 22.8, 20.7, 22.4, i * 45.0 + 9.0, i * 45.0 + 36.0, 6, col, f"DefAR_PanelGroove_{i}")
    es = ar_wall.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(34.0)
    ar_parts.append(ar_wall)

    for i in range(8):
        a = math.radians(i * 45.0)
        rx, ry = 25.0 * math.cos(a), 25.0 * math.sin(a)
        ar_parts.append(
            box(f"DefAR_RubberBlock_{i}", 3.4, 3.8, 5.8, (rx, ry, 18.3),
                (0, 0, math.degrees(a)), mats["rubber_black"], col, bevel_mm=0.45)
        )
    ar = join_parts(ar_parts, "Def_03_AttackRing", col)

    # --- 04 WEIGHT DISK: Extra-wide, thick, solid circular antique BRASS heavy disk! ---
    wd_parts = []
    brass_prof = [
        (8.6, 10.6),
        (13.2, 10.6),
        (13.8, 11.2),
        (18.0, 11.2),
        (18.6, 10.5),
        (22.2, 10.5),
        (23.0, 11.3),
        (23.0, 14.6),
        (22.2, 15.4),
        (18.6, 15.4),
        (18.0, 14.6),
        (13.8, 14.6),
        (13.2, 15.3),
        (8.6, 15.3),
        (8.6, 10.6),
    ]
    wd_body = lathe("DefWD_SolidBrass", brass_prof, 72, mats["def_brass_heavy"], col, close_bot=False, close_top=False, smooth_deg=30.0)
    apply_mods(wd_body)
    for i in range(4):
        add_curved_arc_cutout(wd_body, 14.0, 17.8, 13.4, 16.0, i * 90.0 + 14.0, i * 90.0 + 76.0, 10, col, f"DefWD_Recess_{i}")
    es = wd_body.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(32.0)
    wd_parts.append(wd_body)
    for i in range(8):
        a = math.radians(i * 45.0)
        wd_parts.append(box(f"DefWD_Notch_{i}", 1.2, 1.4, 4.2, (22.7 * math.cos(a), 22.7 * math.sin(a), 12.95), (0, 0, math.degrees(a)), mats["def_bronze"], col, bevel_mm=0.14))
    wd = join_parts(wd_parts, "Def_04_WeightDisk", col)

    # --- 05 TIP: Chunky heavy HEMISPHERE DOME BALL defense tip! ---
    tip_parts = []
    ball_prof = [(0.0, 0.0)]
    for s in range(1, 11):
        phi = (math.pi * 0.52) * (s / 10.0)
        r = 4.6 * math.sin(phi)
        z = 4.6 * (1.0 - math.cos(phi))
        ball_prof.append((r, z))
    ball_prof.append((0.0, 4.6))
    tip_parts.append(lathe("DefTip_HemisphereBall", ball_prof, 48, mats["rubber_black"], col, smooth_deg=55.0))
    steel_prof = [
        (4.3, 3.8),
        (6.4, 4.4),
        (8.6, 5.8),
        (9.2, 6.8),
        (9.2, 9.6),
        (8.4, 10.6),
        (7.4, 11.0),
        (7.4, 13.2),
        (6.6, 13.5),
        (3.8, 13.5),
        (3.8, 10.8),
        (0.0, 10.8),
    ]
    tip_parts.append(lathe("DefTip_SteelHousing", steel_prof, 48, mats["steel_bright"], col, smooth_deg=34.0))
    for i in range(4):
        a = math.radians(i * 90.0)
        tip_parts.append(
            box(f"DefTip_ArmorLug_{i}", 3.0, 3.8, 2.8,
                (9.2 * math.cos(a), 9.2 * math.sin(a), 8.2),
                (0, 0, math.degrees(a)), mats["steel_satin"], col, bevel_mm=0.28)
        )
    tip = join_parts(tip_parts, "Def_05_Tip", col)
    return {"cap": cap, "energyRing": er, "attackRing": ar, "weightDisk": wd, "tip": tip}


# ==============================================================================
# 5. SERIES 3: STAMINA TYPE — 【苍穹】AERO (Ref Image 3)
# ==============================================================================
def build_stamina_series(mats, col):
    # --- 01 CAP: Ultra-smooth circular low-drag sky-blue crystal dome + golden-cyan Phoenix crest ---
    cap_parts = []
    add_threaded_cap_stem(cap_parts, "StaCap", 18.2, 24.4, mats["sta_sky_stem"], col)
    sky_prof = [
        (0.0, 24.0),
        (5.2, 24.0),
        (8.4, 25.0),
        (8.8, 26.0),
        (8.5, 27.0),
        (7.2, 27.9),
        (4.8, 28.35),
        (0.0, 28.55),
    ]
    cap_parts.append(lathe("StaCap_SkyDome", sky_prof, 64, mats["sta_sky_crystal"], col, smooth_deg=52.0))
    cap_parts.append(cyl("StaCap_InnerDisc", 6.2, 25.2, 26.8, 48, mats["sta_sky_stem"], col))
    for side in (-1, 1):
        for feather in range(3):
            secs = []
            for s in range(8):
                t = s / 7.0
                a = math.radians((18 + feather * 28 + t * 52) * side)
                r = 1.2 + (2.4 + feather * 0.9) * t
                hw = 0.42 * math.sin(t * math.pi) + 0.10
                ca, sa = math.cos(a), math.sin(a)
                secs.append([
                    ((r - hw) * ca, (r - hw) * sa, 27.7),
                    ((r + hw) * ca, (r + hw) * sa, 27.7),
                    ((r + hw * 0.5) * ca, (r + hw * 0.5) * sa, 28.45 - 0.35 * t),
                    ((r - hw * 0.5) * ca, (r - hw * 0.5) * sa, 28.45 - 0.35 * t),
                ])
            cap_parts.append(loft(f"StaCap_Wing_{side}_{feather}", secs, mats["sta_gold"] if feather != 1 else mats["sta_crest_glow"], col, smooth_deg=35.0))
    cap = join_parts(cap_parts, "Sta_01_Cap", col)

    # --- 02 ENERGY RING: Sleek circular champagne-gold & pearl-white turbine-feather aero ring! ---
    er_parts = []
    add_inner_lock_hub(er_parts, "StaER", 7.2, 10.4, 20.6, 23.8, 6, mats["sta_gold"], col, n_bridges=2, bridge_r_out=17.4, bridge_w=3.2)
    er_parts.append(annular_ring("StaER_GoldRing", 16.4, 24.4, 20.6, 23.8, 72, mats["sta_gold"], col, chamfer_mm=0.65))
    for k in range(4):
        base_a = math.radians(k * 90.0)
        secs = []
        for s in range(16):
            t = s / 15.0
            ang = base_a + math.radians(t * 76.0)
            ca, sa = math.cos(ang), math.sin(ang)
            r_in = 17.6 + 3.2 * (t ** 1.1)
            r_out = 24.45
            z_b = 22.0
            z_t = 24.15 + 0.32 * math.sin(t * math.pi)
            secs.append([
                (r_in * ca, r_in * sa, z_b),
                (r_out * ca, r_out * sa, z_b),
                (r_out * ca, r_out * sa, z_t - 0.35),
                ((r_in + (r_out - r_in) * 0.45) * ca, (r_in + (r_out - r_in) * 0.45) * sa, z_t),
                (r_in * ca, r_in * sa, z_t - 0.25),
            ])
        er_parts.append(loft(f"StaER_PearlVane_{k}", secs, mats["sta_pearl"], col, smooth_deg=42.0))
    er = join_parts(er_parts, "Sta_02_EnergyRing", col)

    # --- 03 ATTACK RING: Large-diameter, thin-wall, ZERO-SPIKE smooth silver/sky-blue flywheel! ---
    ar_parts = []
    add_inner_lock_hub(ar_parts, "StaAR", 7.4, 10.6, 15.2, 20.2, 6, mats["steel_satin"], col, n_bridges=2, bridge_r_out=18.2, bridge_w=3.4, rot_offset=90.0)
    fly_prof = [
        (17.4, 15.4),
        (25.2, 15.2),
        (26.6, 16.4),
        (26.8, 17.8),
        (26.5, 19.3),
        (25.0, 20.4),
        (17.4, 20.4),
        (17.4, 15.4),
    ]
    ar_parts.append(lathe("StaAR_SmoothFlywheel", fly_prof, 84, mats["steel_bright"], col, close_bot=False, close_top=False, smooth_deg=42.0))
    ar_parts.append(annular_ring("StaAR_CyanBand", 20.4, 23.0, 19.9, 20.62, 72, mats["sta_cyan_inlay"], col, chamfer_mm=0.15))
    ar_parts.append(annular_ring("StaAR_GoldTrim", 19.6, 20.5, 20.0, 20.68, 72, mats["sta_gold"], col, chamfer_mm=0.12))
    for k in range(4):
        a = math.radians(k * 90.0)
        ar_parts.append(
            box(f"StaAR_Diamond_{k}", 3.0, 3.0, 0.9,
                (21.7 * math.cos(a), 21.7 * math.sin(a), 20.45),
                (0, 0, math.degrees(a) + 45.0), mats["steel_bright"], col, bevel_mm=0.15)
        )
    ar = join_parts(ar_parts, "Sta_03_AttackRing", col)

    # --- 04 WEIGHT DISK: Lightweight 8-spoke skeletonized outer-mass flywheel (pushes mass to outer rim!) ---
    wd_parts = []
    wd_parts.append(annular_ring("StaWD_OuterRim", 17.8, 21.8, 11.2, 14.8, 72, mats["steel_bright"], col, chamfer_mm=0.45))
    wd_parts.append(annular_ring("StaWD_InnerHub", 8.6, 11.4, 11.4, 14.6, 48, mats["steel_satin"], col, chamfer_mm=0.30))
    for i in range(8):
        a = math.radians(i * 45.0)
        wd_parts.append(
            box(f"StaWD_Spoke_{i}", 7.8, 1.55, 2.8,
                (14.6 * math.cos(a), 14.6 * math.sin(a), 13.0),
                (0, 0, math.degrees(a)), mats["steel_satin"], col, bevel_mm=0.16)
        )
    for side in (0, 180):
        a = math.radians(side)
        wd_parts.append(
            box(f"StaWD_Tab_{side}", 2.6, 3.6, 1.8,
                (10.6 * math.cos(a), 10.6 * math.sin(a), 15.0),
                (0, 0, side), mats["steel_bright"], col, bevel_mm=0.18)
        )
    wd = join_parts(wd_parts, "Sta_04_WeightDisk", col)

    # --- 05 TIP: Tall slender stainless steel SHARP NEEDLE POINT (minimum friction!) ---
    tip_parts = []
    needle_prof = [
        (0.0, 0.0),
        (0.28, 0.05),
        (1.65, 2.20),
        (2.45, 3.60),
        (2.45, 4.40),
        (4.15, 5.10),
        (4.15, 6.40),
        (6.40, 7.20),
        (6.75, 7.90),
        (6.75, 9.50),
        (6.10, 10.10),
        (3.85, 10.30),
        (3.85, 13.90),
        (3.45, 14.20),
        (2.35, 14.20),
        (2.35, 10.80),
        (0.0, 10.80),
    ]
    tip_parts.append(lathe("StaTip_NeedleShaft", needle_prof, 48, mats["steel_bright"], col, smooth_deg=36.0))
    tip_parts.append(annular_ring("StaTip_CyanBearing", 3.82, 4.75, 10.2, 11.4, 48, mats["sta_cyan_inlay"], col, chamfer_mm=0.15))
    tip = join_parts(tip_parts, "Sta_05_Tip", col)
    return {"cap": cap, "energyRing": er, "attackRing": ar, "weightDisk": wd, "tip": tip}


# ==============================================================================
# 6. SERIES 4: BALANCE TYPE — 【烈风】GALE (Ref Image 4 — Purple-Gold 4-Wing!)
# ==============================================================================
def build_balance_series(mats, col):
    # --- 01 CAP: Classic Hexagonal Gold-Framed Amethyst Purple Crystal Cap + Golden Winged Crest ---
    cap_parts = []
    add_threaded_cap_stem(cap_parts, "BalCap", 18.0, 24.2, mats["bal_purple_body"], col)
    gold_frame = cyl("BalCap_GoldHex", 8.8, 24.0, 27.1, 6, mats["bal_royal_gold"], col, rot_z=math.radians(30), bevel_mm=0.42)
    apply_mods(gold_frame)
    pocket = cyl("BalCap_Pocket", 7.4, 25.8, 28.8, 6, None, col, rot_z=math.radians(30))
    bool_diff(gold_frame, pocket)
    es = gold_frame.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(30.0)
    cap_parts.append(gold_frame)

    amethyst_prof = [
        (0.0, 25.8),
        (7.35, 25.8),
        (7.35, 27.25),
        (6.10, 28.25),
        (0.0, 28.45),
    ]
    cap_parts.append(lathe("BalCap_AmethystCrystal", amethyst_prof, 6, mats["bal_purple_cryst"], col, smooth_deg=20.0, rot_z=math.radians(30)))
    for side in (-1, 1):
        for w in range(2):
            secs = []
            for s in range(7):
                t = s / 6.0
                a = math.radians((25 + w * 40 + t * 48) * side)
                r = 1.1 + (3.2 + w * 0.6) * t
                hw = 0.52 * (1.0 - 0.65 * t) + 0.12
                ca, sa = math.cos(a), math.sin(a)
                secs.append([
                    ((r - hw) * ca, (r - hw) * sa, 28.05),
                    ((r + hw) * ca, (r + hw) * sa, 28.05),
                    ((r + hw * 0.45) * ca, (r + hw * 0.45) * sa, 28.72 - 0.28 * t),
                    ((r - hw * 0.45) * ca, (r - hw * 0.45) * sa, 28.72 - 0.28 * t),
                ])
            cap_parts.append(loft(f"BalCap_CrestWing_{side}_{w}", secs, mats["bal_gold_crest"], col, smooth_deg=30.0))
    cap_parts.append(lathe("BalCap_CenterCrest", [(0, 28.1), (1.35, 28.1), (0.85, 28.78), (0, 28.88)], 6, mats["bal_gold_crest"], col, smooth_deg=18.0))
    cap = join_parts(cap_parts, "Bal_01_Cap", col)

    # --- 02 ENERGY RING: Royal Purple 4-Wing Symmetric Ring + 4 Gold Diamond Clasps & Emerald Gems! ---
    er_parts = []
    add_inner_lock_hub(er_parts, "BalER", 7.2, 10.6, 20.4, 24.2, 8, mats["bal_purple_body"], col, n_bridges=4, bridge_r_out=17.4, bridge_w=3.2)
    for k in range(4):
        base_a = math.radians(k * 90.0 + 12.0)
        secs = []
        gold_line = []
        for s in range(14):
            t = s / 13.0
            ang = base_a + math.radians(t * 66.0)
            ca, sa = math.cos(ang), math.sin(ang)
            env = math.sin(t * math.pi)
            r_in = 16.4 + 0.8 * env
            r_out = 21.6 + 2.8 * (env ** 0.7)
            z_b = 20.6
            z_t = 24.1 + 0.55 * env
            secs.append([
                (r_in * ca, r_in * sa, z_b),
                (r_out * ca, r_out * sa, z_b + 0.4),
                (r_out * ca, r_out * sa, z_t - 0.65),
                ((r_in + (r_out - r_in) * 0.65) * ca, (r_in + (r_out - r_in) * 0.65) * sa, z_t),
                (r_in * ca, r_in * sa, z_t - 0.35),
            ])
            rg = r_in + (r_out - r_in) * 0.55
            hw = 0.45 * (0.4 + 0.6 * env)
            gold_line.append([
                ((rg - hw) * ca, (rg - hw) * sa, z_t - 0.25),
                ((rg + hw) * ca, (rg + hw) * sa, z_t - 0.25),
                ((rg + hw * 0.5) * ca, (rg + hw * 0.5) * sa, z_t + 0.22),
                ((rg - hw * 0.5) * ca, (rg - hw * 0.5) * sa, z_t + 0.22),
            ])
        er_parts.append(loft(f"BalER_PurpleArc_{k}", secs, mats["bal_purple_body"], col, smooth_deg=34.0))
        er_parts.append(loft(f"BalER_GoldTrim_{k}", gold_line, mats["bal_royal_gold"], col, smooth_deg=34.0))

        ca_ang = math.radians(k * 90.0)
        deg = math.degrees(ca_ang)
        cx, cy = 21.2 * math.cos(ca_ang), 21.2 * math.sin(ca_ang)
        er_parts.append(box(f"BalER_GoldClasp_{k}", 6.4, 5.4, 3.6, (cx, cy, 22.8), (0, 0, deg + 45.0), mats["bal_royal_gold"], col, bevel_mm=0.35))
        er_parts.append(box(f"BalER_PurpleGem_{k}", 2.3, 2.3, 1.1, (cx, cy, 24.75), (0, 0, deg + 45.0), mats["bal_purple_cryst"], col, bevel_mm=0.18))
        for side in (-1, 1):
            ga = ca_ang + math.radians(13.0 * side)
            er_parts.append(
                box(f"BalER_EmeraldGem_{k}_{side}", 1.5, 2.6, 0.85,
                    (20.6 * math.cos(ga), 20.6 * math.sin(ga), 24.45),
                    (0, 0, math.degrees(ga)), mats["bal_emerald_gem"], col, bevel_mm=0.14)
            )
    er = join_parts(er_parts, "Bal_02_EnergyRing", col)

    # --- 03 ATTACK RING: 4-Wing Symmetric Compound Silver Steel Wheel (4 Angled Blades + 4 Smooth Defense Arcs)! ---
    ar_parts = []
    add_inner_lock_hub(ar_parts, "BalAR", 7.4, 10.8, 15.0, 20.6, 8, mats["steel_satin"], col, n_bridges=4, bridge_r_out=17.4, bridge_w=3.4, rot_offset=45.0)
    ar_parts.append(annular_ring("BalAR_InnerSteel", 15.6, 20.8, 15.0, 20.6, 64, mats["steel_bright"], col, chamfer_mm=0.6))

    for k in range(4):
        arc_a0 = math.radians(k * 90.0 + 18.0)
        arc_secs = []
        for s in range(12):
            t = s / 11.0
            a = arc_a0 + math.radians(t * 54.0)
            ca, sa = math.cos(a), math.sin(a)
            r_in = 17.8
            r_out = 25.0 + 0.6 * math.sin(t * math.pi)
            arc_secs.append([
                (r_in * ca, r_in * sa, 15.1),
                (r_out * ca, r_out * sa, 15.6),
                (r_out * ca, r_out * sa, 19.8),
                ((r_out - 1.2) * ca, (r_out - 1.2) * sa, 20.7),
                (r_in * ca, r_in * sa, 20.6),
            ])
        ar_parts.append(loft(f"BalAR_DefArc_{k}", arc_secs, mats["steel_bright"], col, smooth_deg=36.0))

        ba = math.radians(k * 90.0)
        deg = math.degrees(ba)
        b_secs = []
        for s in range(11):
            t = s / 10.0
            u = (t - 0.5) * 2.0
            a = ba + math.radians(u * 20.0)
            ca, sa = math.cos(a), math.sin(a)
            peak = 1.0 - abs(u) ** 1.3
            r_in = 17.2
            r_out = 23.2 + 3.6 * peak
            z_b = 15.0 + 0.35 * peak
            z_t = 20.6 + 1.05 * peak
            b_secs.append([
                (r_in * ca, r_in * sa, z_b),
                ((r_out - 1.4) * ca, (r_out - 1.4) * sa, z_b + 0.2),
                (r_out * ca, r_out * sa, (z_b + z_t) * 0.5),
                ((r_out - 1.2) * ca, (r_out - 1.2) * sa, z_t),
                (r_in * ca, r_in * sa, z_t - 0.3),
            ])
        ar_parts.append(loft(f"BalAR_StrikeBlade_{k}", b_secs, mats["steel_bright"], col, smooth_deg=26.0))

        gx, gy = 22.8 * math.cos(ba), 22.8 * math.sin(ba)
        ar_parts.append(box(f"BalAR_GoldBladeTrim_{k}", 4.6, 4.6, 2.2, (gx, gy, 20.4), (0, 0, deg + 45.0), mats["bal_royal_gold"], col, bevel_mm=0.25))
        px, py = 21.8 * math.cos(ba), 21.8 * math.sin(ba)
        ar_parts.append(box(f"BalAR_PurpleInlay_{k}", 2.8, 2.8, 1.0, (px, py, 21.25), (0, 0, deg + 45.0), mats["bal_purple_body"], col, bevel_mm=0.16))

        da = math.radians(k * 90.0 + 45.0)
        ar_parts.append(
            box(f"BalAR_ArcAccent_{k}", 3.2, 6.2, 0.9,
                (22.2 * math.cos(da), 22.2 * math.sin(da), 20.65),
                (0, 0, math.degrees(da)), mats["bal_purple_body"], col, bevel_mm=0.18)
        )
    ar = join_parts(ar_parts, "Bal_03_AttackRing", col)

    # --- 04 WEIGHT DISK: Medium-thickness Hexagonal 6-Gold-Block Balanced Weight Disk! ---
    wd_parts = []
    wd_parts.append(annular_ring("BalWD_InnerHub", 8.6, 11.8, 11.0, 15.0, 48, mats["gunmetal"], col, chamfer_mm=0.35))
    wd_parts.append(annular_ring("BalWD_MidRing", 16.4, 20.6, 11.0, 15.0, 60, mats["gunmetal"], col, chamfer_mm=0.45))
    for i in range(6):
        a = math.radians(i * 60.0)
        wd_parts.append(
            box(f"BalWD_Spoke_{i}", 6.4, 2.6, 3.4,
                (14.1 * math.cos(a), 14.1 * math.sin(a), 13.0),
                (0, 0, math.degrees(a)), mats["steel_satin"], col, bevel_mm=0.20)
        )
        ba = math.radians(i * 60.0 + 30.0)
        block_secs = []
        for s in range(7):
            t = s / 6.0
            ang = ba + math.radians((t - 0.5) * 34.0)
            ca, sa = math.cos(ang), math.sin(ang)
            r0, r1 = 18.2, 22.4
            block_secs.append([
                (r0 * ca, r0 * sa, 10.75),
                (r1 * ca, r1 * sa, 11.10),
                (r1 * ca, r1 * sa, 14.90),
                (r0 * ca, r0 * sa, 15.25),
            ])
        wd_parts.append(loft(f"BalWD_GoldBlock_{i}", block_secs, mats["bal_royal_gold"], col, smooth_deg=26.0))
    wd = join_parts(wd_parts, "Bal_04_WeightDisk", col)

    # --- 05 TIP: Semi-Flat Compound Tip (Outer Flat Ring + Central Micro-Protruding Purple Ball Nub!) ---
    tip_parts = []
    nub_prof = [
        (0.0, 0.0),
        (1.05, 0.08),
        (1.65, 0.50),
        (1.90, 1.15),
        (0.0, 1.15),
    ]
    tip_parts.append(lathe("BalTip_CenterNub", nub_prof, 36, mats["bal_purple_body"], col, smooth_deg=45.0))
    sf_prof = [
        (1.80, 0.85),
        (3.75, 0.85),
        (4.15, 1.35),
        (4.15, 2.45),
        (5.40, 3.20),
        (5.40, 4.90),
        (6.40, 5.50),
        (6.40, 7.20),
        (9.20, 7.80),
        (9.50, 8.60),
        (9.50, 10.40),
        (7.60, 11.00),
        (7.60, 13.20),
        (6.80, 13.50),
        (3.80, 13.50),
        (3.80, 10.80),
        (0.0, 10.80),
    ]
    tip_parts.append(lathe("BalTip_SteelBody", sf_prof, 48, mats["steel_bright"], col, smooth_deg=34.0))
    tip_parts.append(annular_ring("BalTip_PurpleRing", 5.38, 6.68, 5.4, 7.2, 48, mats["bal_purple_body"], col, chamfer_mm=0.22))
    for i in range(4):
        a = math.radians(i * 90.0 + 45.0)
        tip_parts.append(
            box(f"BalTip_Lug_{i}", 2.6, 3.4, 2.4,
                (9.3 * math.cos(a), 9.3 * math.sin(a), 9.4),
                (0, 0, math.degrees(a)), mats["steel_satin"], col, bevel_mm=0.22)
        )
    tip = join_parts(tip_parts, "Bal_05_Tip", col)
    return {"cap": cap, "energyRing": er, "attackRing": ar, "weightDisk": wd, "tip": tip}


# ==============================================================================
# 7. EXPORT & STUDIO LINEUP RENDERER
# ==============================================================================
def export_glb(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_yup=True,
    )
    bpy.ops.object.select_all(action="DESELECT")


def setup_studio(col_studio):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.time_limit = 0.0
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.sample_clamp_indirect = 2.5
    try:
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.65

    world = bpy.data.worlds.new("LineupStudioWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wo = wnt.nodes.new("ShaderNodeOutputWorld")
    wb = wnt.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.018, 0.028, 0.048, 1.0)
    wb.inputs["Strength"].default_value = 0.42
    wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=1.4)
    fmat = make_mat("Mat_LineupFloor", (0.018, 0.025, 0.040), metallic=0.14, roughness=0.36, coat=0.22, coat_rough=0.18)
    floor = finalize_mesh(bm, "Studio_Floor", fmat, col_studio, smooth_deg=60.0)
    floor.location = (0.0, 0.0, -0.0001)

    def add_light(name, loc, target, energy, sx, sy, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link_to_collection(lo, col_studio)
        return lo

    tc = (0.0, 0.0, 0.032)
    add_light("Light_Key", (-0.28, -0.32, 0.34), tc, 4.8, 0.48, 0.24, (1.0, 0.98, 0.95))
    add_light("Light_Rim", (0.28, 0.34, 0.26), tc, 4.6, 0.56, 0.18, (0.68, 0.88, 1.0))
    add_light("Light_Fill", (0.26, -0.28, 0.14), tc, 2.0, 0.46, 0.20, (0.88, 0.92, 1.0))
    add_light("Light_TopStrip", (0.0, 0.02, 0.42), tc, 3.8, 0.62, 0.10, (0.97, 0.99, 1.0))

    cd = bpy.data.cameras.new("Lineup_Camera")
    cd.lens = 65.0
    cd.clip_start = 0.002
    cd.clip_end = 10.0
    co = bpy.data.objects.new("Lineup_Camera", cd)
    link_to_collection(co, col_studio)
    scene.camera = co
    return co


def aim(cam, loc, target, lens=65.0):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def main():
    clear_everything()
    mats = build_all_materials()

    col_studio = get_or_create_collection("Studio_Rig")
    builders = [
        ("attack",  "01_Attack_Blaze",  build_attack_series,  -0.114),
        ("defense", "02_Defense_Aegis", build_defense_series, -0.038),
        ("stamina", "03_Stamina_Aero",  build_stamina_series,  0.038),
        ("balance", "04_Balance_Gale",  build_balance_series,  0.114),
    ]
    slot_file_map = {
        "cap": "cap",
        "energyRing": "energy_ring",
        "attackRing": "attack_ring",
        "weightDisk": "weight_disk",
        "tip": "tip",
    }

    built_sets = {}
    print("=== BUILDING ALL 4 REFERENCE-BASED BEYBLADE SERIES (20 PARTS) ===")
    for arch, col_name, fn, x_off in builders:
        col = get_or_create_collection(col_name)
        parts_dict = fn(mats, col)
        built_sets[arch] = (parts_dict, x_off)

        out_dir = os.path.join(MODELS_ROOT, arch)
        all_objs = []
        tot_p = 0
        for slot_key, file_suffix in slot_file_map.items():
            obj = parts_dict[slot_key]
            all_objs.append(obj)
            tot_p += len(obj.data.polygons)
            export_glb([obj], os.path.join(out_dir, f"{arch}_{file_suffix}.glb"))
        export_glb(all_objs, os.path.join(out_dir, f"{arch}_assembled.glb"))
        print(f"  [{arch:7s}] exported 5 parts + assembled GLB | total polys = {tot_p}")

    for arch, (parts_dict, x_off) in built_sets.items():
        for obj in parts_dict.values():
            obj.location.x = x_off

    cam = setup_studio(col_studio)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)

    # Render 1: ALL 4 Assembled Hero Lineup (generous margins so Attack & Balance are fully visible!)
    aim(cam, (0.0, -0.45, 0.24), (0.0, 0.0, 0.015), lens=50.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "all4_assembled_lineup.png")
    bpy.ops.render.render(write_still=True)

    explode_dz = {
        "tip": 0.000,
        "weightDisk": 0.015,
        "attackRing": 0.032,
        "energyRing": 0.050,
        "cap": 0.068,
    }
    for arch, (parts_dict, _) in built_sets.items():
        for sk, obj in parts_dict.items():
            obj.location.z = explode_dz[sk]

    # Render 2: ALL 4 Five-Layer Exploded Lineup (all 4 columns completely framed!)
    aim(cam, (0.0, -0.52, 0.17), (0.0, 0.0, 0.047), lens=48.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "all4_exploded_lineup.png")
    bpy.ops.render.render(write_still=True)

    for arch, (parts_dict, _) in built_sets.items():
        for obj in parts_dict.values():
            obj.location.z = 0.0
    aim(cam, (0.0, -0.45, 0.24), (0.0, 0.0, 0.015), lens=50.0)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("=== ALL 20 PARTS + 4 ASSEMBLED GLBs + 2 LINEUP RENDERS COMPLETE ===")


main()
