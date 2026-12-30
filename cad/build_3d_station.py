"""Procedural Blender 4.5 scene builder for:
Tram Uom Mam Thuy Canh Tu Dong (Ebb & Flow + TDS + Arduino Uno R3 + ESP32-CAM)

Units: 1 Blender unit = 1 meter. Tabletop top surface is Z = 0.0.
Zones:
  Left   (X in [-0.40, -0.18]) : Isolated Electronics Control Deck + 12V PSU
  Center (X in [-0.155, +0.155]): Mini Mica Hydroponic Greenhouse + 12 Lettuce Seedlings
  Right  (X in [+0.195, +0.36]) : Nutrient Reservoir, Pump, TDS Probe, Part A/B Bottles
"""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

random.seed(42)


# ---------------------------------------------------------------------------
# Helpers: scene reset, collections, objects, materials (Blender 4.5/5.x safe)
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    return scene


def get_or_create_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def set_bsdf_input(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def make_material(
    name,
    color=(0.8, 0.8, 0.8, 1.0),
    roughness=0.45,
    metallic=0.0,
    transmission=0.0,
    alpha=1.0,
    ior=1.45,
    subsurface=0.0,
    emission_color=None,
    emission_strength=0.0,
    specular=0.5,
    coat=0.0,
):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    set_bsdf_input(bsdf, "Base Color", color)
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, "Metallic", metallic)
    set_bsdf_input(bsdf, "IOR", ior)
    set_bsdf_input(bsdf, "Specular IOR Level", specular)
    set_bsdf_input(bsdf, "Coat Weight", coat)
    if transmission > 0.0:
        set_bsdf_input(bsdf, "Transmission Weight", transmission)
    if alpha < 1.0:
        set_bsdf_input(bsdf, "Alpha", alpha)
        if hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = 'NONE'
    if subsurface > 0.0:
        set_bsdf_input(bsdf, "Subsurface Weight", subsurface)
        set_bsdf_input(bsdf, "Subsurface Scale", 0.004)
    if emission_color is not None and emission_strength > 0.0:
        set_bsdf_input(bsdf, "Emission Color", emission_color)
        set_bsdf_input(bsdf, "Emission Strength", emission_strength)
    return mat


def make_wood_material(name, base_col=(0.56, 0.38, 0.21, 1.0), dark_col=(0.40, 0.25, 0.13, 1.0), roughness=0.52):
    mat = make_material(name, color=base_col, roughness=roughness, specular=0.38)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (12.0, 2.2, 12.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Distortion"].default_value = 1.4
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = dark_col
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = base_col
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002

    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_rockwool_material():
    mat = make_material("Mat_Rockwool", color=(0.64, 0.50, 0.25, 1.0), roughness=0.92, specular=0.15)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260.0
    noise.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.48, 0.36, 0.16, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.72, 0.57, 0.29, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_box(name, size, location, col, mat=None, rotation=(0.0, 0.0, 0.0), bevel=0.0, smooth=False):
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=bm.edges[:],
            offset=bevel,
            segments=2,
            affect='EDGES',
            clamp_overlap=True,
        )
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if mat:
        obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = smooth
    return link_obj(obj, col)


def add_cylinder(name, radius, depth, location, col, mat=None, rotation=(0.0, 0.0, 0.0), segments=24, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if mat:
        obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = smooth
    return link_obj(obj, col)


def add_hollow_tray(name, outer_size, wall, bottom_t, z_bottom, center_xy, col, mat=None):
    ox, oy, oz = outer_size
    cx, cy = center_xy
    objs = []
    # Bottom plate
    objs.append(add_box(f"{name}_Bottom", (ox, oy, bottom_t), (cx, cy, z_bottom + bottom_t / 2), col, mat, bevel=0.001))
    # Front / Back walls
    wh = oz - bottom_t
    wz = z_bottom + bottom_t + wh / 2
    objs.append(add_box(f"{name}_WallFront", (ox, wall, wh), (cx, cy - oy / 2 + wall / 2, wz), col, mat, bevel=0.0008))
    objs.append(add_box(f"{name}_WallBack",  (ox, wall, wh), (cx, cy + oy / 2 - wall / 2, wz), col, mat, bevel=0.0008))
    # Left / Right walls
    iy = oy - 2 * wall
    objs.append(add_box(f"{name}_WallLeft",  (wall, iy, wh), (cx - ox / 2 + wall / 2, cy, wz), col, mat, bevel=0.0008))
    objs.append(add_box(f"{name}_WallRight", (wall, iy, wh), (cx + ox / 2 - wall / 2, cy, wz), col, mat, bevel=0.0008))
    return objs


def add_tube(name, points, radius, col, mat, resolution=12, bevel_res=6):
    curve_data = bpy.data.curves.new(name + "_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.resolution_u = resolution
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = bevel_res
    curve_data.fill_mode = 'FULL'

    spline = curve_data.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))

    obj = bpy.data.objects.new(name, curve_data)
    obj.data.materials.append(mat)
    return link_obj(obj, col)


def add_rod_between(name, p1, p2, radius, col, mat):
    v1 = Vector(p1)
    v2 = Vector(p2)
    diff = v2 - v1
    length = diff.length
    if length < 1e-6:
        return None
    mid = (v1 + v2) * 0.5
    rot_quat = Vector((0.0, 0.0, 1.0)).rotation_difference(diff.normalized())
    obj = add_cylinder(name, radius, length, mid, col, mat, segments=16)
    obj.rotation_euler = rot_quat.to_euler()
    return obj


# ---------------------------------------------------------------------------
# Pure-Python 5x7 LCD Bitmap Texture Generator (no PIL required)
# ---------------------------------------------------------------------------

FONT_5X7 = {
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    '%': ["11001", "11010", "00100", "00100", "01011", "10011", "00000"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'm': ["00000", "00000", "11010", "10101", "10101", "10101", "10001"],
    'p': ["00000", "00000", "11110", "10001", "11110", "10000", "10000"],
}


def create_lcd_material():
    w, h = 384, 96
    img = bpy.data.images.new("LCD1602_Screen", width=w, height=h, alpha=False)
    bg = (0.14, 0.56, 0.90, 1.0)     # Classic backlit blue LCD
    cell_bg = (0.10, 0.45, 0.78, 1.0)
    fg = (0.94, 0.98, 1.00, 1.0)     # Crisp white pixels

    pixels = [0.0] * (w * h * 4)
    for idx in range(w * h):
        base = idx * 4
        pixels[base] = bg[0]
        pixels[base + 1] = bg[1]
        pixels[base + 2] = bg[2]
        pixels[base + 3] = 1.0

    def set_px(px, py, col):
        if 0 <= px < w and 0 <= py < h:
            b = (py * w + px) * 4
            pixels[b] = col[0]
            pixels[b + 1] = col[1]
            pixels[b + 2] = col[2]
            pixels[b + 3] = 1.0

    rows = ["25.5C 78% 320ppm", "G2A P0 H0 F0 L1 "]
    char_w, char_h = 22, 34
    start_x = 16
    row_y_top = [52, 10]  # Blender image y=0 is bottom

    for r_idx, text in enumerate(rows):
        y0 = row_y_top[r_idx]
        for c_idx, ch in enumerate(text[:16]):
            x0 = start_x + c_idx * char_w
            for dy in range(28):
                for dx in range(18):
                    set_px(x0 + dx, y0 + dy, cell_bg)
            glyph = FONT_5X7.get(ch, FONT_5X7[' '])
            for gy, line in enumerate(glyph):
                # gy=0 is top of glyph -> higher py
                py_base = y0 + (6 - gy) * 4
                for gx, bit in enumerate(line):
                    if bit == '1':
                        px_base = x0 + 2 + gx * 3
                        for sy in range(3):
                            for sx in range(2):
                                set_px(px_base + sx, py_base + sy, fg)

    img.pixels.foreach_set(pixels)
    img.pack()

    mat = bpy.data.materials.new("Mat_LCD_Screen")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.45
    set_bsdf_input(bsdf, "Roughness", 0.18)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_uv_quad(name, width, height, col, mat, parent=None, local_pos=(0, 0, 0)):
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new((hw, -hh, 0.0))
    v2 = bm.verts.new((hw, hh, 0.0))
    v3 = bm.verts.new((-hw, hh, 0.0))
    face = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    obj.location = local_pos
    return link_obj(obj, col)


# ---------------------------------------------------------------------------
# Organic Lettuce Seedling Builder
# ---------------------------------------------------------------------------

def add_lettuce_seedling(name, base_pos, scale, col, mat_leaf, mat_stem):
    root_x, root_y, root_z = base_pos
    # Short pale-green stem
    add_cylinder(
        f"{name}_Stem",
        0.0018 * scale,
        0.010 * scale,
        (root_x, root_y, root_z + 0.004 * scale),
        col,
        mat_stem,
        segments=8,
    )

    num_leaves = random.randint(5, 6)
    base_yaw = random.uniform(0, 2 * math.pi)
    bm = bmesh.new()
    for i in range(num_leaves):
        yaw = base_yaw + i * (2 * math.pi / num_leaves) + random.uniform(-0.22, 0.22)
        leaf_len = random.uniform(0.019, 0.028) * scale
        leaf_max_w = random.uniform(0.010, 0.015) * scale
        pitch = random.uniform(0.35, 0.72)  # radians above horizontal
        ruffle_phase = random.uniform(0, 2 * math.pi)

        segs_u = 6
        segs_v = 4
        grid = []
        cos_y, sin_y = math.cos(yaw), math.sin(yaw)
        for u_i in range(segs_u + 1):
            u = u_i / segs_u
            # Width profile: narrow at base, broad rounded spoon tip
            w = leaf_max_w * math.sin(math.pow(u, 0.72) * math.pi) * (0.28 + 0.72 * u)
            row = []
            for v_i in range(segs_v + 1):
                v = (v_i / segs_v) * 2.0 - 1.0  # -1..1
                # Local leaf coords: r outward, t across, z upward arch + ruffle
                r = u * leaf_len * math.cos(pitch) + 0.002 * scale
                t = v * w * 0.5
                arch = math.sin(u * math.pi * 0.85) * leaf_len * math.sin(pitch)
                cup = (v * v) * 0.0028 * scale * (0.3 + 0.7 * u)
                ruffle = math.sin(u * 10.0 + v * 3.0 + ruffle_phase) * 0.0014 * scale * abs(v) * u
                z_local = arch + cup + ruffle + 0.007 * scale
                wx = root_x + r * cos_y - t * sin_y
                wy = root_y + r * sin_y + t * cos_y
                wz = root_z + z_local
                row.append(bm.verts.new((wx, wy, wz)))
            grid.append(row)

        for u_i in range(segs_u):
            for v_i in range(segs_v):
                bm.faces.new((
                    grid[u_i][v_i],
                    grid[u_i + 1][v_i],
                    grid[u_i + 1][v_i + 1],
                    grid[u_i][v_i + 1],
                ))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name + "_Leaves_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name + "_Leaves", mesh)
    obj.data.materials.append(mat_leaf)
    for p in mesh.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("Solidify", type='SOLIDIFY')
    mod.thickness = 0.00055 * scale
    return link_obj(obj, col)


# ---------------------------------------------------------------------------
# Main Build
# ---------------------------------------------------------------------------

def build_scene():
    scene = reset_scene()

    col_env = get_or_create_collection("00_Environment")
    col_elec = get_or_create_collection("01_Electronics_Left")
    col_gh = get_or_create_collection("02_Greenhouse_Center")
    col_tray = get_or_create_collection("03_Hydroponic_Tray_Plants")
    col_res = get_or_create_collection("04_Nutrient_Reservoir_Right")
    col_cams = get_or_create_collection("05_Lights_Cameras")

    # Materials (rich contrast tuned for Cycles + AgX + WebGL GLB)
    mat_desk = make_wood_material("Mat_Workbench_Oak", (0.44, 0.28, 0.14, 1.0), (0.28, 0.17, 0.08, 1.0), 0.46)
    mat_pine = make_wood_material("Mat_Frame_Pine", (0.62, 0.43, 0.23, 1.0), (0.46, 0.30, 0.14, 1.0), 0.44)
    mat_slate = make_material("Mat_Slate_Base", (0.07, 0.085, 0.10, 1.0), roughness=0.40, specular=0.48)
    mat_black_matte = make_material("Mat_Black_Matte", (0.035, 0.04, 0.045, 1.0), roughness=0.52)
    mat_rubber = make_material("Mat_Rubber_HeatMat", (0.03, 0.032, 0.036, 1.0), roughness=0.76)
    mat_acrylic = make_material(
        "Mat_Clear_Acrylic",
        color=(0.93, 0.985, 0.995, 1.0),
        roughness=0.02,
        transmission=0.90,
        alpha=0.14,
        ior=1.49,
        specular=0.60,
    )
    mat_tank_glass = make_material(
        "Mat_Clear_Tank",
        color=(0.90, 0.98, 0.99, 1.0),
        roughness=0.03,
        transmission=0.88,
        alpha=0.22,
        ior=1.49,
    )
    mat_water = make_material(
        "Mat_Nutrient_Water",
        color=(0.14, 0.62, 0.58, 1.0),
        roughness=0.04,
        transmission=0.72,
        alpha=0.58,
        ior=1.333,
    )
    mat_silicone = make_material(
        "Mat_Silicone_Tube",
        color=(0.82, 0.93, 0.95, 1.0),
        roughness=0.22,
        transmission=0.35,
        alpha=0.78,
    )
    mat_alu = make_material("Mat_Aluminum", (0.74, 0.77, 0.80, 1.0), roughness=0.24, metallic=0.94)
    mat_brass = make_material("Mat_Brass", (0.82, 0.62, 0.22, 1.0), roughness=0.26, metallic=0.95)
    mat_copper = make_material("Mat_Copper", (0.78, 0.40, 0.18, 1.0), roughness=0.28, metallic=0.92)
    mat_uno_pcb = make_material("Mat_Arduino_Teal", (0.015, 0.36, 0.44, 1.0), roughness=0.34, coat=0.28)
    mat_blue_pcb = make_material("Mat_Blue_PCB", (0.03, 0.17, 0.52, 1.0), roughness=0.34, coat=0.28)
    mat_green_pcb = make_material("Mat_Green_PCB", (0.04, 0.30, 0.12, 1.0), roughness=0.36, coat=0.22)
    mat_relay_blue = make_material("Mat_Relay_SkyBlue", (0.06, 0.42, 0.84, 1.0), roughness=0.26)
    mat_term_green = make_material("Mat_Terminal_Green", (0.08, 0.56, 0.18, 1.0), roughness=0.38)
    mat_dark_green = make_material("Mat_Dark_Green_Hydro", (0.055, 0.19, 0.125, 1.0), roughness=0.40)
    mat_white_tray = make_material("Mat_White_Tray", (0.86, 0.88, 0.87, 1.0), roughness=0.32)
    mat_white_plastic = make_material("Mat_White_Plastic", (0.90, 0.91, 0.90, 1.0), roughness=0.34)
    mat_rockwool = make_rockwool_material()
    mat_vermiculite = make_material("Mat_Vermiculite", (0.64, 0.46, 0.16, 1.0), roughness=0.48, metallic=0.30)
    mat_leaf = make_material("Mat_Lettuce_Leaf", (0.12, 0.52, 0.10, 1.0), roughness=0.36, subsurface=0.22)
    mat_stem = make_material("Mat_Lettuce_Stem", (0.34, 0.64, 0.22, 1.0), roughness=0.40, subsurface=0.18)
    mat_led_strip = make_material(
        "Mat_Grow_LED",
        color=(1.0, 0.92, 0.96, 1.0),
        roughness=0.15,
        emission_color=(1.0, 0.86, 0.92, 1.0),
        emission_strength=6.0,
    )
    mat_servo_blue = make_material("Mat_Servo_SG90", (0.08, 0.36, 0.78, 1.0), roughness=0.25, alpha=0.88)
    mat_led_red = make_material("Mat_LED_Red", (0.9, 0.12, 0.1, 1.0), emission_color=(1.0, 0.15, 0.1, 1.0), emission_strength=3.5)
    mat_led_green = make_material("Mat_LED_Green", (0.1, 0.85, 0.22, 1.0), emission_color=(0.15, 1.0, 0.25, 1.0), emission_strength=3.0)
    mat_wire_red = make_material("Mat_Wire_Red", (0.78, 0.11, 0.10, 1.0), roughness=0.45)
    mat_wire_blk = make_material("Mat_Wire_Blk", (0.06, 0.06, 0.07, 1.0), roughness=0.50)
    mat_wire_yel = make_material("Mat_Wire_Yel", (0.92, 0.72, 0.08, 1.0), roughness=0.45)
    mat_wire_blu = make_material("Mat_Wire_Blu", (0.10, 0.35, 0.82, 1.0), roughness=0.45)
    mat_wire_grn = make_material("Mat_Wire_Grn", (0.12, 0.64, 0.26, 1.0), roughness=0.45)
    mat_bottle_clear = make_material("Mat_Bottle", (0.86, 0.92, 0.96, 1.0), roughness=0.14, transmission=0.65, alpha=0.42)
    mat_label_a = make_material("Mat_PartA_Blue", (0.10, 0.42, 0.84, 1.0), roughness=0.35)
    mat_label_b = make_material("Mat_PartB_Green", (0.12, 0.62, 0.28, 1.0), roughness=0.35)
    mat_lcd_screen = create_lcd_material()

    # ------------------------------------------------------------------
    # 0. Wooden Workbench Tabletop (Z top = 0.0)
    # ------------------------------------------------------------------
    add_box("Workbench_Top", (0.92, 0.44, 0.024), (0.01, 0.0, -0.012), col_env, mat_desk, bevel=0.003)

    # ------------------------------------------------------------------
    # 1. Zone Left: Isolated Electronics Control Deck
    # ------------------------------------------------------------------
    bp_x, bp_y = -0.268, 0.0
    add_box("Elec_Baseplate", (0.160, 0.240, 0.008), (bp_x, bp_y, 0.008), col_elec, mat_slate, bevel=0.0018)
    for fx in (-0.068, 0.068):
        for fy in (-0.108, 0.108):
            add_cylinder("Elec_Foot", 0.006, 0.004, (bp_x + fx, bp_y + fy, 0.002), col_elec, mat_black_matte, segments=16)

    # Arduino Uno R3
    uno_x, uno_y, uno_z = -0.280, -0.022, 0.0168
    add_box("Arduino_Uno_PCB", (0.0686, 0.0534, 0.0016), (uno_x, uno_y, uno_z), col_elec, mat_uno_pcb, bevel=0.0005)
    for sx in (-0.028, 0.028):
        for sy in (-0.021, 0.021):
            add_cylinder("Uno_Standoff", 0.0022, 0.004, (uno_x + sx, uno_y + sy, 0.014), col_elec, mat_brass, segments=8)
    # USB-B & DC jack
    add_box("Uno_USB_B", (0.016, 0.012, 0.011), (uno_x - 0.028, uno_y + 0.011, uno_z + 0.0063), col_elec, mat_alu, bevel=0.0006)
    add_box("Uno_DC_Jack", (0.014, 0.009, 0.011), (uno_x - 0.027, uno_y - 0.018, uno_z + 0.0063), col_elec, mat_black_matte, bevel=0.0005)
    # Pin headers
    add_box("Uno_Hdr_Top", (0.045, 0.0026, 0.0085), (uno_x + 0.008, uno_y + 0.024, uno_z + 0.005), col_elec, mat_black_matte)
    add_box("Uno_Hdr_Bot", (0.040, 0.0026, 0.0085), (uno_x + 0.010, uno_y - 0.024, uno_z + 0.005), col_elec, mat_black_matte)
    # ATmega328P DIP & Reset button & Crystal
    add_box("Uno_ATmega328P", (0.035, 0.0075, 0.0038), (uno_x + 0.008, uno_y - 0.008, uno_z + 0.0026), col_elec, mat_black_matte)
    add_cylinder("Uno_Crystal", 0.0022, 0.0035, (uno_x - 0.006, uno_y + 0.005, uno_z + 0.0025), col_elec, mat_alu, segments=12)
    add_box("Uno_Reset_Btn", (0.0055, 0.0055, 0.003), (uno_x - 0.028, uno_y + 0.021, uno_z + 0.0022), col_elec, mat_wire_red)
    add_box("Uno_PWR_LED", (0.0022, 0.0014, 0.0012), (uno_x + 0.022, uno_y + 0.014, uno_z + 0.0014), col_elec, mat_led_green)

    # 4-Channel 5V Relay Module
    rel_x, rel_y, rel_z = -0.278, 0.056, 0.0168
    add_box("Relay4_PCB", (0.075, 0.055, 0.0016), (rel_x, rel_y, rel_z), col_elec, mat_blue_pcb, bevel=0.0005)
    for sx in (-0.032, 0.032):
        for sy in (-0.022, 0.022):
            add_cylinder("Relay_Standoff", 0.0022, 0.004, (rel_x + sx, rel_y + sy, 0.014), col_elec, mat_brass, segments=8)
    for i in range(4):
        rx = rel_x - 0.026 + i * 0.0173
        add_box(f"Relay_Cube_{i+1}", (0.015, 0.019, 0.015), (rx, rel_y + 0.005, rel_z + 0.0083), col_elec, mat_relay_blue, bevel=0.0008)
        add_box(f"Relay_Term_{i+1}", (0.0145, 0.008, 0.010), (rx, rel_y + 0.021, rel_z + 0.0058), col_elec, mat_term_green, bevel=0.0004)
        add_box(f"Relay_Opto_{i+1}", (0.005, 0.004, 0.0024), (rx, rel_y - 0.012, rel_z + 0.002), col_elec, mat_black_matte)
        add_box(f"Relay_LED_{i+1}", (0.002, 0.0014, 0.0012), (rx, rel_y - 0.019, rel_z + 0.0014), col_elec, mat_led_red if i == 3 else mat_led_green)

    # LM2596 Buck Converter (5.0V rail)
    lm_x, lm_y, lm_z = -0.212, 0.056, 0.0168
    add_box("LM2596_PCB", (0.022, 0.044, 0.0016), (lm_x, lm_y, lm_z), col_elec, mat_blue_pcb, bevel=0.0004)
    add_cylinder("LM2596_Inductor", 0.006, 0.007, (lm_x, lm_y + 0.002, lm_z + 0.0043), col_elec, mat_black_matte, segments=16)
    add_cylinder("LM2596_Cap1", 0.0042, 0.010, (lm_x - 0.005, lm_y - 0.014, lm_z + 0.0058), col_elec, mat_alu, segments=16)
    add_cylinder("LM2596_Cap2", 0.0042, 0.010, (lm_x + 0.005, lm_y + 0.014, lm_z + 0.0058), col_elec, mat_alu, segments=16)
    add_box("LM2596_Pot", (0.009, 0.005, 0.010), (lm_x + 0.005, lm_y - 0.004, lm_z + 0.0058), col_elec, mat_relay_blue)
    add_cylinder("LM2596_Screw", 0.0014, 0.002, (lm_x + 0.005, lm_y - 0.004, lm_z + 0.0112), col_elec, mat_brass, segments=12)

    # Decoupling Caps strip on small mini breadboard area (right of Uno)
    add_box("Mini_Breadboard", (0.036, 0.052, 0.0085), (-0.214, -0.022, 0.01625), col_elec, mat_white_plastic, bevel=0.0008)
    add_cylinder("Cap_470uF_1", 0.004, 0.011, (-0.205, -0.006, 0.026), col_elec, mat_black_matte, segments=16)
    add_cylinder("Cap_470uF_2", 0.004, 0.011, (-0.205, -0.018, 0.026), col_elec, mat_black_matte, segments=16)

    # Angled LCD 1602 I2C Bezel + Stage Button at front edge (clear of bottom row)
    lcd_pivot = bpy.data.objects.new("LCD_Bezel_Root", None)
    lcd_pivot.location = (-0.268, -0.090, 0.036)
    lcd_pivot.rotation_euler = (math.radians(56.0), 0.0, 0.0)  # tilted back to face viewer (-Y/+Z)
    link_obj(lcd_pivot, col_elec)

    add_box("LCD_Stand_Base", (0.128, 0.028, 0.022), (-0.268, -0.072, 0.023), col_elec, mat_slate, bevel=0.002)
    bezel = add_box("LCD_Bezel_Body", (0.128, 0.052, 0.010), (0, 0, 0), col_elec, mat_black_matte, bevel=0.0018)
    bezel.parent = lcd_pivot
    pcb = add_box("LCD_1602_PCB", (0.082, 0.036, 0.002), (-0.014, 0.0, 0.0055), col_elec, mat_green_pcb)
    pcb.parent = lcd_pivot
    frame = add_box("LCD_1602_Frame", (0.072, 0.025, 0.006), (-0.014, 0.0, 0.0085), col_elec, mat_black_matte, bevel=0.0008)
    frame.parent = lcd_pivot
    create_uv_quad("LCD_1602_Screen", 0.064, 0.016, col_elec, mat_lcd_screen, parent=lcd_pivot, local_pos=(-0.014, 0.0, 0.0117))

    # G1/G2 Stage tactile button beside LCD
    btn_base = add_box("Stage_Btn_Base", (0.018, 0.018, 0.004), (0.043, 0.0, 0.006), col_elec, mat_slate, bevel=0.0005)
    btn_base.parent = lcd_pivot
    btn_cap = add_cylinder("Stage_Btn_Cap", 0.0065, 0.006, (0.043, 0.0, 0.010), col_elec, mat_wire_grn, segments=20)
    btn_cap.parent = lcd_pivot

    # 12V Power Adapter Brick on workbench left of deck
    add_box("PSU_12V_Brick", (0.044, 0.098, 0.032), (-0.378, 0.048, 0.016), col_elec, mat_black_matte, bevel=0.0025)
    add_box("PSU_12V_LED", (0.003, 0.003, 0.002), (-0.378, 0.088, 0.0325), col_elec, mat_led_green)
    # Power cable from PSU to deck
    add_tube(
        "Cable_PSU_12V",
        [(-0.356, 0.062, 0.012), (-0.335, 0.072, 0.018), (-0.305, 0.082, 0.022), (-0.232, 0.080, 0.024)],
        0.0022,
        col_elec,
        mat_wire_blk,
    )

    # Color-coded Jumper Wire Harness from Electronics Deck -> Greenhouse Left Grommet
    harness_specs = [
        ("Wire_5V_Red",   [(-0.206, 0.034, 0.020), (-0.190, 0.022, 0.024), (-0.168, 0.018, 0.032), (-0.148, 0.020, 0.042)], mat_wire_red),
        ("Wire_GND_Blk",  [(-0.212, 0.034, 0.020), (-0.192, 0.026, 0.022), (-0.168, 0.024, 0.030), (-0.148, 0.026, 0.042)], mat_wire_blk),
        ("Wire_Sig_Yel",  [(-0.246, -0.002, 0.022), (-0.196, 0.004, 0.026), (-0.168, 0.010, 0.034), (-0.148, 0.014, 0.042)], mat_wire_yel),
        ("Wire_UART_Blu", [(-0.246, -0.010, 0.022), (-0.196, -0.004, 0.025), (-0.168, 0.004, 0.033), (-0.148, 0.008, 0.042)], mat_wire_blu),
        ("Wire_LED_Grn",  [(-0.246, 0.036, 0.022), (-0.194, 0.032, 0.027), (-0.168, 0.030, 0.036), (-0.148, 0.032, 0.042)], mat_wire_grn),
    ]
    for wname, pts, wmat in harness_specs:
        add_tube(wname, pts, 0.0014, col_elec, wmat)

    # ------------------------------------------------------------------
    # 2. Zone Center: Mini Mica Hydroponic Greenhouse (300 x 240 x 245 mm)
    # ------------------------------------------------------------------
    gh_w, gh_d = 0.300, 0.240
    z_base_top = 0.016
    z_front = 0.205
    z_back = 0.245
    post_t = 0.012
    panel_t = 0.004

    # Timber Base Platform
    add_box("GH_Timber_Base", (0.312, 0.252, z_base_top), (0.0, 0.0, z_base_top / 2), col_gh, mat_pine, bevel=0.002)

    # 4 Corner Posts
    px_o = gh_w / 2 - post_t / 2   # 0.144
    py_o = gh_d / 2 - post_t / 2   # 0.114
    add_box("GH_Post_FL", (post_t, post_t, z_front - z_base_top), (-px_o, -py_o, (z_front + z_base_top) / 2), col_gh, mat_pine, bevel=0.0012)
    add_box("GH_Post_FR", (post_t, post_t, z_front - z_base_top), ( px_o, -py_o, (z_front + z_base_top) / 2), col_gh, mat_pine, bevel=0.0012)
    add_box("GH_Post_BL", (post_t, post_t, z_back - z_base_top),  (-px_o,  py_o, (z_back + z_base_top) / 2),  col_gh, mat_pine, bevel=0.0012)
    add_box("GH_Post_BR", (post_t, post_t, z_back - z_base_top),  ( px_o,  py_o, (z_back + z_base_top) / 2),  col_gh, mat_pine, bevel=0.0012)

    # Top Horizontal Perimeter Rails (Front & Back)
    add_box("GH_Rail_Front", (gh_w - 2 * post_t, post_t, post_t), (0.0, -py_o, z_front - post_t / 2), col_gh, mat_pine, bevel=0.001)
    add_box("GH_Rail_Back",  (gh_w - 2 * post_t, post_t, post_t), (0.0,  py_o, z_back - post_t / 2),  col_gh, mat_pine, bevel=0.001)

    # Top Sloped Side Rails
    roof_slope_rad = math.atan2(z_back - z_front, 2 * py_o)
    side_len = math.hypot(2 * py_o, z_back - z_front)
    side_z_mid = (z_front + z_back) / 2 - post_t / 2
    add_box("GH_Rail_Left",  (post_t, side_len, post_t), (-px_o, 0.0, side_z_mid), col_gh, mat_pine, rotation=(roof_slope_rad, 0.0, 0.0), bevel=0.001)
    add_box("GH_Rail_Right", (post_t, side_len, post_t), ( px_o, 0.0, side_z_mid), col_gh, mat_pine, rotation=(roof_slope_rad, 0.0, 0.0), bevel=0.001)

    # Clear Acrylic Side Panels (Front, Back, Left, Right)
    inner_w = gh_w - 2 * post_t
    inner_d = gh_d - 2 * post_t
    add_box("GH_Acrylic_Front", (inner_w, panel_t, z_front - z_base_top - post_t), (0.0, -py_o, (z_front - post_t + z_base_top) / 2), col_gh, mat_acrylic)
    add_box("GH_Acrylic_Back",  (inner_w, panel_t, z_back - z_base_top - post_t),  (0.0,  py_o, (z_back - post_t + z_base_top) / 2),  col_gh, mat_acrylic)
    side_h_avg = ((z_front + z_back) / 2) - z_base_top - post_t
    add_box("GH_Acrylic_Left",  (panel_t, inner_d, side_h_avg), (-px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic)
    add_box("GH_Acrylic_Right", (panel_t, inner_d, side_h_avg), ( px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic)

    # Rubber Grommets for Wires (Left) & Tubes (Right)
    add_cylinder("Grommet_Wires_L", 0.0085, 0.009, (-px_o, 0.020, 0.042), col_gh, mat_black_matte, rotation=(0.0, math.pi / 2, 0.0))
    add_cylinder("Grommet_Tube_R1", 0.0075, 0.009, ( px_o, -0.032, 0.046), col_gh, mat_black_matte, rotation=(0.0, math.pi / 2, 0.0))
    add_cylinder("Grommet_Tube_R2", 0.0075, 0.009, ( px_o,  0.018, 0.046), col_gh, mat_black_matte, rotation=(0.0, math.pi / 2, 0.0))

    # Hinged Roof Vent Lid (propped open upward by 28 deg from horizontal slope -> -18 deg around X)
    hinge_pos = Vector((0.0, py_o, z_back))
    open_rot_x = -math.radians(18.0)  # tilts front edge cleanly UPWARD
    roof_pivot = bpy.data.objects.new("GH_Roof_Pivot", None)
    roof_pivot.location = hinge_pos
    roof_pivot.rotation_euler = (open_rot_x, 0.0, 0.0)
    link_obj(roof_pivot, col_gh)

    roof_d = gh_d
    rf_w = gh_w - 0.004
    rf_t = 0.008
    # Build frame centered at local (0, -roof_d/2, rf_t/2)
    r_glass = add_box("GH_Roof_Acrylic", (rf_w - 0.022, roof_d - 0.022, 0.004), (0, -roof_d / 2, rf_t / 2), col_gh, mat_acrylic)
    r_glass.parent = roof_pivot
    for rname, rsize, rloc in [
        ("GH_Roof_Frame_B", (rf_w, 0.012, rf_t), (0, -0.006, rf_t / 2)),
        ("GH_Roof_Frame_F", (rf_w, 0.012, rf_t), (0, -roof_d + 0.006, rf_t / 2)),
        ("GH_Roof_Frame_L", (0.012, roof_d - 0.024, rf_t), (-rf_w / 2 + 0.006, -roof_d / 2, rf_t / 2)),
        ("GH_Roof_Frame_R", (0.012, roof_d - 0.024, rf_t), ( rf_w / 2 - 0.006, -roof_d / 2, rf_t / 2)),
    ]:
        part = add_box(rname, rsize, rloc, col_gh, mat_pine, bevel=0.001)
        part.parent = roof_pivot
    # Metal hinges along back edge
    for hx in (-0.095, 0.095):
        add_cylinder("GH_Hinge", 0.0038, 0.024, (hx, py_o, z_back), col_gh, mat_alu, rotation=(0.0, math.pi / 2, 0.0), segments=14)

    # Servo SG90 + mathematically exact pushrod linkage to opened roof frame
    srv_pos = Vector((0.128, -0.068, 0.178))
    add_box("Servo_SG90_Body", (0.012, 0.023, 0.022), srv_pos, col_gh, mat_servo_blue, bevel=0.0008)
    add_box("Servo_SG90_Flange", (0.012, 0.032, 0.0025), srv_pos + Vector((0.0, 0.0, 0.004)), col_gh, mat_servo_blue)
    horn_tip = srv_pos + Vector((-0.011, -0.014, 0.012))
    add_rod_between("Servo_Horn", srv_pos + Vector((-0.008, 0.0, 0.007)), horn_tip, 0.0022, col_gh, mat_white_plastic)
    # Transform roof attachment point from local roof frame into world space
    roof_attach_local = Vector((0.118, -0.182, 0.0))
    roof_attach_world = hinge_pos + (Matrix.Rotation(open_rot_x, 4, 'X') @ roof_attach_local)
    add_box("Roof_Link_Tab", (0.008, 0.012, 0.008), roof_attach_world + Vector((0.0, 0.0, -0.003)), col_gh, mat_alu)
    add_rod_between("Servo_Pushrod", horn_tip, roof_attach_world + Vector((0.0, 0.0, -0.004)), 0.0012, col_gh, mat_alu)

    # Exhaust Fan 12V (50x50x15mm) on upper back-right panel
    fan_x, fan_y, fan_z = 0.088, py_o - 0.004, 0.182
    add_box("Exhaust_Fan_Frame", (0.050, 0.014, 0.050), (fan_x, fan_y, fan_z), col_gh, mat_black_matte, bevel=0.002)
    add_cylinder("Exhaust_Fan_Hub", 0.009, 0.016, (fan_x, fan_y, fan_z), col_gh, mat_slate, rotation=(math.pi / 2, 0.0, 0.0), segments=20)
    for b_i in range(7):
        ang = b_i * (2 * math.pi / 7)
        bx = fan_x + math.cos(ang) * 0.015
        bz = fan_z + math.sin(ang) * 0.015
        add_box(f"Fan_Blade_{b_i+1}", (0.016, 0.0025, 0.008), (bx, fan_y, bz), col_gh, mat_slate, rotation=(0.45, -ang, 0.0))

    # Overhead Full-Spectrum Grow LED Bar (Z = 0.182) suspended from side rails
    led_z = 0.182
    add_box("GrowLED_Heatsink", (0.228, 0.026, 0.013), (0.0, 0.0, led_z), col_gh, mat_alu, bevel=0.0015)
    add_box("GrowLED_Strip", (0.214, 0.018, 0.003), (0.0, 0.0, led_z - 0.0072), col_gh, mat_led_strip)
    # Crossbar & hangers connecting LED bar physically to greenhouse frame
    add_rod_between("GrowLED_Crossbar", (-px_o + 0.004, 0.0, side_z_mid), (px_o - 0.004, 0.0, side_z_mid), 0.0025, col_gh, mat_alu)
    add_rod_between("GrowLED_Hanger_L", (-0.088, 0.0, led_z + 0.006), (-0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu)
    add_rod_between("GrowLED_Hanger_R", ( 0.088, 0.0, led_z + 0.006), ( 0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu)

    # DHT22 Sensor on inner back-left post
    add_box("DHT22_Body", (0.016, 0.008, 0.025), (-0.128, 0.098, 0.135), col_gh, mat_white_plastic, bevel=0.001)
    add_box("DHT22_Grill", (0.012, 0.002, 0.014), (-0.128, 0.0935, 0.137), col_gh, mat_slate)

    # ESP32-CAM (AI-Thinker) mounted front-left angled downward toward seedlings
    cam_root = bpy.data.objects.new("ESP32_CAM_Root", None)
    cam_root.location = (-0.112, -0.078, 0.168)
    cam_root.rotation_euler = Euler((math.radians(-42.0), math.radians(-18.0), math.radians(32.0)), 'XYZ')
    link_obj(cam_root, col_gh)
    add_rod_between("ESP32_Bracket_Arm", (-px_o + 0.004, -py_o + 0.008, 0.178), (-0.112, -0.078, 0.168), 0.0025, col_gh, mat_black_matte)
    c_pcb = add_box("ESP32_CAM_PCB", (0.027, 0.040, 0.002), (0, 0, 0), col_gh, mat_black_matte)
    c_pcb.parent = cam_root
    c_rf = add_box("ESP32_CAM_Shield", (0.018, 0.018, 0.003), (0, 0.008, 0.0025), col_gh, mat_alu, bevel=0.0004)
    c_rf.parent = cam_root
    c_lens = add_cylinder("ESP32_OV2640_Lens", 0.0045, 0.008, (0, -0.008, -0.004), col_gh, mat_black_matte, segments=20)
    c_lens.parent = cam_root
    c_flash = add_box("ESP32_Flash_LED", (0.0038, 0.0038, 0.0018), (0.008, -0.014, -0.0018), col_gh, mat_white_plastic)
    c_flash.parent = cam_root

    # ------------------------------------------------------------------
    # 3. Inside Greenhouse: Heat Mat + 2-Layer Ebb & Flow Tray + 12 Seedlings
    # ------------------------------------------------------------------
    add_box("Seedling_Heat_Mat", (0.254, 0.188, 0.004), (0.0, 0.0, 0.018), col_tray, mat_rubber, bevel=0.001)

    # Bottom Flood/Catch Tray (dark green, hollow)
    add_hollow_tray("Catch_Tray", (0.262, 0.196, 0.036), 0.0035, 0.0035, 0.020, (0.0, 0.0), col_tray, mat_dark_green)
    # Translucent nutrient water film inside catch tray
    add_box("Catch_Tray_Water", (0.253, 0.187, 0.011), (0.0, 0.0, 0.029), col_tray, mat_water)
    # Right bulkhead fittings for Ebb & Flow tubes
    add_cylinder("Tray_Bulkhead_In", 0.0065, 0.016, (0.132, -0.032, 0.042), col_tray, mat_brass, rotation=(0.0, math.pi / 2, 0.0))
    add_cylinder("Tray_Bulkhead_Out", 0.0065, 0.016, (0.132,  0.018, 0.042), col_tray, mat_brass, rotation=(0.0, math.pi / 2, 0.0))

    # Top Slotted Hydroponic Tray (light grey/white)
    add_hollow_tray("Top_Slotted_Tray", (0.246, 0.180, 0.020), 0.003, 0.0035, 0.046, (0.0, 0.0), col_tray, mat_white_tray)

    # 12 Rockwool Cubes (4 x 3 grid) + Vermiculite flakes + Lettuce seedlings
    xs = [-0.084, -0.028, 0.028, 0.084]
    ys = [-0.052, 0.0, 0.052]
    idx = 0
    for iy, cy in enumerate(ys):
        for ix, cx in enumerate(xs):
            idx += 1
            cube_z = 0.0495 + 0.015
            add_box(f"Rockwool_Cube_{idx:02d}", (0.038, 0.038, 0.030), (cx, cy, cube_z), col_tray, mat_rockwool, bevel=0.0022)
            # Sprinkled Vermiculite granules around top center
            for g in range(7):
                gx = cx + random.uniform(-0.011, 0.011)
                gy = cy + random.uniform(-0.011, 0.011)
                add_box(
                    f"Verm_{idx:02d}_{g}",
                    (random.uniform(0.003, 0.005), random.uniform(0.003, 0.005), 0.0018),
                    (gx, gy, 0.0802),
                    col_tray,
                    mat_vermiculite,
                    rotation=(random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, math.pi)),
                )
            add_lettuce_seedling(
                f"Seedling_{idx:02d}",
                (cx, cy, 0.080),
                scale=random.uniform(0.88, 1.18),
                col=col_tray,
                mat_leaf=mat_leaf,
                mat_stem=mat_stem,
            )

    # ------------------------------------------------------------------
    # 4. Zone Right: Separated Nutrient Reservoir, Pump, TDS, Part A/B
    # ------------------------------------------------------------------
    tk_x, tk_y = 0.258, -0.022
    tk_w, tk_d, tk_h = 0.125, 0.145, 0.142
    add_hollow_tray("Nutrient_Tank", (tk_w, tk_d, tk_h), 0.004, 0.004, 0.0, (tk_x, tk_y), col_res, mat_tank_glass)
    # Nutrient solution (~70% full)
    add_box("Nutrient_Liquid", (tk_w - 0.010, tk_d - 0.010, 0.098), (tk_x, tk_y, 0.053), col_res, mat_water)
    # Dark-green removable lid
    add_box("Nutrient_Tank_Lid", (tk_w + 0.008, tk_d + 0.008, 0.010), (tk_x, tk_y, tk_h + 0.005), col_res, mat_dark_green, bevel=0.002)

    # Submersible 12V Mini Pump inside tank
    pump_pos = (tk_x - 0.022, tk_y - 0.012, 0.023)
    add_box("Pump_12V_Body", (0.044, 0.034, 0.038), pump_pos, col_res, mat_black_matte, bevel=0.0025)
    add_cylinder("Pump_Nozzle_Top", 0.0055, 0.014, (pump_pos[0], pump_pos[1], pump_pos[2] + 0.025), col_res, mat_black_matte)

    # TDS Sensor Probe submerged through lid + Gravity TDS Board on back rim + wire
    tds_x, tds_y = tk_x + 0.026, tk_y + 0.036
    add_cylinder("TDS_Probe_Body", 0.0055, 0.100, (tds_x, tds_y, 0.114), col_res, mat_black_matte, segments=20)
    add_cylinder("TDS_Probe_Band", 0.0062, 0.010, (tds_x, tds_y, 0.160), col_res, mat_wire_yel, segments=20)
    add_cylinder("TDS_Tip_1", 0.0012, 0.018, (tds_x - 0.0022, tds_y, 0.056), col_res, mat_alu, segments=12)
    add_cylinder("TDS_Tip_2", 0.0012, 0.018, (tds_x + 0.0022, tds_y, 0.056), col_res, mat_alu, segments=12)
    add_box("TDS_Board_PCB", (0.042, 0.032, 0.002), (tds_x, tk_y + tk_d / 2 + 0.006, 0.122), col_res, mat_blue_pcb, rotation=(math.pi / 2, 0.0, 0.0))
    add_tube(
        "Wire_TDS_Probe",
        [(tds_x, tds_y, 0.165), (tds_x, tds_y + 0.018, 0.178), (tds_x, tk_y + tk_d / 2 + 0.010, 0.156), (tds_x, tk_y + tk_d / 2 + 0.006, 0.136)],
        0.0016,
        col_res,
        mat_wire_blk,
    )

    # Ebb & Flow Silicone Tubes: straight vertical exit from tank lid grommets -> clean arch -> tray bulkhead
    add_tube(
        "Tube_EbbFlow_Supply",
        [
            (pump_pos[0], pump_pos[1], 0.048),
            (pump_pos[0], pump_pos[1], 0.148),
            (pump_pos[0], pump_pos[1], 0.176),
            (0.220, -0.032, 0.184),
            (0.182, -0.032, 0.140),
            (0.172, -0.032, 0.072),
            (0.158, -0.032, 0.044),
            (0.132, -0.032, 0.042),
        ],
        0.0040,
        col_res,
        mat_silicone,
        resolution=16,
    )
    add_tube(
        "Tube_EbbFlow_Drain",
        [
            (tk_x - 0.002, 0.018, 0.088),
            (tk_x - 0.002, 0.018, 0.148),
            (tk_x - 0.002, 0.018, 0.176),
            (0.226, 0.018, 0.184),
            (0.186, 0.018, 0.140),
            (0.174, 0.018, 0.072),
            (0.158, 0.018, 0.044),
            (0.132, 0.018, 0.042),
        ],
        0.0040,
        col_res,
        mat_silicone,
        resolution=16,
    )
    # Lid grommets
    add_cylinder("Lid_Grommet_Supply", 0.008, 0.014, (pump_pos[0], pump_pos[1], tk_h + 0.007), col_res, mat_black_matte)
    add_cylinder("Lid_Grommet_Drain", 0.008, 0.014, (tk_x - 0.002, 0.018, tk_h + 0.007), col_res, mat_black_matte)
    add_cylinder("Lid_Grommet_TDS", 0.0085, 0.014, (tds_x, tds_y, tk_h + 0.007), col_res, mat_black_matte)

    # Part A & Part B Mini Bottles visibly beside the reservoir (right edge)
    for bname, by, cap_mat in [
        ("Bottle_Part_A", -0.028, mat_label_a),
        ("Bottle_Part_B",  0.026, mat_label_b),
    ]:
        bx = 0.365
        add_cylinder(bname, 0.019, 0.068, (bx, by, 0.034), col_res, mat_bottle_clear, segments=24)
        add_cylinder(f"{bname}_Liquid", 0.017, 0.048, (bx, by, 0.026), col_res, cap_mat, segments=20)
        add_cylinder(f"{bname}_Band", 0.0194, 0.026, (bx, by, 0.038), col_res, cap_mat, segments=24)
        add_cylinder(f"{bname}_Neck", 0.010, 0.012, (bx, by, 0.072), col_res, mat_white_plastic, segments=18)
        add_cylinder(f"{bname}_Cap", 0.012, 0.014, (bx, by, 0.080), col_res, cap_mat, segments=18)

    # ------------------------------------------------------------------
    # 5. World, Studio Lights & Cameras (no enclosing wall box -> clean 360 GLB)
    # ------------------------------------------------------------------
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs[0].default_value = (0.94, 0.95, 0.94, 1.0)
        bg_node.inputs[1].default_value = 0.36

    def add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type='AREA')
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return link_obj(lobj, col_cams)

    target_center = (0.01, 0.0, 0.115)
    add_area_light("Key_Light", (-0.65, -0.78, 0.88), target_center, 58.0, 0.55, (1.0, 0.96, 0.90))
    add_area_light("Fill_Light", (0.82, -0.55, 0.52), target_center, 16.0, 0.75, (0.88, 0.94, 1.0))
    add_area_light("Rim_Light", (0.08, 0.88, 0.74), target_center, 34.0, 0.55, (0.96, 1.0, 0.96))
    # Canopy grow light pool inside greenhouse
    add_area_light("Grow_LED_Pool", (0.0, 0.0, 0.172), (0.0, 0.0, 0.075), 4.2, 0.18, (1.0, 0.88, 0.94))

    def add_cam(name, loc, target, lens=44.0):
        cdata = bpy.data.cameras.new(name)
        cdata.lens = lens
        cdata.clip_start = 0.01
        cdata.clip_end = 20.0
        cobj = bpy.data.objects.new(name, cdata)
        cobj.location = loc
        direction = Vector(target) - Vector(loc)
        cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return link_obj(cobj, col_cams)

    cam_hero = add_cam("Cam_Hero", (0.54, -1.04, 0.48), (0.01, 0.0, 0.125), lens=44.0)
    add_cam("Cam_Front", (0.01, -1.16, 0.25), (0.01, 0.0, 0.125), lens=44.0)
    add_cam("Cam_TopIso", (-0.48, -0.78, 0.74), (0.01, 0.0, 0.100), lens=42.0)
    scene.camera = cam_hero

    # Ensure generated LCD texture is packed into .blend
    bpy.ops.file.pack_all()
    return scene


build_scene()
