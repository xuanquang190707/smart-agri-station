"""Builds the clean, ZERO-WIRE, 26-component modular 3D assembly of:
Tram Uom Mam Thuy Canh Tu Dong (Ebb & Flow + TDS + Arduino Uno R3 + ESP32-CAM)

Outputs (all inside cad/):
  - station_modular.blend            (26 named joined components + 60-frame explode animation)
  - station_modular.glb              (modular GLB with embedded explode animation)
  - station_modular_exploded.glb     (static exploded GLB for instant CAD Viewport preview)
  - interactive_3d_viewer.html       (100% offline WebGL explorer: orbit/zoom/move/explode/hide)
  - renders/exploded_view.png        (Cycles studio exploded-view render)
"""

import os
import json
import math
import base64
import struct
import random
import tempfile
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

random.seed(42)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(SCRIPT_DIR, "viewer_template.html")
OUT_BLEND = os.path.join(SCRIPT_DIR, "station_modular.blend")
OUT_GLB = os.path.join(SCRIPT_DIR, "station_modular.glb")
OUT_GLB_EXP = os.path.join(SCRIPT_DIR, "station_modular_exploded.glb")
OUT_HTML = os.path.join(SCRIPT_DIR, "interactive_3d_viewer.html")
OUT_PNG = os.path.join(SCRIPT_DIR, "renders", "exploded_view.png")
os.makedirs(os.path.join(SCRIPT_DIR, "renders"), exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    return scene


def get_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def set_bsdf(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


# Also store flat RGBA fallback colors for clean WebGL export (including procedural mats)
MAT_COLORS = {}


def make_mat(name, color, roughness=0.45, metallic=0.0, transmission=0.0, alpha=1.0,
             ior=1.45, subsurface=0.0, emission=None, emission_strength=0.0,
             specular=0.5, coat=0.0, webgl_color=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    set_bsdf(bsdf, "Base Color", color)
    set_bsdf(bsdf, "Roughness", roughness)
    set_bsdf(bsdf, "Metallic", metallic)
    set_bsdf(bsdf, "IOR", ior)
    set_bsdf(bsdf, "Specular IOR Level", specular)
    set_bsdf(bsdf, "Coat Weight", coat)
    if transmission > 0.0:
        set_bsdf(bsdf, "Transmission Weight", transmission)
    if alpha < 1.0:
        set_bsdf(bsdf, "Alpha", alpha)
        if hasattr(mat, "blend_method"):
            mat.blend_method = 'BLEND'
    if subsurface > 0.0:
        set_bsdf(bsdf, "Subsurface Weight", subsurface)
        set_bsdf(bsdf, "Subsurface Scale", 0.004)
    if emission is not None and emission_strength > 0.0:
        set_bsdf(bsdf, "Emission Color", emission)
        set_bsdf(bsdf, "Emission Strength", emission_strength)
    wc = webgl_color if webgl_color is not None else (color[0], color[1], color[2], alpha)
    MAT_COLORS[name] = wc
    return mat


def make_wood_mat(name, base_col, dark_col, roughness=0.48):
    mat = make_mat(name, base_col, roughness=roughness, specular=0.38, webgl_color=base_col)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (12.0, 2.2, 12.0)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Distortion"].default_value = 1.4
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25
    cr.color_ramp.elements[0].color = dark_col
    cr.color_ramp.elements[1].position = 0.78
    cr.color_ramp.elements[1].color = base_col
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def make_rockwool_mat():
    mat = make_mat("Mat_Rockwool", (0.64, 0.50, 0.25, 1.0), roughness=0.92, specular=0.15)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 260.0
    nz.inputs["Detail"].default_value = 8.0
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.25
    cr.color_ramp.elements[0].color = (0.48, 0.36, 0.16, 1.0)
    cr.color_ramp.elements[1].position = 0.80
    cr.color_ramp.elements[1].color = (0.72, 0.57, 0.29, 1.0)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def add_box(size, loc, col, mat, rot=(0, 0, 0), bevel=0.0, smooth=False):
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new("TmpBox")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TmpBox", mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = smooth
    return link_obj(obj, col)


def add_cyl(radius, depth, loc, col, mat, rot=(0, 0, 0), segs=20, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    mesh = bpy.data.meshes.new("TmpCyl")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TmpCyl", mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = smooth
    return link_obj(obj, col)


def add_rod(p1, p2, radius, col, mat):
    v1, v2 = Vector(p1), Vector(p2)
    diff = v2 - v1
    if diff.length < 1e-6:
        return None
    mid = (v1 + v2) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    return add_cyl(radius, diff.length, mid, col, mat, rot=q.to_euler(), segs=14)


def add_hollow_tray(outer_size, wall, bottom_t, z_bot, center_xy, col, mat):
    ox, oy, oz = outer_size
    cx, cy = center_xy
    wh = oz - bottom_t
    wz = z_bot + bottom_t + wh / 2
    iy = oy - 2 * wall
    return [
        add_box((ox, oy, bottom_t), (cx, cy, z_bot + bottom_t / 2), col, mat, bevel=0.0008),
        add_box((ox, wall, wh), (cx, cy - oy / 2 + wall / 2, wz), col, mat, bevel=0.0006),
        add_box((ox, wall, wh), (cx, cy + oy / 2 - wall / 2, wz), col, mat, bevel=0.0006),
        add_box((wall, iy, wh), (cx - ox / 2 + wall / 2, cy, wz), col, mat, bevel=0.0006),
        add_box((wall, iy, wh), (cx + ox / 2 - wall / 2, cy, wz), col, mat, bevel=0.0006),
    ]


def add_tube_mesh(points, radius, col, mat, resolution=16, bevel_res=6):
    cd = bpy.data.curves.new("TmpTubeCurve", type='CURVE')
    cd.dimensions = '3D'
    cd.resolution_u = resolution
    cd.bevel_depth = radius
    cd.bevel_resolution = bevel_res
    cd.fill_mode = 'FULL'
    sp = cd.splines.new('NURBS')
    sp.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        sp.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(points))
    obj = bpy.data.objects.new("TmpTube", cd)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    # Convert curve to mesh cleanly
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.materials.clear()
    mesh.materials.append(mat)
    mobj = bpy.data.objects.new("TmpTubeMesh", mesh)
    link_obj(mobj, col)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(cd, do_unlink=True)
    return mobj


# ---------------------------------------------------------------------------
# LCD 1602 Bitmap Texture
# ---------------------------------------------------------------------------

FONT_5X7 = {
    ' ': ["00000","00000","00000","00000","00000","00000","00000"],
    '0': ["01110","10001","10011","10101","11001","10001","01110"],
    '1': ["00100","01100","00100","00100","00100","00100","01110"],
    '2': ["01110","10001","00001","00110","01000","10000","11111"],
    '3': ["11110","00001","00001","01110","00001","00001","11110"],
    '4': ["00010","00110","01010","10010","11111","00010","00010"],
    '5': ["11111","10000","11110","00001","00001","10001","01110"],
    '6': ["00110","01000","10000","11110","10001","10001","01110"],
    '7': ["11111","00001","00010","00100","01000","01000","01000"],
    '8': ["01110","10001","10001","01110","10001","10001","01110"],
    '9': ["01110","10001","10001","01111","00001","00010","01100"],
    '.': ["00000","00000","00000","00000","00000","01100","01100"],
    '%': ["11001","11010","00100","00100","01011","10011","00000"],
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'C': ["01110","10001","10000","10000","10000","10001","01110"],
    'F': ["11111","10000","10000","11110","10000","10000","10000"],
    'G': ["01110","10001","10000","10111","10001","10001","01110"],
    'H': ["10001","10001","10001","11111","10001","10001","10001"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'P': ["11110","10001","10001","11110","10000","10000","10000"],
    'm': ["00000","00000","11010","10101","10101","10101","10001"],
    'p': ["00000","00000","11110","10001","11110","10000","10000"],
}


def create_lcd_material_and_b64():
    w, h = 384, 96
    img = bpy.data.images.new("LCD1602_Screen", width=w, height=h, alpha=False)
    bg = (0.12, 0.54, 0.90, 1.0)
    cell_bg = (0.08, 0.43, 0.77, 1.0)
    fg = (0.95, 0.99, 1.00, 1.0)
    pixels = [0.0] * (w * h * 4)
    for i in range(w * h):
        b = i * 4
        pixels[b:b+4] = bg

    def set_px(px, py, col):
        if 0 <= px < w and 0 <= py < h:
            b = (py * w + px) * 4
            pixels[b:b+4] = col

    rows = ["25.5C 78% 320ppm", "G2A P0 H0 F0 L1 "]
    for r_idx, text in enumerate(rows):
        y0 = 52 if r_idx == 0 else 10
        for c_idx, ch in enumerate(text[:16]):
            x0 = 16 + c_idx * 22
            for dy in range(28):
                for dx in range(18):
                    set_px(x0 + dx, y0 + dy, cell_bg)
            glyph = FONT_5X7.get(ch, FONT_5X7[' '])
            for gy, line in enumerate(glyph):
                py_base = y0 + (6 - gy) * 4
                for gx, bit in enumerate(line):
                    if bit == '1':
                        px_base = x0 + 2 + gx * 3
                        for sy in range(3):
                            for sx in range(2):
                                set_px(px_base + sx, py_base + sy, fg)

    img.pixels.foreach_set(pixels)
    # Save PNG temporarily to embed base64 in HTML viewer
    tmp_png = os.path.join(tempfile.gettempdir(), "lcd1602_tmp.png")
    img.filepath_raw = tmp_png
    img.file_format = 'PNG'
    img.save()
    with open(tmp_png, "rb") as f:
        lcd_b64 = base64.b64encode(f.read()).decode("ascii")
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
    set_bsdf(bsdf, "Roughness", 0.18)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    MAT_COLORS["Mat_LCD_Screen"] = (0.14, 0.56, 0.90, 1.0)
    return mat, lcd_b64


def add_lettuce_seedling(base_pos, scale, col, mat_leaf, mat_stem):
    rx, ry, rz = base_pos
    objs = [add_cyl(0.0018 * scale, 0.010 * scale, (rx, ry, rz + 0.004 * scale), col, mat_stem, segs=8)]
    num_leaves = random.randint(5, 6)
    base_yaw = random.uniform(0, 2 * math.pi)
    bm = bmesh.new()
    for i in range(num_leaves):
        yaw = base_yaw + i * (2 * math.pi / num_leaves) + random.uniform(-0.22, 0.22)
        leaf_len = random.uniform(0.019, 0.028) * scale
        leaf_max_w = random.uniform(0.010, 0.015) * scale
        pitch = random.uniform(0.35, 0.72)
        ruffle_phase = random.uniform(0, 2 * math.pi)
        su, sv = 5, 3
        grid = []
        cy, sy = math.cos(yaw), math.sin(yaw)
        for ui in range(su + 1):
            u = ui / su
            w = leaf_max_w * math.sin(math.pow(u, 0.72) * math.pi) * (0.28 + 0.72 * u)
            row = []
            for vi in range(sv + 1):
                v = (vi / sv) * 2.0 - 1.0
                r = u * leaf_len * math.cos(pitch) + 0.002 * scale
                t = v * w * 0.5
                arch = math.sin(u * math.pi * 0.85) * leaf_len * math.sin(pitch)
                cup = (v * v) * 0.0028 * scale * (0.3 + 0.7 * u)
                ruffle = math.sin(u * 10.0 + v * 3.0 + ruffle_phase) * 0.0014 * scale * abs(v) * u
                zl = arch + cup + ruffle + 0.007 * scale
                row.append(bm.verts.new((rx + r * cy - t * sy, ry + r * sy + t * cy, rz + zl)))
            grid.append(row)
        for ui in range(su):
            for vi in range(sv):
                bm.faces.new((grid[ui][vi], grid[ui+1][vi], grid[ui+1][vi+1], grid[ui][vi+1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("TmpLeaf")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TmpLeaf", mesh)
    obj.data.materials.append(mat_leaf)
    for p in mesh.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("Solidify", type='SOLIDIFY')
    mod.thickness = 0.00055 * scale
    link_obj(obj, col)
    # Apply solidify into clean mesh
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    smesh = bpy.data.meshes.new_from_object(eval_obj)
    smesh.materials.clear()
    smesh.materials.append(mat_leaf)
    sobj = bpy.data.objects.new("TmpLeafSolid", smesh)
    link_obj(sobj, col)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh, do_unlink=True)
    objs.append(sobj)
    return objs


def join_component(name, obj_list, col):
    """Merge a list of mesh objects into ONE named object centered at its bbox center."""
    valid = [o for o in obj_list if o is not None and o.type == 'MESH']
    bpy.context.view_layer.update()

    # Compute world-space bbox
    bmin = Vector((1e9, 1e9, 1e9))
    bmax = Vector((-1e9, -1e9, -1e9))
    for o in valid:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            for k in range(3):
                bmin[k] = min(bmin[k], wc[k])
                bmax[k] = max(bmax[k], wc[k])
    center = (bmin + bmax) * 0.5

    # Join via Blender operator preserving materials & UVs
    bpy.ops.object.select_all(action='DESELECT')
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    if len(valid) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    joined.data.name = name + "_Mesh"

    # Apply rotation/scale and move origin cleanly to geometric bbox center
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    delta = center - joined.location
    for v in joined.data.vertices:
        v.co -= delta
    joined.location = center
    joined.data.update()
    link_obj(joined, col)
    return joined, bmin, bmax, center


def export_part_webgl_buffers(obj):
    """Extract world-space opaque & transparent triangle buffers + optional LCD UV quad."""
    mesh = obj.data
    mw = obj.matrix_world
    mesh.calc_loop_triangles()
    mats = mesh.materials

    op_floats = []
    tr_floats = []
    lcd_quad_floats = []
    uv_layer = mesh.uv_layers.active.data if mesh.uv_layers.active else None

    for tri in mesh.loop_triangles:
        mat = mats[tri.material_index] if (mats and tri.material_index < len(mats)) else None
        mname = mat.name if mat else ""

        if mname == "Mat_LCD_Screen" and uv_layer is not None:
            for li in tri.loops:
                vi = mesh.loops[li].vertex_index
                wp = mw @ mesh.vertices[vi].co
                uv = uv_layer[li].uv
                lcd_quad_floats.extend([wp.x, wp.y, wp.z, uv[0], uv[1]])
            continue

        col = MAT_COLORS.get(mname, (0.75, 0.75, 0.75, 1.0))
        is_trans = col[3] < 0.96
        target = tr_floats if is_trans else op_floats

        fn = (mw.to_3x3() @ tri.normal).normalized()
        for li in tri.loops:
            vi = mesh.loops[li].vertex_index
            v = mesh.vertices[vi]
            wp = mw @ v.co
            if tri.use_smooth:
                vn = (mw.to_3x3() @ v.normal).normalized()
            else:
                vn = fn
            target.extend([wp.x, wp.y, wp.z, vn.x, vn.y, vn.z, col[0], col[1], col[2], col[3]])

    def pack(arr):
        if not arr:
            return ""
        raw = struct.pack(f"<{len(arr)}f", *arr)
        return base64.b64encode(raw).decode("ascii")

    return pack(op_floats), pack(tr_floats), pack(lcd_quad_floats)


# ---------------------------------------------------------------------------
# Main Build
# ---------------------------------------------------------------------------

def build_modular():
    scene = reset_scene()

    col_elec = get_col("01_Mach_Dieu_Khien")
    col_gh = get_col("02_Nha_Kinh_Cay_Con")
    col_res = get_col("03_Binh_Dinh_Duong")
    col_cams = get_col("04_Lights_Cameras")

    # Materials
    mat_desk = make_wood_mat("Mat_Workbench_Oak", (0.44, 0.28, 0.14, 1.0), (0.28, 0.17, 0.08, 1.0), 0.46)
    mat_pine = make_wood_mat("Mat_Frame_Pine", (0.62, 0.43, 0.23, 1.0), (0.46, 0.30, 0.14, 1.0), 0.44)
    mat_slate = make_mat("Mat_Slate_Base", (0.08, 0.10, 0.12, 1.0), roughness=0.40, specular=0.48)
    mat_black = make_mat("Mat_Black_Matte", (0.05, 0.055, 0.06, 1.0), roughness=0.52)
    mat_rubber = make_mat("Mat_Rubber_HeatMat", (0.04, 0.042, 0.046, 1.0), roughness=0.76)
    mat_acrylic = make_mat("Mat_Clear_Acrylic", (0.93, 0.985, 0.995, 1.0), roughness=0.02, transmission=0.90, alpha=0.14, ior=1.49, webgl_color=(0.76, 0.91, 0.95, 0.20))
    mat_tank = make_mat("Mat_Clear_Tank", (0.90, 0.98, 0.99, 1.0), roughness=0.03, transmission=0.88, alpha=0.22, ior=1.49, webgl_color=(0.74, 0.90, 0.94, 0.26))
    mat_water = make_mat("Mat_Nutrient_Water", (0.14, 0.62, 0.58, 1.0), roughness=0.04, transmission=0.72, alpha=0.58, ior=1.333, webgl_color=(0.14, 0.64, 0.58, 0.52))
    mat_silicone = make_mat("Mat_Silicone_Tube", (0.82, 0.93, 0.95, 1.0), roughness=0.22, transmission=0.35, alpha=0.78, webgl_color=(0.82, 0.93, 0.95, 0.72))
    mat_alu = make_mat("Mat_Aluminum", (0.74, 0.77, 0.80, 1.0), roughness=0.24, metallic=0.94)
    mat_brass = make_mat("Mat_Brass", (0.82, 0.62, 0.22, 1.0), roughness=0.26, metallic=0.95)
    mat_uno = make_mat("Mat_Arduino_Teal", (0.015, 0.36, 0.44, 1.0), roughness=0.34, coat=0.28)
    mat_blue_pcb = make_mat("Mat_Blue_PCB", (0.03, 0.17, 0.52, 1.0), roughness=0.34, coat=0.28)
    mat_green_pcb = make_mat("Mat_Green_PCB", (0.04, 0.30, 0.12, 1.0), roughness=0.36, coat=0.22)
    mat_relay_blue = make_mat("Mat_Relay_SkyBlue", (0.06, 0.42, 0.84, 1.0), roughness=0.26)
    mat_term_green = make_mat("Mat_Terminal_Green", (0.08, 0.56, 0.18, 1.0), roughness=0.38)
    mat_dark_green = make_mat("Mat_Dark_Green_Hydro", (0.06, 0.20, 0.13, 1.0), roughness=0.40)
    mat_white_tray = make_mat("Mat_White_Tray", (0.86, 0.88, 0.87, 1.0), roughness=0.32)
    mat_white = make_mat("Mat_White_Plastic", (0.90, 0.91, 0.90, 1.0), roughness=0.34)
    mat_rockwool = make_rockwool_mat()
    mat_verm = make_mat("Mat_Vermiculite", (0.64, 0.46, 0.16, 1.0), roughness=0.48, metallic=0.30)
    mat_leaf = make_mat("Mat_Lettuce_Leaf", (0.14, 0.56, 0.11, 1.0), roughness=0.36, subsurface=0.22)
    mat_stem = make_mat("Mat_Lettuce_Stem", (0.34, 0.64, 0.22, 1.0), roughness=0.40, subsurface=0.18)
    mat_led_strip = make_mat("Mat_Grow_LED", (1.0, 0.92, 0.96, 1.0), roughness=0.15, emission=(1.0, 0.86, 0.92, 1.0), emission_strength=6.0)
    mat_servo = make_mat("Mat_Servo_SG90", (0.08, 0.36, 0.78, 1.0), roughness=0.25, alpha=0.92, webgl_color=(0.09, 0.40, 0.84, 1.0))
    mat_led_red = make_mat("Mat_LED_Red", (0.95, 0.16, 0.12, 1.0), emission=(1.0, 0.15, 0.1, 1.0), emission_strength=3.5)
    mat_led_grn = make_mat("Mat_LED_Green", (0.14, 0.90, 0.26, 1.0), emission=(0.15, 1.0, 0.25, 1.0), emission_strength=3.0)
    mat_btn_grn = make_mat("Mat_Btn_Green", (0.12, 0.64, 0.26, 1.0), roughness=0.40)
    mat_yel = make_mat("Mat_Yellow_Band", (0.92, 0.72, 0.08, 1.0), roughness=0.42)
    mat_bottle = make_mat("Mat_Bottle", (0.86, 0.92, 0.96, 1.0), roughness=0.14, transmission=0.65, alpha=0.42, webgl_color=(0.82, 0.90, 0.95, 0.42))
    mat_part_a = make_mat("Mat_PartA_Blue", (0.10, 0.42, 0.84, 1.0), roughness=0.35)
    mat_part_b = make_mat("Mat_PartB_Green", (0.12, 0.62, 0.28, 1.0), roughness=0.35)
    mat_lcd, lcd_b64 = create_lcd_material_and_b64()

    registry = []

    def register(pid, label, zone, pins, voltage, desc, explode, col, objs):
        joined, bmin, bmax, center = join_component(pid, objs, col)
        # Keyframe 60-frame explode animation
        joined.location = center
        joined.keyframe_insert(data_path="location", frame=1)
        joined.location = center + Vector(explode)
        joined.keyframe_insert(data_path="location", frame=60)
        joined.location = center
        registry.append({
            "obj": joined,
            "id": pid,
            "label": label,
            "zone": zone,
            "pins": pins,
            "voltage": voltage,
            "desc": desc,
            "explode": list(explode),
            "center": [round(center.x, 5), round(center.y, 5), round(center.z, 5)],
            "bbox_min": [round(bmin.x, 5), round(bmin.y, 5), round(bmin.z, 5)],
            "bbox_max": [round(bmax.x, 5), round(bmax.y, 5), round(bmax.z, 5)],
        })

    # ------------------------------------------------------------------
    # ZONE 1 — Electronics Control Deck (Left, ZERO WIRES)
    # ------------------------------------------------------------------
    register(
        "01_Ban_Go_De", "01. Bàn gỗ đế", "gh",
        "Đặt trên mặt phẳng khô ráo", "Kích thước 92×44×2.4 cm",
        "Mặt bàn gỗ làm đế đỡ 3 khu vực tách biệt: mạch điện bên trái, nhà kính ở giữa, bình chứa nước bên phải.",
        (0.0, 0.0, -0.055), col_gh,
        [add_box((0.92, 0.44, 0.024), (0.01, 0.0, -0.012), col_gh, mat_desk, bevel=0.003)],
    )

    bp_x, bp_y = -0.268, 0.0
    bp_objs = [add_box((0.160, 0.240, 0.008), (bp_x, bp_y, 0.008), col_elec, mat_slate, bevel=0.0018)]
    for fx in (-0.068, 0.068):
        for fy in (-0.108, 0.108):
            bp_objs.append(add_cyl(0.006, 0.004, (bp_x + fx, bp_y + fy, 0.002), col_elec, mat_black, segs=16))
    register(
        "02_De_Mach_Dien_Tu", "02. Tấm đế mạch & chân cao su", "elec",
        "Cách ly nước bên trái", "Acrylic đen 16×24 cm",
        "Tấm đế gắn cố định Arduino, Relay, LM2596, Breadboard và LCD giúp cách ly hoàn toàn với hơi ẩm.",
        (-0.11, 0.0, 0.0), col_elec, bp_objs,
    )

    ux, uy, uz = -0.280, -0.022, 0.0168
    uno_objs = [
        add_box((0.0686, 0.0534, 0.0016), (ux, uy, uz), col_elec, mat_uno, bevel=0.0005),
        add_box((0.016, 0.012, 0.011), (ux - 0.028, uy + 0.011, uz + 0.0063), col_elec, mat_alu, bevel=0.0006),
        add_box((0.014, 0.009, 0.011), (ux - 0.027, uy - 0.018, uz + 0.0063), col_elec, mat_black, bevel=0.0005),
        add_box((0.045, 0.0026, 0.0085), (ux + 0.008, uy + 0.024, uz + 0.005), col_elec, mat_black),
        add_box((0.040, 0.0026, 0.0085), (ux + 0.010, uy - 0.024, uz + 0.005), col_elec, mat_black),
        add_box((0.035, 0.0075, 0.0038), (ux + 0.008, uy - 0.008, uz + 0.0026), col_elec, mat_black),
        add_cyl(0.0022, 0.0035, (ux - 0.006, uy + 0.005, uz + 0.0025), col_elec, mat_alu, segs=12),
        add_box((0.0055, 0.0055, 0.003), (ux - 0.028, uy + 0.021, uz + 0.0022), col_elec, mat_led_red),
        add_box((0.0022, 0.0014, 0.0012), (ux + 0.022, uy + 0.014, uz + 0.0014), col_elec, mat_led_grn),
    ]
    for sx in (-0.028, 0.028):
        for sy in (-0.021, 0.021):
            uno_objs.append(add_cyl(0.0022, 0.004, (ux + sx, uy + sy, 0.014), col_elec, mat_brass, segs=8))
    register(
        "03_Arduino_Uno_R3", "03. Arduino Uno R3", "elec",
        "D2 DHT22 · A0 TDS · D4-D7 Relay · D8 Nút · D9 Servo · A4/A5 LCD · D10/D11 UART", "5.0V (từ LM2596)",
        "Bộ điều khiển trung tâm đọc cảm biến DHT22 & TDS, chạy logic G1/G2, hiển thị LCD và giao tiếp UART với ESP32-CAM.",
        (-0.14, -0.02, 0.095), col_elec, uno_objs,
    )

    rx, ry, rz = -0.278, 0.056, 0.0168
    rel_objs = [add_box((0.075, 0.055, 0.0016), (rx, ry, rz), col_elec, mat_blue_pcb, bevel=0.0005)]
    for sx in (-0.032, 0.032):
        for sy in (-0.022, 0.022):
            rel_objs.append(add_cyl(0.0022, 0.004, (rx + sx, ry + sy, 0.014), col_elec, mat_brass, segs=8))
    for i in range(4):
        cx = rx - 0.026 + i * 0.0173
        rel_objs.extend([
            add_box((0.015, 0.019, 0.015), (cx, ry + 0.005, rz + 0.0083), col_elec, mat_relay_blue, bevel=0.0008),
            add_box((0.0145, 0.008, 0.010), (cx, ry + 0.021, rz + 0.0058), col_elec, mat_term_green, bevel=0.0004),
            add_box((0.005, 0.004, 0.0024), (cx, ry - 0.012, rz + 0.002), col_elec, mat_black),
            add_box((0.002, 0.0014, 0.0012), (cx, ry - 0.019, rz + 0.0014), col_elec, mat_led_red if i == 3 else mat_led_grn),
        ])
    register(
        "04_Module_Relay_4_Kenh", "04. Module Relay 4 kênh 5V", "elec",
        "IN1→D4 (Bơm) · IN2→D5 (Sưởi) · IN3→D6 (Quạt) · IN4→D7 (LED)", "5V cuộn hút · Kích LOW",
        "Đóng cắt nhánh tải 12V (bơm tưới ngấm đáy, tấm sưởi, quạt hút, đèn LED) qua tiếp điểm NO.",
        (-0.14, 0.09, 0.145), col_elec, rel_objs,
    )

    lx, ly, lz = -0.212, 0.056, 0.0168
    register(
        "05_Mach_Ha_Ap_LM2596", "05. Mạch hạ áp LM2596", "elec",
        "IN: 12V Adapter · OUT: 5.0V (chỉnh VOM trước khi cắm)", "12V → 5.0V DC (3A)",
        "Hạ áp từ nguồn 12V xuống đúng 5.0V ổn định để cấp cho Arduino Uno, ESP32-CAM, Relay và Servo.",
        (-0.07, 0.10, 0.115), col_elec, [
            add_box((0.022, 0.044, 0.0016), (lx, ly, lz), col_elec, mat_blue_pcb, bevel=0.0004),
            add_cyl(0.006, 0.007, (lx, ly + 0.002, lz + 0.0043), col_elec, mat_black, segs=16),
            add_cyl(0.0042, 0.010, (lx - 0.005, ly - 0.014, lz + 0.0058), col_elec, mat_alu, segs=16),
            add_cyl(0.0042, 0.010, (lx + 0.005, ly + 0.014, lz + 0.0058), col_elec, mat_alu, segs=16),
            add_box((0.009, 0.005, 0.010), (lx + 0.005, ly - 0.004, lz + 0.0058), col_elec, mat_relay_blue),
            add_cyl(0.0014, 0.002, (lx + 0.005, ly - 0.004, lz + 0.0112), col_elec, mat_brass, segs=12),
        ],
    )

    register(
        "06_Breadboard_Tu_Loc", "06. Breadboard mini & 2 tụ lọc 470µF", "elec",
        "Phân phối 5V/GND · Cầu chia áp UART 1kΩ/2kΩ", "Tụ 470–1000µF 16V",
        "Cắm cầu chia áp 5V→3.3V cho ESP32-CAM và 2 tụ lọc nguồn chống sụt áp (brownout) khi ESP32-CAM phát Wi-Fi / Servo quay.",
        (-0.06, -0.02, 0.065), col_elec, [
            add_box((0.036, 0.052, 0.0085), (-0.214, -0.022, 0.01625), col_elec, mat_white, bevel=0.0008),
            add_cyl(0.004, 0.011, (-0.205, -0.006, 0.026), col_elec, mat_black, segs=16),
            add_cyl(0.004, 0.011, (-0.205, -0.018, 0.026), col_elec, mat_black, segs=16),
        ],
    )

    # LCD 1602 + Stand + Tactile Stage Button joined into 1 movable panel
    lcd_m = Matrix.Translation((-0.268, -0.090, 0.036)) @ Matrix.Rotation(math.radians(56.0), 4, 'X')
    lcd_objs = [add_box((0.128, 0.028, 0.022), (-0.268, -0.072, 0.023), col_elec, mat_slate, bevel=0.002)]
    for sz, sloc, smat, sbev in [
        ((0.128, 0.052, 0.010), (0, 0, 0), mat_black, 0.0018),
        ((0.082, 0.036, 0.002), (-0.014, 0.0, 0.0055), mat_green_pcb, 0.0),
        ((0.072, 0.025, 0.006), (-0.014, 0.0, 0.0085), mat_black, 0.0008),
        ((0.018, 0.018, 0.004), (0.043, 0.0, 0.006), mat_slate, 0.0005),
    ]:
        o = add_box(sz, sloc, col_elec, smat, bevel=sbev)
        o.matrix_world = lcd_m @ Matrix.Translation(sloc)
        lcd_objs.append(o)
    btn_cap = add_cyl(0.0065, 0.006, (0, 0, 0), col_elec, mat_btn_grn, segs=20)
    btn_cap.matrix_world = lcd_m @ Matrix.Translation((0.043, 0.0, 0.010))
    lcd_objs.append(btn_cap)
    # UV quad for LCD screen
    bm_q = bmesh.new()
    hw, hh = 0.032, 0.008
    v0 = bm_q.verts.new((-hw, -hh, 0.0))
    v1 = bm_q.verts.new(( hw, -hh, 0.0))
    v2 = bm_q.verts.new(( hw,  hh, 0.0))
    v3 = bm_q.verts.new((-hw,  hh, 0.0))
    fq = bm_q.faces.new((v0, v1, v2, v3))
    uvl = bm_q.loops.layers.uv.new("UVMap")
    for lp, uv in zip(fq.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uvl].uv = uv
    qmesh = bpy.data.meshes.new("LCD_Quad")
    bm_q.to_mesh(qmesh)
    bm_q.free()
    qobj = bpy.data.objects.new("LCD_Quad", qmesh)
    qobj.data.materials.append(mat_lcd)
    qobj.matrix_world = lcd_m @ Matrix.Translation((-0.014, 0.0, 0.0117))
    link_obj(qobj, col_elec)
    lcd_objs.append(qobj)
    register(
        "07_Man_Hinh_LCD1602_Nut_G1G2", "07. Màn hình LCD 1602 & Nút G1/G2", "elec",
        "LCD I2C: A4 (SDA), A5 (SCL) · Nút nhấn: D8", "5V · Địa chỉ 0x27 / 0x3F",
        "Hiển thị trực tiếp nhiệt độ, độ ẩm, nồng độ PPM, trạng thái G1/G2 và 4 relay; nút xanh chuyển nhanh giữa 2 giai đoạn.",
        (-0.12, -0.12, 0.055), col_elec, lcd_objs,
    )

    register(
        "08_Nguon_Adapter_12V", "08. Nguồn Adapter 12V", "elec",
        "Cấp tải 12V qua Relay & cấp vào LM2596", "12V DC – 3A (hoặc 5A)",
        "Nguồn tổng cho cả trạm: ưu tiên chọn toàn bộ bơm, quạt, tấm sưởi và LED đồng bộ 12V DC cho an toàn.",
        (-0.22, 0.05, 0.025), col_elec, [
            add_box((0.044, 0.098, 0.032), (-0.378, 0.048, 0.016), col_elec, mat_black, bevel=0.0025),
            add_box((0.003, 0.003, 0.002), (-0.378, 0.088, 0.0325), col_elec, mat_led_grn),
        ],
    )

    # ------------------------------------------------------------------
    # ZONE 2 — Mini Mica Greenhouse & Hydroponic Tray (Center)
    # ------------------------------------------------------------------
    gh_w, gh_d = 0.300, 0.240
    z_base_top, z_front, z_back = 0.016, 0.205, 0.245
    post_t, panel_t = 0.012, 0.004
    px_o, py_o = gh_w / 2 - post_t / 2, gh_d / 2 - post_t / 2
    roof_slope_rad = math.atan2(z_back - z_front, 2 * py_o)
    side_len = math.hypot(2 * py_o, z_back - z_front)
    side_z_mid = (z_front + z_back) / 2 - post_t / 2

    frame_objs = [
        add_box((0.312, 0.252, z_base_top), (0.0, 0.0, z_base_top / 2), col_gh, mat_pine, bevel=0.002),
        add_box((post_t, post_t, z_front - z_base_top), (-px_o, -py_o, (z_front + z_base_top) / 2), col_gh, mat_pine, bevel=0.0012),
        add_box((post_t, post_t, z_front - z_base_top), ( px_o, -py_o, (z_front + z_base_top) / 2), col_gh, mat_pine, bevel=0.0012),
        add_box((post_t, post_t, z_back - z_base_top),  (-px_o,  py_o, (z_back + z_base_top) / 2),  col_gh, mat_pine, bevel=0.0012),
        add_box((post_t, post_t, z_back - z_base_top),  ( px_o,  py_o, (z_back + z_base_top) / 2),  col_gh, mat_pine, bevel=0.0012),
        add_box((gh_w - 2 * post_t, post_t, post_t), (0.0, -py_o, z_front - post_t / 2), col_gh, mat_pine, bevel=0.001),
        add_box((gh_w - 2 * post_t, post_t, post_t), (0.0,  py_o, z_back - post_t / 2),  col_gh, mat_pine, bevel=0.001),
        add_box((post_t, side_len, post_t), (-px_o, 0.0, side_z_mid), col_gh, mat_pine, rot=(roof_slope_rad, 0.0, 0.0), bevel=0.001),
        add_box((post_t, side_len, post_t), ( px_o, 0.0, side_z_mid), col_gh, mat_pine, rot=(roof_slope_rad, 0.0, 0.0), bevel=0.001),
        add_cyl(0.0038, 0.024, (-0.095, py_o, z_back), col_gh, mat_alu, rot=(0.0, math.pi / 2, 0.0), segs=14),
        add_cyl(0.0038, 0.024, ( 0.095, py_o, z_back), col_gh, mat_alu, rot=(0.0, math.pi / 2, 0.0), segs=14),
    ]
    register(
        "09_Khung_Go_Nha_Kinh", "09. Khung gỗ nhà kính mini", "gh",
        "Đế 31×25 cm · Cao 20.5–24.5 cm", "Gỗ thông / nhôm định hình",
        "Khung chịu lực giữ vách mica, bản lề cửa mái, thanh treo đèn LED, quạt hút và cảm biến.",
        (0.0, 0.0, 0.0), col_gh, frame_objs,
    )

    inner_w, inner_d = gh_w - 2 * post_t, gh_d - 2 * post_t
    side_h_avg = ((z_front + z_back) / 2) - z_base_top - post_t
    register(
        "10_Vach_Mica_Trong", "10. 4 tấm vách mica trong suốt", "gh",
        "Dày 4 mm · Có thể ẩn nhanh", "Acrylic / Mica trong",
        "Bao kín buồng ươm giữ ẩm 80–90% ở giai đoạn G1 và chắn gió bụi. Bấm 'Ẩn vách mica' để quan sát rõ bên trong.",
        (0.0, -0.17, 0.0), col_gh, [
            add_box((inner_w, panel_t, z_front - z_base_top - post_t), (0.0, -py_o, (z_front - post_t + z_base_top) / 2), col_gh, mat_acrylic),
            add_box((inner_w, panel_t, z_back - z_base_top - post_t),  (0.0,  py_o, (z_back - post_t + z_base_top) / 2),  col_gh, mat_acrylic),
            add_box((panel_t, inner_d, side_h_avg), (-px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic),
            add_box((panel_t, inner_d, side_h_avg), ( px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic),
        ],
    )

    hinge_pos = Vector((0.0, py_o, z_back))
    open_rot_x = -math.radians(18.0)
    roof_m = Matrix.Translation(hinge_pos) @ Matrix.Rotation(open_rot_x, 4, 'X')
    rf_w, rf_t = gh_w - 0.004, 0.008
    roof_objs = []
    for rsize, rloc, rmat, rbev in [
        ((rf_w - 0.022, gh_d - 0.022, 0.004), (0, -gh_d / 2, rf_t / 2), mat_acrylic, 0.0),
        ((rf_w, 0.012, rf_t), (0, -0.006, rf_t / 2), mat_pine, 0.001),
        ((rf_w, 0.012, rf_t), (0, -gh_d + 0.006, rf_t / 2), mat_pine, 0.001),
        ((0.012, gh_d - 0.024, rf_t), (-rf_w / 2 + 0.006, -gh_d / 2, rf_t / 2), mat_pine, 0.001),
        ((0.012, gh_d - 0.024, rf_t), ( rf_w / 2 - 0.006, -gh_d / 2, rf_t / 2), mat_pine, 0.001),
    ]:
        ro = add_box(rsize, (0, 0, 0), col_gh, rmat, bevel=rbev)
        ro.matrix_world = roof_m @ Matrix.Translation(rloc)
        roof_objs.append(ro)
    register(
        "11_Cua_Mai_Mo_Ban_Le", "11. Cửa mái mở bản lề", "gh",
        "Đóng 0° (giữ ẩm) · Mở 70° (xả nhiệt)", "Khung gỗ + Mica 4 mm",
        "Nắp mái gắn bản lề phía sau, do động cơ Servo nâng hạ tự động để xả nóng ẩm tránh nấm mốc.",
        (0.0, 0.04, 0.23), col_gh, roof_objs,
    )

    srv_pos = Vector((0.128, -0.068, 0.178))
    horn_tip = srv_pos + Vector((-0.011, -0.014, 0.012))
    roof_attach_world = hinge_pos + (Matrix.Rotation(open_rot_x, 4, 'X') @ Vector((0.118, -0.182, 0.0)))
    register(
        "12_Servo_SG90_Mo_Mai", "12. Động cơ Servo SG90 & tay đẩy", "gh",
        "Tín hiệu → D9 · Nguồn 5V từ LM2596", "SG90 / MG90S (5V)",
        "Tự động attach → quay góc mở mái → detach sau 600ms để tránh xung đột ngắt với SoftwareSerial.",
        (0.11, -0.06, 0.15), col_gh, [
            add_box((0.012, 0.023, 0.022), srv_pos, col_gh, mat_servo, bevel=0.0008),
            add_box((0.012, 0.032, 0.0025), srv_pos + Vector((0, 0, 0.004)), col_gh, mat_servo),
            add_rod(srv_pos + Vector((-0.008, 0, 0.007)), horn_tip, 0.0022, col_gh, mat_white),
            add_box((0.008, 0.012, 0.008), roof_attach_world + Vector((0, 0, -0.003)), col_gh, mat_alu),
            add_rod(horn_tip, roof_attach_world + Vector((0, 0, -0.004)), 0.0012, col_gh, mat_alu),
        ],
    )

    led_z = 0.182
    register(
        "13_Den_LED_Quang_Hop", "13. Đèn LED quang hợp & thanh treo", "gh",
        "Relay 4 → D7 · Cách ngọn cây 10–15 cm", "12V DC · Chu kỳ 14h/10h",
        "Tắt ở G1 (ủ hạt); tự bật 14 giờ sáng / 10 giờ tối ở G2 giúp cây con không bị vống thân.",
        (0.0, 0.0, 0.19), col_gh, [
            add_box((0.228, 0.026, 0.013), (0.0, 0.0, led_z), col_gh, mat_alu, bevel=0.0015),
            add_box((0.214, 0.018, 0.003), (0.0, 0.0, led_z - 0.0072), col_gh, mat_led_strip),
            add_rod((-px_o + 0.004, 0.0, side_z_mid), (px_o - 0.004, 0.0, side_z_mid), 0.0025, col_gh, mat_alu),
            add_rod((-0.088, 0.0, led_z + 0.006), (-0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu),
            add_rod(( 0.088, 0.0, led_z + 0.006), ( 0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu),
        ],
    )

    cam_m = Matrix.Translation((-0.112, -0.078, 0.168)) @ Euler((math.radians(-42), math.radians(-18), math.radians(32)), 'XYZ').to_matrix().to_4x4()
    cam_objs = [add_rod((-px_o + 0.004, -py_o + 0.008, 0.178), (-0.112, -0.078, 0.168), 0.0025, col_gh, mat_black)]
    for sz, sloc, smat in [
        ((0.027, 0.040, 0.002), (0, 0, 0), mat_black),
        ((0.018, 0.018, 0.003), (0, 0.008, 0.0025), mat_alu),
        ((0.0038, 0.0038, 0.0018), (0.008, -0.014, -0.0018), mat_white),
    ]:
        co = add_box(sz, (0, 0, 0), col_gh, smat)
        co.matrix_world = cam_m @ Matrix.Translation(sloc)
        cam_objs.append(co)
    clens = add_cyl(0.0045, 0.008, (0, 0, 0), col_gh, mat_black, segs=20)
    clens.matrix_world = cam_m @ Matrix.Translation((0, -0.008, -0.004))
    cam_objs.append(clens)
    register(
        "14_Camera_ESP32_CAM", "14. Module Camera ESP32-CAM", "gh",
        "U0T→D10 · U0R→D11 (cầu chia áp 1kΩ/2kΩ)", "5.0V · Wi-Fi 2.4 GHz",
        "Phát WebServer nội bộ (http://uom-mam.local) xem ảnh hạt nảy mầm trực tiếp và điều khiển từ xa; Flash tự tắt sau 2 phút.",
        (-0.10, -0.09, 0.14), col_gh, cam_objs,
    )

    register(
        "15_Cam_Bien_DHT22", "15. Cảm biến nhiệt ẩm DHT22", "gh",
        "DATA → D2 (kéo lên 10kΩ nếu cảm biến rời)", "3.3–5V · ±0.5°C / ±2%",
        "Đo liên tục nhiệt độ và độ ẩm không khí trong buồng ươm để điều khiển tấm sưởi, quạt hút và servo mở mái.",
        (-0.10, 0.10, 0.11), col_gh, [
            add_box((0.016, 0.008, 0.025), (-0.128, 0.098, 0.135), col_gh, mat_white, bevel=0.001),
            add_box((0.012, 0.002, 0.014), (-0.128, 0.0935, 0.137), col_gh, mat_slate),
        ],
    )

    fan_x, fan_y, fan_z = 0.088, py_o - 0.004, 0.182
    fan_objs = [
        add_box((0.050, 0.014, 0.050), (fan_x, fan_y, fan_z), col_gh, mat_black, bevel=0.002),
        add_cyl(0.009, 0.016, (fan_x, fan_y, fan_z), col_gh, mat_slate, rot=(math.pi / 2, 0, 0), segs=20),
    ]
    for bi in range(7):
        ang = bi * (2 * math.pi / 7)
        fan_objs.append(add_box((0.016, 0.0025, 0.008), (fan_x + math.cos(ang) * 0.015, fan_y, fan_z + math.sin(ang) * 0.015), col_gh, mat_slate, rot=(0.45, -ang, 0)))
    register(
        "16_Quat_Hut_12V", "16. Quạt hút mini 12V (5×5 cm)", "gh",
        "Relay 3 → D6 (kèm diode 1N4007 chống xung)", "12V DC",
        "Hút khí nóng và ẩm tù đọng ra ngoài khi vượt ngưỡng, giúp hạn chế nấm mốc ở giai đoạn cây con.",
        (0.08, 0.13, 0.14), col_gh, fan_objs,
    )

    register(
        "17_Tam_Suoi_Day", "17. Tấm sưởi đáy ươm mầm", "gh",
        "Relay 2 → D5 (chỉ bật ở G1)", "12V DC (kiểm tra kỹ khi mua)",
        "Làm ấm giá thể 24–26°C trong 4 ngày đầu (G1). Ở G2 (ngày 5–21) firmware tự TẮT HẲN để tránh nóng nước gây thối rễ.",
        (0.0, 0.0, 0.012), col_gh, [
            add_box((0.254, 0.188, 0.004), (0.0, 0.0, 0.018), col_gh, mat_rubber, bevel=0.001),
        ],
    )

    catch_objs = add_hollow_tray((0.262, 0.196, 0.036), 0.0035, 0.0035, 0.020, (0.0, 0.0), col_gh, mat_dark_green)
    catch_objs.extend([
        add_box((0.253, 0.187, 0.011), (0.0, 0.0, 0.029), col_gh, mat_water),
        add_cyl(0.0065, 0.016, (0.132, -0.032, 0.042), col_gh, mat_brass, rot=(0, math.pi / 2, 0)),
        add_cyl(0.0065, 0.016, (0.132,  0.018, 0.042), col_gh, mat_brass, rot=(0, math.pi / 2, 0)),
    ])
    register(
        "18_Khay_Hung_Ebb_Flow", "18. Khay hứng đáy Ebb & Flow", "gh",
        "2 đầu nối đồng cấp/xả nước", "26.2×19.6×3.6 cm",
        "Tầng đáy chứa nước dinh dưỡng tạm thời khi bơm đẩy lên (ngập 1/3–1/2 chiều cao giá thể 90s) rồi rút ngược về bình.",
        (0.0, 0.0, 0.055), col_gh, catch_objs,
    )

    register(
        "19_Khay_Uom_Tren", "19. Khay ươm thủy canh có rãnh", "gh",
        "Đặt lồng trên khay hứng", "24.6×18.0×2.0 cm",
        "Khay phẳng có rãnh thoát nước giúp giá thể Rockwool/mút xốp hút ẩm từ đáy và thoát nước nhanh, giữ rễ thoáng khí.",
        (0.0, 0.0, 0.105), col_gh,
        add_hollow_tray((0.246, 0.180, 0.020), 0.003, 0.0035, 0.046, (0.0, 0.0), col_gh, mat_white_tray),
    )

    plant_objs = []
    for cy in (-0.052, 0.0, 0.052):
        for cx in (-0.084, -0.028, 0.028, 0.084):
            plant_objs.append(add_box((0.038, 0.038, 0.030), (cx, cy, 0.0645), col_gh, mat_rockwool, bevel=0.0022))
            for _ in range(5):
                plant_objs.append(add_box(
                    (random.uniform(0.003, 0.005), random.uniform(0.003, 0.005), 0.0018),
                    (cx + random.uniform(-0.011, 0.011), cy + random.uniform(-0.011, 0.011), 0.0802),
                    col_gh, mat_verm,
                    rot=(random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, math.pi)),
                ))
            plant_objs.extend(add_lettuce_seedling((cx, cy, 0.080), random.uniform(0.88, 1.18), col_gh, mat_leaf, mat_stem))
    register(
        "20_Gia_The_Rockwool_Cay_Con", "20. Rockwool + Vermiculite + 12 cây con", "gh",
        "Nước sạch G1 · Dinh dưỡng 200–400 ppm G2", "Ngâm Rockwool pH 5.5–6.0",
        "12 viên bông khoáng rắc đá Vermiculite giữ ẩm và cây xà lách non. Khi đủ 2–3 lá thật thì chuyển lên thùng DWC 20–30L.",
        (0.0, 0.0, 0.155), col_gh, plant_objs,
    )

    # ------------------------------------------------------------------
    # ZONE 3 — Nutrient Reservoir & Ebb & Flow Pump (Right)
    # ------------------------------------------------------------------
    tk_x, tk_y = 0.258, -0.022
    tk_w, tk_d, tk_h = 0.125, 0.145, 0.142
    tank_objs = add_hollow_tray((tk_w, tk_d, tk_h), 0.004, 0.004, 0.0, (tk_x, tk_y), col_res, mat_tank)
    tank_objs.append(add_box((tk_w - 0.010, tk_d - 0.010, 0.098), (tk_x, tk_y, 0.053), col_res, mat_water))
    register(
        "21_Binh_Chua_Dinh_Duong", "21. Bình chứa dung dịch dinh dưỡng", "res",
        "Đặt bên phải, tách xa mạch điện", "200–400 ppm · pH 5.5–6.5",
        "Chứa dung dịch thủy canh loãng cấp cho khay Ebb & Flow. Dung dịch dẫn điện nên luôn tách riêng khỏi bảng mạch.",
        (0.11, 0.0, 0.0), col_res, tank_objs,
    )

    pump_pos = (tk_x - 0.022, tk_y - 0.012, 0.023)
    tds_x, tds_y = tk_x + 0.026, tk_y + 0.036
    register(
        "22_Nap_Binh_Dinh_Duong", "22. Nắp bình & 3 gioăng cao su", "res",
        "Lỗ ống cấp, ống xả, đầu dò TDS", "Nhựa tối màu chắn sáng",
        "Đậy kín bình chứa để hạn chế bay hơi nước, bụi bẩn và ánh nắng gây mọc rêu tảo.",
        (0.11, 0.0, 0.11), col_res, [
            add_box((tk_w + 0.008, tk_d + 0.008, 0.010), (tk_x, tk_y, tk_h + 0.005), col_res, mat_dark_green, bevel=0.002),
            add_cyl(0.008, 0.014, (pump_pos[0], pump_pos[1], tk_h + 0.007), col_res, mat_black),
            add_cyl(0.008, 0.014, (tk_x - 0.002, 0.018, tk_h + 0.007), col_res, mat_black),
            add_cyl(0.0085, 0.014, (tds_x, tds_y, tk_h + 0.007), col_res, mat_black),
        ],
    )

    register(
        "23_Bom_Chim_12V", "23. Bơm chìm mini 12V", "res",
        "Relay 1 → D4 (kèm diode 1N4007)", "12V DC · Timer 90s / 12h",
        "Bơm nước dinh dưỡng từ bình chứa lên đáy khay ươm theo lịch Ebb & Flow (ngắt an toàn tối đa 3 phút ở chế độ Thủ công).",
        (0.11, -0.04, 0.17), col_res, [
            add_box((0.044, 0.034, 0.038), pump_pos, col_res, mat_black, bevel=0.0025),
            add_cyl(0.0055, 0.014, (pump_pos[0], pump_pos[1], pump_pos[2] + 0.025), col_res, mat_black),
        ],
    )

    register(
        "24_Cam_Bien_TDS", "24. Đầu dò & mạch cảm biến TDS", "res",
        "AOUT → A0 (Arduino Uno)", "3.3–5.5V · 0–1000+ ppm",
        "Đo nồng độ dinh dưỡng trong bình chứa. Firmware lọc trung vị 15 mẫu + bù nhiệt theo DHT22.",
        (0.18, 0.06, 0.19), col_res, [
            add_cyl(0.0055, 0.100, (tds_x, tds_y, 0.114), col_res, mat_black, segs=20),
            add_cyl(0.0062, 0.010, (tds_x, tds_y, 0.160), col_res, mat_yel, segs=20),
            add_cyl(0.0012, 0.018, (tds_x - 0.0022, tds_y, 0.056), col_res, mat_alu, segs=12),
            add_cyl(0.0012, 0.018, (tds_x + 0.0022, tds_y, 0.056), col_res, mat_alu, segs=12),
            add_box((0.042, 0.032, 0.002), (tds_x, tk_y + tk_d / 2 + 0.006, 0.122), col_res, mat_blue_pcb, rot=(math.pi / 2, 0, 0)),
        ],
    )

    register(
        "25_Ong_Nuoc_Ebb_Flow", "25. 2 ống nước silicone Ebb & Flow", "res",
        "1 ống cấp + 1 ống xả rút ngược", "Silicone Ø8 mm",
        "Dẫn nước dinh dưỡng từ bơm chìm vào đáy khay hứng và xả rút ngược về bình chứa sau khi giá thể hút no ẩm.",
        (0.06, -0.02, 0.12), col_res, [
            add_tube_mesh([
                (pump_pos[0], pump_pos[1], 0.048),
                (pump_pos[0], pump_pos[1], 0.148),
                (pump_pos[0], pump_pos[1], 0.176),
                (0.220, -0.032, 0.184),
                (0.182, -0.032, 0.140),
                (0.172, -0.032, 0.072),
                (0.158, -0.032, 0.044),
                (0.132, -0.032, 0.042),
            ], 0.0040, col_res, mat_silicone),
            add_tube_mesh([
                (tk_x - 0.002, 0.018, 0.088),
                (tk_x - 0.002, 0.018, 0.148),
                (tk_x - 0.002, 0.018, 0.176),
                (0.226, 0.018, 0.184),
                (0.186, 0.018, 0.140),
                (0.174, 0.018, 0.072),
                (0.158, 0.018, 0.044),
                (0.132, 0.018, 0.042),
            ], 0.0040, col_res, mat_silicone),
        ],
    )

    bottle_objs = []
    for by, bmat in [(-0.028, mat_part_a), (0.026, mat_part_b)]:
        bx = 0.365
        bottle_objs.extend([
            add_cyl(0.019, 0.068, (bx, by, 0.034), col_res, mat_bottle, segs=22),
            add_cyl(0.017, 0.048, (bx, by, 0.026), col_res, bmat, segs=20),
            add_cyl(0.0194, 0.026, (bx, by, 0.038), col_res, bmat, segs=22),
            add_cyl(0.010, 0.012, (bx, by, 0.072), col_res, mat_white, segs=16),
            add_cyl(0.012, 0.014, (bx, by, 0.080), col_res, bmat, segs=16),
        ])
    register(
        "26_Chai_Dinh_Duong_Part_AB", "26. Cặp chai dinh dưỡng Part A & Part B", "res",
        "Pha tuần tự vào nước sạch", "KHÔNG trộn đậm đặc",
        "Quy tắc vàng: hòa tan hoàn toàn Part A vào nước trước rồi mới thêm Part B để tránh kết tủa trắng CaSO₄.",
        (0.21, 0.0, 0.0), col_res, bottle_objs,
    )

    # Timeline & Lighting & Cameras
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)

    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.94, 0.955, 0.95, 1.0)
        bg.inputs[1].default_value = 0.55

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        link_obj(lo, col_cams)

    add_area("Key_Light", (-0.85, -0.95, 1.05), (0.01, 0.0, 0.16), 70.0, 0.65, (1.0, 0.96, 0.90))
    add_area("Fill_Light", (0.95, -0.65, 0.65), (0.01, 0.0, 0.16), 24.0, 0.80, (0.88, 0.94, 1.0))
    add_area("Rim_Light", (0.10, 0.95, 0.88), (0.01, 0.0, 0.16), 40.0, 0.60, (0.96, 1.0, 0.96))

    cd = bpy.data.cameras.new("Cam_Exploded")
    cd.lens = 40.0
    cam = bpy.data.objects.new("Cam_Exploded", cd)
    cam.location = (0.68, -1.52, 0.64)
    cam.rotation_euler = (Vector((0.02, 0.0, 0.19)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    link_obj(cam, col_cams)
    scene.camera = cam

    # 1. Build WebGL JSON buffers at Frame 1 (assembled base positions)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    parts_json = []
    for info in registry:
        op_b64, tr_b64, lcd_q_b64 = export_part_webgl_buffers(info["obj"])
        entry = {
            "id": info["id"],
            "label": info["label"],
            "zone": info["zone"],
            "pins": info["pins"],
            "voltage": info["voltage"],
            "desc": info["desc"],
            "explode": info["explode"],
            "center": info["center"],
            "bbox_min": info["bbox_min"],
            "bbox_max": info["bbox_max"],
            "opaque_b64": op_b64,
            "trans_b64": tr_b64,
        }
        if lcd_q_b64:
            entry["lcd_quad_b64"] = lcd_q_b64
        parts_json.append(entry)

    # Inject into viewer_template.html -> interactive_3d_viewer.html
    scene_payload = {"lcd_tex_b64": lcd_b64, "parts": parts_json}
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        tpl = f.read()
    html_out = tpl.replace("/*__SCENE_DATA__*/", json.dumps(scene_payload, ensure_ascii=False))
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_out)
    print(f"[OK] Wrote {OUT_HTML} ({len(html_out)} bytes)")

    # 2. Export animated assembled GLB (Frame 1..60)
    scene.frame_set(1)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format='GLB',
        export_animations=True,
        export_image_format='AUTO',
        export_yup=True,
    )
    print(f"[OK] Exported {OUT_GLB}")

    # 3. Export static exploded GLB (Frame 60)
    scene.frame_set(60)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB_EXP,
        export_format='GLB',
        export_animations=False,
        export_image_format='AUTO',
        export_yup=True,
    )
    print(f"[OK] Exported {OUT_GLB_EXP}")

    # 4. Render Cycles exploded view at Frame 60
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 40
    if hasattr(scene.cycles, 'use_denoising'):
        scene.cycles.use_denoising = True
    if hasattr(scene.cycles, 'use_adaptive_sampling'):
        scene.cycles.use_adaptive_sampling = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = OUT_PNG
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {OUT_PNG}")

    # 5. Save clean .blend reset to Frame 1 (assembled, ready to drag or press Space)
    scene.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[OK] Saved {OUT_BLEND}")


build_modular()
