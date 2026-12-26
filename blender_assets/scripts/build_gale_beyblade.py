"""
Blender 5.3 Procedural Mechanical Modeling Script — 【烈风】 Gale Striker (5-Layer Modular Beyblade)
Units: Meters (1 mm = 0.001 m). Outer Diameter = 52 mm, Total Height = 28 mm.
Layers (bottom Z=0.0 -> top Z=28.0 mm):
  05_Tip        : 0.0  .. 13.8 mm (Balanced semi-flat driver + cooling fins + bayonet housing)
  04_WeightDisk : 11.2 .. 16.0 mm (CNC milled 3-spoke gravity disk + knurled rim + brass rivets)
  03_AttackRing : 15.0 .. 23.0 mm (Die-cast 3-wing swept aero-blade fusion wheel + bolts + vents)
  02_EnergyRing : 20.4 .. 25.6 mm (Translucent polycarbonate 3-vortex clear wheel + luminous inlays)
  01_Cap        : 16.5 .. 28.0 mm (Hex locking face bolt + threaded shaft + 3D Tempest crest + gem)
"""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

MM = 0.001  # 1 millimeter in Blender meters

# Output directories (resolved relative to workspace)
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
BLEND_OUT = os.path.join(WORKSPACE, "blender_assets", "gale_beyblade.blend")
RENDER_DIR = os.path.join(WORKSPACE, "blender_assets", "renders")
GLB_DIR = os.path.join(WORKSPACE, "assets", "models", "gale")

os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(GLB_DIR, exist_ok=True)


# ==============================================================================
# 1. SCENE & COLLECTION UTILITIES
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


def set_bsdf_input(bsdf, names, value):
    if isinstance(names, str):
        names = [names]
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return


# ==============================================================================
# 2. PBR MATERIALS (Real Die-Cast Metal, Anodized Alloy, Frosted PC, POM)
# ==============================================================================
def make_pbr_mat(
    name,
    base_color,
    metallic=0.0,
    roughness=0.35,
    coat=0.0,
    coat_roughness=0.1,
    transmission=0.0,
    ior=1.5,
    emission_color=None,
    emission_strength=0.0,
    alpha=1.0,
    noise_bump=0.0,
    noise_scale=250.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    set_bsdf_input(bsdf, "Base Color", (*base_color, 1.0))
    set_bsdf_input(bsdf, "Metallic", metallic)
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, ["Coat Weight", "Clearcoat"], coat)
    set_bsdf_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], coat_roughness)
    set_bsdf_input(bsdf, ["Transmission Weight", "Transmission"], transmission)
    set_bsdf_input(bsdf, "IOR", ior)
    set_bsdf_input(bsdf, "Alpha", alpha)

    if emission_color is not None and emission_strength > 0.0:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], (*emission_color, 1.0))
        set_bsdf_input(bsdf, "Emission Strength", emission_strength)

    # Subtle micro-grain brushed/die-cast bump for realistic specular breakup
    if noise_bump > 0.0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-550, -180)
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-340, -180)
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-130, -180)
        bump.inputs["Strength"].default_value = noise_bump
        bump.inputs["Distance"].default_value = 0.00015
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_materials():
    return {
        "diecast_silver": make_pbr_mat(
            "Mat_DieCast_Silver",
            base_color=(0.68, 0.74, 0.82),
            metallic=0.96,
            roughness=0.22,
            coat=0.20,
            coat_roughness=0.10,
            noise_bump=0.04,
            noise_scale=380.0,
        ),
        "anodized_cobalt": make_pbr_mat(
            "Mat_Anodized_Cobalt",
            base_color=(0.015, 0.24, 0.62),
            metallic=0.90,
            roughness=0.22,
            coat=0.50,
            coat_roughness=0.08,
            noise_bump=0.025,
            noise_scale=420.0,
        ),
        "anodized_navy": make_pbr_mat(
            "Mat_Anodized_Navy",
            base_color=(0.012, 0.06, 0.18),
            metallic=0.88,
            roughness=0.24,
            coat=0.35,
            coat_roughness=0.10,
        ),
        "chrome_crest": make_pbr_mat(
            "Mat_Chrome_Crest",
            base_color=(0.86, 0.91, 0.98),
            metallic=0.99,
            roughness=0.09,
            coat=0.30,
            coat_roughness=0.05,
        ),
        "gunmetal_bolt": make_pbr_mat(
            "Mat_Gunmetal_Bolt",
            base_color=(0.08, 0.10, 0.14),
            metallic=0.94,
            roughness=0.30,
        ),
        "cnc_steel": make_pbr_mat(
            "Mat_CNC_Steel",
            base_color=(0.46, 0.52, 0.60),
            metallic=0.95,
            roughness=0.26,
            noise_bump=0.035,
            noise_scale=500.0,
        ),
        "brass_rivet": make_pbr_mat(
            "Mat_Brass_Rivet",
            base_color=(0.82, 0.56, 0.14),
            metallic=0.97,
            roughness=0.18,
        ),
        "clear_cyan_pc": make_pbr_mat(
            "Mat_Clear_Cyan_PC",
            base_color=(0.04, 0.52, 0.88),
            metallic=0.04,
            roughness=0.14,
            coat=0.95,
            coat_roughness=0.05,
            transmission=0.72,
            ior=1.56,
            alpha=0.88,
        ),
        "energy_glow": make_pbr_mat(
            "Mat_Energy_Glow",
            base_color=(0.25, 0.88, 1.0),
            metallic=0.10,
            roughness=0.14,
            emission_color=(0.08, 0.78, 1.0),
            emission_strength=1.85,
        ),
        "clear_lens": make_pbr_mat(
            "Mat_Clear_Lens",
            base_color=(0.85, 0.95, 1.0),
            metallic=0.0,
            roughness=0.04,
            coat=1.0,
            coat_roughness=0.02,
            transmission=0.88,
            ior=1.50,
            alpha=0.22,
        ),
        "pom_charcoal": make_pbr_mat(
            "Mat_POM_Charcoal",
            base_color=(0.08, 0.11, 0.16),
            metallic=0.05,
            roughness=0.40,
            coat=0.15,
            coat_roughness=0.22,
        ),
        "pom_cyan_tip": make_pbr_mat(
            "Mat_POM_Cyan_Tip",
            base_color=(0.06, 0.56, 0.88),
            metallic=0.0,
            roughness=0.24,
            coat=0.4,
            coat_roughness=0.12,
        ),
    }


# ==============================================================================
# 3. BMESH GEOMETRY HELPERS (Lathe, Loft, Extrude, Bevel, Boolean, Smooth)
# ==============================================================================
def finalize_mesh(bm, name, mat, col, smooth_angle_deg=35.0, bevel_width=0.0, bevel_segments=2):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading on all polygons
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    if mat is not None:
        obj.data.materials.append(mat)

    if bevel_width > 0.0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = bevel_segments
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(smooth_angle_deg)
        bev.harden_normals = False

    # Preserve sharp creases cleanly on Blender 4.1+/5.x (without removed use_auto_smooth)
    if smooth_angle_deg is not None and smooth_angle_deg < 179.0:
        es = obj.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(smooth_angle_deg)

    return obj


def apply_all_modifiers(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as exc:
            print(f"[warn] modifier_apply failed on {obj.name}.{mod.name}: {exc}")
    obj.select_set(False)


def boolean_cut(target_obj, cutter_obj, solver="EXACT"):
    mod = target_obj.modifiers.new(name="BoolCut", type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter_obj
    try:
        mod.solver = solver
    except Exception:
        pass
    bpy.context.view_layer.objects.active = target_obj
    target_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    target_obj.select_set(False)
    bpy.data.objects.remove(cutter_obj, do_unlink=True)


def create_lathe_mesh(name, profile_rz_mm, segments, mat, col, close_bottom=True, close_top=True, smooth_angle_deg=36.0):
    """Revolve a 2D (radius_mm, z_mm) profile around Z axis."""
    bm = bmesh.new()
    rings = []
    n_pts = len(profile_rz_mm)

    for r_mm, z_mm in profile_rz_mm:
        r = r_mm * MM
        z = z_mm * MM
        if r <= 1e-7:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                ang = (2.0 * math.pi * i) / segments
                ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
            rings.append(ring)

    for k in range(n_pts - 1):
        r0 = rings[k]
        r1 = rings[k + 1]
        if len(r0) == 1 and len(r1) == segments:
            c = r0[0]
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((c, r1[ni], r1[i]))
        elif len(r0) == segments and len(r1) == 1:
            c = r1[0]
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((r0[i], r0[ni], c))
        elif len(r0) == segments and len(r1) == segments:
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if close_bottom and len(rings[0]) == segments:
        bm.faces.new(list(reversed(rings[0])))
    if close_top and len(rings[-1]) == segments:
        bm.faces.new(rings[-1])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return finalize_mesh(bm, name, mat, col, smooth_angle_deg=smooth_angle_deg)


def create_loft_solid(name, sections_pts_mm, mat, col, closed_loop=False, smooth_angle_deg=38.0):
    """
    Create a watertight solid by lofting a sequence of cross-section rings.
    sections_pts_mm: list of rings, each ring is a list of (x_mm, y_mm, z_mm) of equal length.
    """
    bm = bmesh.new()
    rings = []
    for sec in sections_pts_mm:
        rings.append([bm.verts.new((p[0] * MM, p[1] * MM, p[2] * MM)) for p in sec])

    m = len(rings[0])
    n = len(rings)
    last_idx = n if closed_loop else n - 1
    for i in range(last_idx):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for j in range(m):
            nj = (j + 1) % m
            try:
                bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
            except ValueError:
                pass

    if not closed_loop:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(rings[-1])
        except ValueError:
            pass

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return finalize_mesh(bm, name, mat, col, smooth_angle_deg=smooth_angle_deg)


def create_cylinder(name, radius_mm, z0_mm, z1_mm, segments, mat, col, loc_xy_mm=(0.0, 0.0), rot_z=0.0, bevel_mm=0.0):
    bm = bmesh.new()
    r = radius_mm * MM
    z0 = z0_mm * MM
    z1 = z1_mm * MM
    cx, cy = loc_xy_mm[0] * MM, loc_xy_mm[1] * MM
    bot = []
    top = []
    for i in range(segments):
        ang = rot_z + (2.0 * math.pi * i) / segments
        x = cx + r * math.cos(ang)
        y = cy + r * math.sin(ang)
        bot.append(bm.verts.new((x, y, z0)))
        top.append(bm.verts.new((x, y, z1)))
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    return finalize_mesh(bm, name, mat, col, smooth_angle_deg=35.0, bevel_width=bevel_mm * MM, bevel_segments=2)


def create_box(name, sx_mm, sy_mm, sz_mm, center_mm, rot_deg, mat, col, bevel_mm=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Diagonal((sx_mm * MM, sy_mm * MM, sz_mm * MM, 1.0))
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation((center_mm[0] * MM, center_mm[1] * MM, center_mm[2] * MM))
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m @ scale_m, verts=bm.verts)
    return finalize_mesh(bm, name, mat, col, smooth_angle_deg=35.0, bevel_width=bevel_mm * MM, bevel_segments=2)


def create_hex_socket_bolt(name, x_mm, y_mm, z_top_mm, head_r_mm, col, mats):
    """Realistic M1.8 countersunk socket-head screw with recessed hex socket."""
    outer = create_cylinder(
        name, head_r_mm, z_top_mm - 1.4, z_top_mm, 24, mats["gunmetal_bolt"], col,
        loc_xy_mm=(x_mm, y_mm), bevel_mm=0.14
    )
    apply_all_modifiers(outer)
    hex_cut = create_cylinder(
        name + "_hexcut", head_r_mm * 0.54, z_top_mm - 0.75, z_top_mm + 0.5, 6, None, col,
        loc_xy_mm=(x_mm, y_mm)
    )
    boolean_cut(outer, hex_cut)
    return outer


def join_objects(objs, new_name, col):
    """Apply modifiers on all objs and join into a single clean multi-material mesh object."""
    clean = [o for o in objs if o is not None and o.name in bpy.data.objects]
    for o in clean:
        apply_all_modifiers(o)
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


# ==============================================================================
# 4. LAYER 5: PERFORMANCE TIP — 平衡半圆轴尖 (0.0 .. 13.8 mm)
# ==============================================================================
def build_tip(mats, col):
    parts = []

    # 1) Low-friction cyan POM semi-flat dome contact tip (Z = 0.0 .. 3.8 mm)
    tip_profile = [
        (0.0, 0.0),
        (1.05, 0.0),
        (1.55, 0.16),
        (2.05, 0.55),
        (2.45, 1.15),
        (2.85, 1.95),
        (3.25, 2.75),
        (3.55, 3.25),
        (3.10, 3.80),
        (0.0, 3.80),
    ]
    parts.append(create_lathe_mesh("Tip_ContactCone", tip_profile, 48, mats["pom_cyan_tip"], col, smooth_angle_deg=42.0))

    # 2) Brushed steel bearing sleeve collar (Z = 3.1 .. 5.8 mm)
    collar_profile = [
        (3.25, 3.10),
        (4.55, 3.30),
        (4.85, 3.65),
        (4.85, 4.95),
        (4.55, 5.30),
        (4.15, 5.75),
        (3.10, 5.75),
    ]
    parts.append(create_lathe_mesh("Tip_SteelCollar", collar_profile, 48, mats["cnc_steel"], col, smooth_angle_deg=35.0))

    # 3) Main charcoal POM driver housing + upper mating boss (Z = 5.2 .. 13.8 mm)
    housing_profile = [
        (3.10, 5.20),
        (4.20, 5.40),
        (4.45, 7.60),
        (6.40, 8.20),
        (8.90, 8.65),
        (9.35, 9.10),
        (9.35, 10.75),
        (8.85, 11.20),
        (6.60, 11.35),
        (6.60, 12.60),
        (4.65, 12.85),
        (4.65, 13.65),
        (4.25, 13.90),
        (2.90, 13.90),
        (2.90, 11.20),
        (0.0, 11.20),
    ]
    parts.append(create_lathe_mesh("Tip_Housing", housing_profile, 48, mats["pom_charcoal"], col, smooth_angle_deg=36.0))

    # 4) 6 sculpted radial stabilization fins along the shaft (Z = 5.4 .. 8.8 mm)
    for i in range(6):
        ang = (2.0 * math.pi * i) / 6.0
        deg = math.degrees(ang)
        cx = 5.0 * math.cos(ang)
        cy = 5.0 * math.sin(ang)
        fin = create_box(
            f"Tip_Fin_{i}", 3.4, 0.95, 3.1, (cx, cy, 7.25), (0, -16, deg),
            mats["pom_charcoal"], col, bevel_mm=0.14
        )
        parts.append(fin)

    # 5) 3 radial bayonet locking lugs + anodized accent tabs on upper flange (120 deg)
    for i in range(3):
        ang = (2.0 * math.pi * i) / 3.0 + math.radians(30.0)
        deg = math.degrees(ang)
        cx = 9.4 * math.cos(ang)
        cy = 9.4 * math.sin(ang)
        lug = create_box(
            f"Tip_LockLug_{i}", 2.8, 3.6, 1.9, (cx, cy, 9.95), (0, 0, deg),
            mats["anodized_cobalt"], col, bevel_mm=0.22
        )
        parts.append(lug)

        # Recessed spring-catch tooth at top of driver
        tx = 6.9 * math.cos(ang)
        ty = 6.9 * math.sin(ang)
        tooth = create_box(
            f"Tip_Detent_{i}", 1.8, 2.2, 1.6, (tx, ty, 12.15), (0, 0, deg),
            mats["cnc_steel"], col, bevel_mm=0.12
        )
        parts.append(tooth)

    return join_objects(parts, "05_Tip_Balanced", col)


# ==============================================================================
# 5. LAYER 4: WEIGHT DISK — 双环均衡重力盘 (11.2 .. 16.0 mm)
# ==============================================================================
def build_weight_disk(mats, col):
    parts = []

    # 1) Main CNC-machined outer flywheel ring with chamfers (Z = 11.4 .. 15.8 mm)
    disk_profile = [
        (4.80, 11.50),
        (9.60, 11.50),
        (10.40, 11.80),
        (15.60, 11.80),
        (16.40, 11.35),
        (19.60, 11.35),
        (20.45, 12.10),
        (20.45, 15.05),
        (19.60, 15.80),
        (16.40, 15.80),
        (15.60, 15.30),
        (10.40, 15.30),
        (9.60, 15.75),
        (5.20, 15.75),
        (4.80, 15.35),
        (4.80, 11.50),
    ]
    disk_body = create_lathe_mesh("WeightDisk_Body", disk_profile, 72, mats["cnc_steel"], col, close_bottom=False, close_top=False, smooth_angle_deg=32.0)
    apply_all_modifiers(disk_body)

    # 2) Boolean-cut 3 curved aerospace weight-relief windows (70 deg arcs, R=10.7..15.3)
    for k in range(3):
        a0 = math.radians(k * 120.0 + 18.0)
        a1 = math.radians(k * 120.0 + 88.0)
        steps = 12
        bm = bmesh.new()
        r_in, r_out = 10.6 * MM, 15.3 * MM
        z0, z1 = 10.5 * MM, 16.8 * MM
        bot_ring = []
        top_ring = []
        # outer arc
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * (s / steps)
            bot_ring.append(bm.verts.new((r_out * math.cos(a), r_out * math.sin(a), z0)))
            top_ring.append(bm.verts.new((r_out * math.cos(a), r_out * math.sin(a), z1)))
        # inner arc reversed
        for s in range(steps, -1, -1):
            a = a0 + (a1 - a0) * (s / steps)
            bot_ring.append(bm.verts.new((r_in * math.cos(a), r_in * math.sin(a), z0)))
            top_ring.append(bm.verts.new((r_in * math.cos(a), r_in * math.sin(a), z1)))
        m = len(bot_ring)
        for i in range(m):
            ni = (i + 1) % m
            bm.faces.new((bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]))
        bm.faces.new(list(reversed(bot_ring)))
        bm.faces.new(top_ring)
        cutter = finalize_mesh(bm, f"WD_WinCut_{k}", None, col, smooth_angle_deg=180.0)
        boolean_cut(disk_body, cutter)

    # 3) Boolean-cut 24 precision perimeter knurl flutes around R = 20.45 mm
    knurl_objs = []
    for i in range(24):
        ang = (2.0 * math.pi * i) / 24.0
        deg = math.degrees(ang)
        kx = 20.55 * math.cos(ang)
        ky = 20.55 * math.sin(ang)
        knurl_objs.append(
            create_box(f"WD_Knurl_{i}", 0.95, 1.05, 3.0, (kx, ky, 13.58), (0, 0, deg + 45.0), None, col)
        )
    knurl_cutter = join_objects(knurl_objs, "WD_KnurlCutter", col)
    boolean_cut(disk_body, knurl_cutter)

    # Re-add EdgeSplit for crisp CNC bevel shading after Booleans
    es = disk_body.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(34.0)
    parts.append(disk_body)

    # 4) 6 Embedded brass/tungsten precision balance weights around rim (R = 18.0 mm)
    for i in range(6):
        ang = math.radians(i * 60.0 + 30.0)
        rx = 18.0 * math.cos(ang)
        ry = 18.0 * math.sin(ang)
        rivet = create_cylinder(
            f"WD_BrassWeight_{i}", 1.35, 11.25, 15.92, 20, mats["brass_rivet"], col,
            loc_xy_mm=(rx, ry), bevel_mm=0.18
        )
        parts.append(rivet)

    # 5) Dark gunmetal inner engagement ring (with 3 alignment notches)
    hub_ring = create_lathe_mesh(
        "WD_HubCollar",
        [(4.80, 15.20), (8.40, 15.20), (8.80, 15.65), (8.80, 16.05), (5.20, 16.05), (4.80, 15.65), (4.80, 15.20)],
        36, mats["gunmetal_bolt"], col, close_bottom=False, close_top=False, smooth_angle_deg=32.0
    )
    parts.append(hub_ring)

    return join_objects(parts, "04_WeightDisk_Balanced", col)


# ==============================================================================
# 6. LAYER 3: ATTACK RING — 飓风三翼压铸战环 (15.0 .. 23.0 mm, R_max = 26.0 mm)
# ==============================================================================
def build_attack_ring(mats, col):
    parts = []

    # 1) Central die-cast structural core & recessed Energy Ring seating deck
    core_profile = [
        (7.50, 15.40),
        (10.80, 15.40),
        (11.60, 15.95),
        (17.80, 15.95),
        (18.60, 16.65),
        (18.60, 20.60),
        (17.60, 21.15),
        (15.60, 21.15),
        (14.80, 20.45),
        (10.20, 20.45),
        (9.50, 21.35),
        (8.10, 21.35),
        (7.50, 20.75),
        (7.50, 15.40),
    ]
    core_obj = create_lathe_mesh("AR_CoreDeck", core_profile, 72, mats["diecast_silver"], col, close_bottom=False, close_top=False, smooth_angle_deg=34.0)
    parts.append(core_obj)

    # 2) 3 Sweeping Logarithmic-Spiral Sculpted Aero-Blades (lofted airfoil cross-sections!)
    # Each wing sweeps ~106 deg with dramatic variable thickness, upturned upper scoop,
    # sharp faceted outer attack edge, and undercut smash-bevel.
    blade_objs = []
    inlay_objs = []
    for k in range(3):
        base_ang = math.radians(k * 120.0)
        n_stations = 24
        sections = []
        inlay_sections = []

        for s in range(n_stations):
            t = s / (n_stations - 1)  # 0 = trailing root -> 1 = leading strike nose
            ang = base_ang + math.radians(t * 104.0)

            # Smoothly rising outer contour with aggressive hooked impact nose near t=0.88
            nose_taper = 1.0 - max(0.0, (t - 0.88) / 0.12) ** 2 * 0.16
            r_outer = (18.4 + 7.9 * (t ** 0.72)) * nose_taper
            # Subtle twin-step serration wave along outer edge for mechanical bite
            r_outer += 0.55 * math.sin(t * math.pi * 3.0) * math.sin(t * math.pi)
            r_inner = 15.6 + 1.4 * math.sin(t * math.pi)

            # Vertical aerodynamic ramp: rises slightly toward leading edge for upper-smash profile
            z_bot = 15.45 + 0.55 * (1.0 - t) + 0.35 * math.sin(t * math.pi)
            z_top = 20.85 + 2.15 * (t ** 0.85) * (1.0 - 0.18 * max(0.0, (t - 0.85) / 0.15))
            z_mid_out = z_bot + (z_top - z_bot) * 0.56
            z_scoop = z_top - 0.65 * math.sin(t * math.pi)

            # 8-point faceted aerodynamic cross-section (inner-top -> upper-crest -> chamfer -> strike-edge -> lower-bevel -> inner-bot)
            r_mid_in = r_inner + (r_outer - r_inner) * 0.34
            r_crest = r_inner + (r_outer - r_inner) * 0.74
            r_bevel_bot = r_inner + (r_outer - r_inner) * 0.82

            # Slight pitch twist at tip
            ca, sa = math.cos(ang), math.sin(ang)
            pts = [
                (r_inner * ca, r_inner * sa, z_bot + 0.4),
                (r_mid_in * ca, r_mid_in * sa, z_bot),
                (r_bevel_bot * ca, r_bevel_bot * sa, z_bot + 0.45),
                (r_outer * ca, r_outer * sa, z_mid_out - 0.55),
                (r_outer * ca, r_outer * sa, z_mid_out + 0.55),
                (r_crest * ca, r_crest * sa, z_top),
                (r_mid_in * ca, r_mid_in * sa, z_scoop),
                (r_inner * ca, r_inner * sa, z_top - 0.7),
            ]
            sections.append(pts)

            # Metallic Cobalt painted groove inlay nestled in the upper blade channel (t = 0.16 .. 0.86)
            if 0.15 <= t <= 0.87:
                ti = (t - 0.15) / 0.72
                w_scale = math.sin(ti * math.pi) ** 0.55
                r_c = (r_mid_in + r_crest) * 0.50
                hw = 1.15 * w_scale + 0.25
                z_in_top = (z_scoop + z_top) * 0.5 + 0.18 * w_scale
                z_in_bot = z_in_top - 0.55
                inlay_sections.append([
                    ((r_c - hw) * ca, (r_c - hw) * sa, z_in_bot),
                    ((r_c + hw) * ca, (r_c + hw) * sa, z_in_bot),
                    ((r_c + hw * 0.78) * ca, (r_c + hw * 0.78) * sa, z_in_top),
                    ((r_c - hw * 0.78) * ca, (r_c - hw * 0.78) * sa, z_in_top),
                ])

        blade = create_loft_solid(f"AR_AeroBlade_{k}", sections, mats["diecast_silver"], col, closed_loop=False, smooth_angle_deg=34.0)
        apply_all_modifiers(blade)

        # Boolean-cut crisp interior aerospace air-intake slot cleanly inside the blade shoulder
        vent_ang = base_ang + math.radians(52.0)
        vx = 19.6 * math.cos(vent_ang)
        vy = 19.6 * math.sin(vent_ang)
        vent_cut = create_box(
            f"AR_VentCut_{k}", 1.7, 5.2, 10.0, (vx, vy, 19.0),
            (0, 0, math.degrees(vent_ang) + 18.0), None, col
        )
        boolean_cut(blade, vent_cut)

        es = blade.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(34.0)
        blade_objs.append(blade)

        inlay = create_loft_solid(f"AR_CobaltInlay_{k}", inlay_sections, mats["anodized_cobalt"], col, closed_loop=False, smooth_angle_deg=36.0)
        inlay_objs.append(inlay)

        # Reinforcing chamfered anodized bumper lug flush on each leading strike nose
        nose_ang = base_ang + math.radians(96.0)
        nx = 23.0 * math.cos(nose_ang)
        ny = 23.0 * math.sin(nose_ang)
        bumper = create_box(
            f"AR_NoseBumper_{k}", 2.8, 2.0, 4.2, (nx, ny, 19.1),
            (0, 6, math.degrees(nose_ang) + 16.0), mats["anodized_cobalt"], col, bevel_mm=0.35
        )
        parts.append(bumper)

        # 2 precision M1.8 socket-head screws per wing on inner deck & outer bridge
        b1_ang = base_ang + math.radians(24.0)
        parts.append(create_hex_socket_bolt(f"AR_BoltA_{k}", 16.6 * math.cos(b1_ang), 16.6 * math.sin(b1_ang), 21.45, 1.25, col, mats))
        b2_ang = base_ang + math.radians(68.0)
        parts.append(create_hex_socket_bolt(f"AR_BoltB_{k}", 16.8 * math.cos(b2_ang), 16.8 * math.sin(b2_ang), 21.65, 1.15, col, mats))

    parts.extend(blade_objs)
    parts.extend(inlay_objs)
    return join_objects(parts, "03_AttackRing_Gale", col)


# ==============================================================================
# 7. LAYER 2: ENERGY RING — 透明青风导流晶环 (20.4 .. 25.6 mm, R_max = 21.8 mm)
# ==============================================================================
def build_energy_ring(mats, col):
    parts = []

    # 1) Translucent polycarbonate stepped inner ring with 12 jewel-like specular facets
    ring_profile = [
        (6.40, 20.65),
        (10.00, 20.65),
        (11.40, 20.95),
        (15.20, 21.25),
        (15.65, 21.85),
        (15.20, 23.25),
        (13.60, 24.45),
        (10.40, 24.85),
        (8.60, 24.85),
        (7.70, 24.10),
        (6.40, 24.10),
        (6.40, 20.65),
    ]
    base_ring = create_lathe_mesh("ER_ClearBase", ring_profile, 60, mats["clear_cyan_pc"], col, close_bottom=False, close_top=False, smooth_angle_deg=34.0)
    parts.append(base_ring)

    # 2) 3 Dramatic Swept Vortex Wind-Wings (translucent clear polycarbonate + luminous energy veins)
    for k in range(3):
        base_ang = math.radians(k * 120.0 + 18.0)
        n_st = 20
        wing_secs = []
        glow_secs = []

        for s in range(n_st):
            t = s / (n_st - 1)
            ang = base_ang + math.radians(t * 92.0)
            ca, sa = math.cos(ang), math.sin(ang)

            # Graceful feather-like curve arching above the die-cast blade shoulder
            env = math.sin(t * math.pi) ** 0.60
            r_in = 10.6 + 2.2 * t
            r_out = 14.8 + 7.2 * (t ** 0.78) * (1.0 - 0.14 * max(0.0, (t - 0.85) / 0.15))
            z_base = 21.35 + 1.35 * t
            z_crest = 24.45 + 1.30 * env - 0.55 * (t ** 2)

            r_mid = r_in + (r_out - r_in) * 0.58
            wing_secs.append([
                (r_in * ca, r_in * sa, z_base),
                (r_mid * ca, r_mid * sa, z_base + 0.35),
                (r_out * ca, r_out * sa, z_base + 0.95),
                (r_out * ca, r_out * sa, z_base + 1.55),
                (r_mid * ca, r_mid * sa, z_crest),
                (r_in * ca, r_in * sa, z_crest - 0.35),
            ])

            # Glowing cyan energy conduit stripe embedded along the ridge
            if 0.10 <= t <= 0.88:
                tg = (t - 0.10) / 0.78
                gw = 0.65 * (math.sin(tg * math.pi) ** 0.5) + 0.16
                rg = r_in + (r_out - r_in) * 0.52
                zg = z_crest - 0.08
                glow_secs.append([
                    ((rg - gw) * ca, (rg - gw) * sa, zg - 0.25),
                    ((rg + gw) * ca, (rg + gw) * sa, zg - 0.25),
                    ((rg + gw * 0.65) * ca, (rg + gw * 0.65) * sa, zg + 0.26),
                    ((rg - gw * 0.65) * ca, (rg - gw * 0.65) * sa, zg + 0.26),
                ])

        parts.append(create_loft_solid(f"ER_VortexWing_{k}", wing_secs, mats["clear_cyan_pc"], col, closed_loop=False, smooth_angle_deg=38.0))
        parts.append(create_loft_solid(f"ER_EnergyVein_{k}", glow_secs, mats["energy_glow"], col, closed_loop=False, smooth_angle_deg=40.0))

        # Sculpted anodized metallic shoulder clasp cleanly seated near the inner wing root (no intersection!)
        clasp_ang = base_ang + math.radians(12.0)
        bx = 12.6 * math.cos(clasp_ang)
        by = 12.6 * math.sin(clasp_ang)
        clasp = create_box(
            f"ER_ShoulderClasp_{k}", 2.8, 1.45, 0.85, (bx, by, 24.95),
            (0, 0, math.degrees(clasp_ang)), mats["anodized_navy"], col, bevel_mm=0.16
        )
        parts.append(clasp)

    # 3) 12 inner prismatic ribs inside the clear wheel collar (catch light dramatically)
    for i in range(12):
        ang = (2.0 * math.pi * i) / 12.0
        rx = 10.6 * math.cos(ang)
        ry = 10.6 * math.sin(ang)
        rib = create_box(
            f"ER_InnerRib_{i}", 2.2, 0.55, 0.85, (rx, ry, 24.75),
            (0, 0, math.degrees(ang)), mats["anodized_cobalt"], col, bevel_mm=0.08
        )
        parts.append(rib)

    return join_objects(parts, "02_EnergyRing_Gale", col)


# ==============================================================================
# 8. LAYER 1: FACE BOLT / CAP — 六角烈风战神螺栓 (16.5 .. 28.0 mm)
# ==============================================================================
def build_cap(mats, col):
    parts = []

    # 1) Precision hexagonal anodized aluminum Face Bolt head (Z = 24.1 .. 27.6 mm)
    hex_head = create_cylinder(
        "Cap_HexHead", 7.35, 24.10, 27.55, 6, mats["anodized_cobalt"], col,
        rot_z=math.radians(30.0), bevel_mm=0.42
    )
    apply_all_modifiers(hex_head)

    # Recessed circular emblem pocket cut into top of hex head (R = 5.55 mm, Z = 26.55 .. 28.5)
    pocket_cut = create_cylinder("Cap_PocketCut", 5.55, 26.55, 28.80, 48, None, col)
    boolean_cut(hex_head, pocket_cut)

    es = hex_head.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
    es.use_edge_angle = True
    es.split_angle = math.radians(32.0)
    parts.append(hex_head)

    # 2) Machined chrome inner bezel ring framing the Spirit Emblem
    bezel = create_lathe_mesh(
        "Cap_ChromeBezel",
        [(5.05, 26.45), (5.58, 26.45), (5.58, 27.52), (5.12, 27.62), (4.95, 27.35), (4.95, 26.45)],
        48, mats["chrome_crest"], col, close_bottom=False, close_top=False, smooth_angle_deg=32.0
    )
    parts.append(bezel)

    # 3) Deep navy recessed backing plate inside emblem pocket
    plate = create_cylinder("Cap_EmblemPlate", 5.15, 26.25, 26.62, 48, mats["anodized_navy"], col)
    parts.append(plate)

    # 4) 3D Sculpted Chrome "Gale Tempest" Tri-Blade Relief Emblem (Z = 26.6 .. 27.45 mm)
    for k in range(3):
        base_ang = math.radians(k * 120.0)
        crest_secs = []
        for s in range(12):
            t = s / 11.0
            ang = base_ang + math.radians(t * 95.0)
            ca, sa = math.cos(ang), math.sin(ang)
            r_c = 1.65 + 3.05 * (t ** 0.85)
            hw = 0.68 * (1.0 - 0.65 * t) * (0.4 + 0.6 * math.sin(t * math.pi) ** 0.4)
            z0 = 26.58
            z1 = 27.38 - 0.25 * t
            crest_secs.append([
                ((r_c - hw) * ca, (r_c - hw) * sa, z0),
                ((r_c + hw) * ca, (r_c + hw) * sa, z0),
                ((r_c + hw * 0.55) * ca, (r_c + hw * 0.55) * sa, z1),
                ((r_c - hw * 0.55) * ca, (r_c - hw * 0.55) * sa, z1),
            ])
        parts.append(create_loft_solid(f"Cap_TempestBlade_{k}", crest_secs, mats["chrome_crest"], col, smooth_angle_deg=36.0))

    # 5) Central faceted luminous cyan core crystal gem (Z = 26.6 .. 27.65 mm)
    gem_profile = [
        (0.0, 26.60),
        (1.65, 26.60),
        (1.65, 27.10),
        (1.15, 27.55),
        (0.0, 27.68),
    ]
    parts.append(create_lathe_mesh("Cap_CoreGem", gem_profile, 6, mats["energy_glow"], col, smooth_angle_deg=20.0))

    # 6) Subtle curved protective crystal dome over the emblem (clear acrylic)
    lens_profile = [
        (4.95, 27.30),
        (4.30, 27.68),
        (3.10, 27.92),
        (1.60, 28.04),
        (0.0, 28.08),
    ]
    parts.append(create_lathe_mesh("Cap_ClearDome", lens_profile, 48, mats["clear_lens"], col, close_bottom=False, close_top=False, smooth_angle_deg=60.0))

    # 7) Authentic lower locking screw stem (visible in Exploded View! Z = 16.5 .. 24.2 mm)
    stem_profile = [
        (0.0, 16.50),
        (2.40, 16.50),
        (2.85, 16.95),
        (2.85, 23.60),
        (3.85, 23.85),
        (5.40, 24.25),
        (0.0, 24.25),
    ]
    parts.append(create_lathe_mesh("Cap_LockShaft", stem_profile, 36, mats["gunmetal_bolt"], col, smooth_angle_deg=32.0))

    # Twin thread/bayonet locking lugs on shaft (makes the face bolt look authentically mechanical!)
    for ring_idx in range(3):
        z_lug = 17.6 + ring_idx * 1.35
        for side in (0, 180):
            ang = math.radians(side + ring_idx * 12.0)
            lx = 2.95 * math.cos(ang)
            ly = 2.95 * math.sin(ang)
            lug = create_box(
                f"Cap_ThreadLug_{ring_idx}_{side}", 1.15, 1.9, 0.65, (lx, ly, z_lug),
                (0, 0, math.degrees(ang)), mats["gunmetal_bolt"], col, bevel_mm=0.10
            )
            parts.append(lug)

    return join_objects(parts, "01_Cap_FaceBolt", col)


# ==============================================================================
# 9. STUDIO LIGHTING, CYCLORAMA, RENDERING & GLB EXPORT
# ==============================================================================
def setup_studio_scene(col_studio):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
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
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception as exc:
        print(f"[info] OIDN setup note: {exc}")
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX tone mapping with controlled studio exposure for crisp metallic contrast
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.75

    # Deep dark tech-studio environment (dark reflections make chrome & anodized cobalt gleam!)
    world = bpy.data.worlds.new("GaleStudioWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    w_bg.inputs["Color"].default_value = (0.015, 0.028, 0.055, 1.0)
    w_bg.inputs["Strength"].default_value = 0.35
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # Dark anodized reflective studio pedestal floor at Z = 0
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=0.60)
    floor_mat = make_pbr_mat("Mat_StudioFloor", base_color=(0.015, 0.022, 0.036), metallic=0.22, roughness=0.26, coat=0.35, coat_roughness=0.14)
    floor = finalize_mesh(bm, "Studio_Floor", floor_mat, col_studio, smooth_angle_deg=60.0)
    floor.location = (0.0, 0.0, -0.0001)

    # Balanced 3-Point + Overhead Rim Softbox Rig (calibrated for rich metallic contrast without blowouts)
    def add_area_light(name, loc, target, energy, size_x, size_y, color):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_to_collection(lobj, col_studio)
        return lobj

    target_c = (0.0, 0.0, 0.018)
    # Key crisp white softbox (front-left high)
    add_area_light("Light_Key", (-0.13, -0.12, 0.14), target_c, 1.35, 0.14, 0.10, (1.0, 0.98, 0.95))
    # Cool cyan-blue rim light (back-right) to sculpt die-cast bevels & clear PC edges
    add_area_light("Light_RimCyan", (0.14, 0.12, 0.10), target_c, 1.85, 0.16, 0.07, (0.45, 0.84, 1.0))
    # Subtle fill light (front-right low) to illuminate the driver tip & knurled weight disk
    add_area_light("Light_Fill", (0.13, -0.11, 0.045), target_c, 0.65, 0.14, 0.08, (0.78, 0.88, 1.0))
    # Overhead specular strip (creates razor-sharp chrome highlights on blades & hex cap)
    add_area_light("Light_TopStrip", (0.0, 0.02, 0.22), target_c, 0.95, 0.16, 0.035, (0.95, 0.98, 1.0))

    # Camera
    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 75.0
    cam_data.clip_start = 0.002
    cam_data.clip_end = 10.0
    cam_obj = bpy.data.objects.new("Studio_Camera", cam_data)
    link_to_collection(cam_obj, col_studio)
    scene.camera = cam_obj
    return cam_obj


def aim_camera(cam_obj, loc, target, lens=75.0):
    cam_obj.data.lens = lens
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def export_glb_objects(objs, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_yup=True,
    )
    bpy.ops.object.select_all(action="DESELECT")


# ==============================================================================
# 10. MAIN BUILD, EXPORT & RENDER PIPELINE
# ==============================================================================
def main():
    clear_everything()
    mats = build_materials()

    col_root = get_or_create_collection("Gale_Striker")
    col_studio = get_or_create_collection("Studio_Rig")

    tip = build_tip(mats, col_root)
    weight = build_weight_disk(mats, col_root)
    attack = build_attack_ring(mats, col_root)
    energy = build_energy_ring(mats, col_root)
    cap = build_cap(mats, col_root)

    all_parts = [cap, energy, attack, weight, tip]

    # Log polygon counts & exact bounding boxes
    total_polys = 0
    print("=== GALE STRIKER 5-LAYER MODEL SUMMARY ===")
    for p in all_parts:
        n_poly = len(p.data.polygons)
        total_polys += n_poly
        bb = [p.matrix_world @ Vector(c) for c in p.bound_box]
        z_min = min(v.z for v in bb) / MM
        z_max = max(v.z for v in bb) / MM
        r_max = max(math.hypot(v.x, v.y) for v in bb) / MM
        print(f"  {p.name:22s} | polys={n_poly:5d} | R_max={r_max:5.2f} mm | Z=[{z_min:5.2f}, {z_max:5.2f}] mm")
    print(f"  TOTAL POLYS = {total_polys}")

    # Export individual modular part GLBs + full assembled GLB (assembled pose at Z=0..28mm)
    part_files = [
        (cap, "gale_cap.glb"),
        (energy, "gale_energy_ring.glb"),
        (attack, "gale_attack_ring.glb"),
        (weight, "gale_weight_disk.glb"),
        (tip, "gale_tip.glb"),
    ]
    for obj, fname in part_files:
        export_glb_objects([obj], os.path.join(GLB_DIR, fname))
    export_glb_objects(all_parts, os.path.join(GLB_DIR, "gale_assembled.glb"))

    # Setup Studio Rig for Cycles renders
    cam = setup_studio_scene(col_studio)

    # Save assembled .blend scene BEFORE moving parts for exploded render
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)

    # 1) Hero 3/4 Beauty Shot (Assembled, full silhouette with breathing room)
    aim_camera(cam, (0.078, -0.084, 0.068), (0.0, 0.0, 0.015), lens=72.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "gale_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2) Top-Down Engineering / Blade Silhouette Shot (Assembled, full 52mm diameter visible!)
    aim_camera(cam, (0.0, -0.012, 0.155), (0.0, 0.0, 0.018), lens=76.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "gale_top.png")
    bpy.ops.render.render(write_still=True)

    # 3) Dramatic 5-Layer Exploded View Shot (ALL 5 layers clearly framed from tip to cap!)
    explode_offsets = [
        (tip, 0.000),
        (weight, 0.012),
        (attack, 0.025),
        (energy, 0.039),
        (cap, 0.052),
    ]
    for obj, dz in explode_offsets:
        obj.location.z = dz

    aim_camera(cam, (0.145, -0.155, 0.088), (0.0, 0.0, 0.040), lens=64.0)
    bpy.context.scene.render.filepath = os.path.join(RENDER_DIR, "gale_exploded.png")
    bpy.ops.render.render(write_still=True)

    # Restore assembled positions & re-save clean .blend
    for obj, _ in explode_offsets:
        obj.location.z = 0.0
    aim_camera(cam, (0.078, -0.084, 0.068), (0.0, 0.0, 0.015), lens=72.0)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("=== DONE: BLEND, 6 GLBs, 3 CYCLES RENDERS SAVED ===")


main()
