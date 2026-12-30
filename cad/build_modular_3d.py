"""Builds the clean, ZERO-WIRE, 26-component modular 3D assembly (v2) of:
Tram Uom 100% Thuy Canh Tu Dong (ESP32-S3-WROOM-1 N16R8 CAM + OLED 0.96" + DS18B20)

All electronics mount inside an integrated side control box bolted flush onto the
greenhouse left wall, with the OV2640 camera lens aimed through an angled bezel
window across all 12 seedlings. No heat mat; opaque anti-algae tank & black tubing.

Outputs (all inside cad/, absolute paths):
  - station_modular.blend            (26 named joined components + 60-frame explode animation)
  - station_modular.glb              (modular GLB with embedded explode animation)
  - station_modular_exploded.glb     (static exploded GLB for instant CAD Viewport preview)
  - interactive_3d_viewer.html       (100% offline WebGL explorer: orbit/zoom/move/explode/hide)
  - renders/hero_iso.png             (Cycles studio 3/4 assembled hero view)
  - renders/front_layout.png         (Cycles front assembled elevation)
  - renders/top_overview.png         (Cycles front-left close-up of Side Control Box, OLED & CAM)
  - renders/exploded_view.png        (Cycles studio exploded-view render at Frame 60)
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

SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_PATH = os.path.join(SCRIPT_DIR, "viewer_template.html")
OUT_BLEND = os.path.join(SCRIPT_DIR, "station_modular.blend")
OUT_GLB = os.path.join(SCRIPT_DIR, "station_modular.glb")
OUT_GLB_EXP = os.path.join(SCRIPT_DIR, "station_modular_exploded.glb")
OUT_HTML = os.path.join(SCRIPT_DIR, "interactive_3d_viewer.html")
RENDERS_DIR = os.path.join(SCRIPT_DIR, "renders")
os.makedirs(RENDERS_DIR, exist_ok=True)
OUT_PNG_HERO = os.path.join(RENDERS_DIR, "hero_iso.png")
OUT_PNG_FRONT = os.path.join(RENDERS_DIR, "front_layout.png")
OUT_PNG_BOX = os.path.join(RENDERS_DIR, "top_overview.png")
OUT_PNG_EXP = os.path.join(RENDERS_DIR, "exploded_view.png")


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


def add_ring_tube(r_outer, r_inner, depth, loc, col, mat, rot=(0, 0, 0), segs=28):
    bm = bmesh.new()
    verts_top_o, verts_bot_o, verts_top_i, verts_bot_i = [], [], [], []
    hz = depth * 0.5
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        verts_top_o.append(bm.verts.new((r_outer * ca, r_outer * sa, hz)))
        verts_bot_o.append(bm.verts.new((r_outer * ca, r_outer * sa, -hz)))
        verts_top_i.append(bm.verts.new((r_inner * ca, r_inner * sa, hz)))
        verts_bot_i.append(bm.verts.new((r_inner * ca, r_inner * sa, -hz)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((verts_bot_o[i], verts_bot_o[ni], verts_top_o[ni], verts_top_o[i]))
        bm.faces.new((verts_top_i[i], verts_top_i[ni], verts_bot_i[ni], verts_bot_i[i]))
        bm.faces.new((verts_top_o[i], verts_top_o[ni], verts_top_i[ni], verts_top_i[i]))
        bm.faces.new((verts_bot_i[i], verts_bot_i[ni], verts_bot_o[ni], verts_bot_o[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("TmpRing")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("TmpRing", mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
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
# OLED 0.96" SSD1306 Bitmap Texture (dual-color yellow header + cyan body)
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
    ':': ["00000","01100","01100","00000","01100","01100","00000"],
    '%': ["11001","11010","00100","00100","01011","10011","00000"],
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'C': ["01110","10001","10000","10000","10000","10001","01110"],
    'E': ["11111","10000","10000","11110","10000","10000","11111"],
    'F': ["11111","10000","10000","11110","10000","10000","10000"],
    'G': ["01110","10001","10000","10111","10001","10001","01110"],
    'K': ["10001","10010","10100","11000","10100","10010","10001"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'N': ["10001","11001","10101","10011","10001","10001","10001"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'P': ["11110","10001","10001","11110","10000","10000","10000"],
    'R': ["11110","10001","10001","11110","10100","10010","10001"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    'U': ["10001","10001","10001","10001","10001","10001","01110"],
    'c': ["00000","00000","01110","10000","10000","10001","01110"],
    'p': ["00000","00000","11110","10001","11110","10000","10000"],
}


def create_oled_material_and_b64():
    """Creates a crisp SSD1306 0.96" OLED texture (yellow top band + cyan data rows)."""
    w, h = 256, 128
    img = bpy.data.images.new("OLED_SSD1306_Screen", width=w, height=h, alpha=False)
    bg = (0.015, 0.020, 0.032, 1.0)
    hdr_col = (1.00, 0.86, 0.22, 1.0)
    body_col = (0.30, 0.92, 1.00, 1.0)
    divider_col = (0.14, 0.28, 0.36, 1.0)
    pixels = [0.0] * (w * h * 4)
    for i in range(w * h):
        b = i * 4
        pixels[b:b + 4] = bg

    def set_px(px, py, col):
        if 0 <= px < w and 0 <= py < h:
            b = (py * w + px) * 4
            pixels[b:b + 4] = col

    # Subtle separator bar below yellow header band (Blender image Y=0 is bottom)
    for px in range(10, w - 10):
        set_px(px, 94, divider_col)
        set_px(px, 93, divider_col)

    rows = [
        ("G2 AUTO  14:25", 101, hdr_col),
        ("KK:24.5C 68%",    68, body_col),
        ("Nc:23.8C 320p",   38, body_col),
        ("E0 R0 C1 F0 L1",  10, body_col),
    ]
    for text, y0, col in rows:
        for c_idx, ch in enumerate(text[:15]):
            x0 = 10 + c_idx * 16
            glyph = FONT_5X7.get(ch, FONT_5X7[' '])
            for gy, line in enumerate(glyph):
                py_base = y0 + (6 - gy) * 3
                for gx, bit in enumerate(line):
                    if bit == '1':
                        px_base = x0 + gx * 2
                        for sy in range(3):
                            for sx in range(2):
                                set_px(px_base + sx, py_base + sy, col)

    img.pixels.foreach_set(pixels)
    tmp_png = os.path.join(tempfile.gettempdir(), "oled_ssd1306_tmp.png")
    img.filepath_raw = tmp_png
    img.file_format = 'PNG'
    img.save()
    with open(tmp_png, "rb") as f:
        lcd_b64 = base64.b64encode(f.read()).decode("ascii")
    img.pack()

    # Keep exact internal name Mat_LCD_Screen so viewer_template.html binds OLED quad cleanly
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
        bsdf.inputs["Emission Strength"].default_value = 2.6
    set_bsdf(bsdf, "Roughness", 0.12)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    MAT_COLORS["Mat_LCD_Screen"] = (0.20, 0.85, 0.96, 1.0)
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
                bm.faces.new((grid[ui][vi], grid[ui + 1][vi], grid[ui + 1][vi + 1], grid[ui][vi + 1]))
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
    valid = [o for o in obj_list if o is not None and o.type == 'MESH']
    bpy.context.view_layer.update()

    bmin = Vector((1e9, 1e9, 1e9))
    bmax = Vector((-1e9, -1e9, -1e9))
    for o in valid:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            for k in range(3):
                bmin[k] = min(bmin[k], wc[k])
                bmax[k] = max(bmax[k], wc[k])
    center = (bmin + bmax) * 0.5

    bpy.ops.object.select_all(action='DESELECT')
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    if len(valid) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    joined.data.name = name + "_Mesh"

    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    delta = center - joined.location
    for v in joined.data.vertices:
        v.co -= delta
    joined.location = center
    joined.data.update()
    link_obj(joined, col)
    return joined, bmin, bmax, center


def export_part_webgl_buffers(obj):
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
            vn = (mw.to_3x3() @ v.normal).normalized() if tri.use_smooth else fn
            target.extend([wp.x, wp.y, wp.z, vn.x, vn.y, vn.z, col[0], col[1], col[2], col[3]])

    def pack(arr):
        if not arr:
            return ""
        raw = struct.pack(f"<{len(arr)}f", *arr)
        return base64.b64encode(raw).decode("ascii")

    return pack(op_floats), pack(tr_floats), pack(lcd_quad_floats)


def set_camera(cam_obj, loc, target, lens=42.0):
    cam_obj.data.lens = lens
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


# ---------------------------------------------------------------------------
# Main Build (v2 — 100% Hydroponic, Integrated Side Control Box + ESP32-S3-CAM)
# ---------------------------------------------------------------------------

def build_modular():
    scene = reset_scene()

    col_elec = get_col("01_Hop_Dieu_Khien_Gan_Hong")
    col_gh = get_col("02_Nha_Kinh_Cay_Con")
    col_res = get_col("03_Binh_Chan_Sang_EbbFlow")
    col_cams = get_col("04_Lights_Cameras")

    # Materials
    mat_desk = make_wood_mat("Mat_Workbench_Oak", (0.44, 0.28, 0.14, 1.0), (0.28, 0.17, 0.08, 1.0), 0.46)
    mat_pine = make_wood_mat("Mat_Frame_Pine", (0.62, 0.43, 0.23, 1.0), (0.46, 0.30, 0.14, 1.0), 0.44)
    mat_slate = make_mat("Mat_Slate_Box", (0.10, 0.125, 0.15, 1.0), roughness=0.40, specular=0.50)
    mat_slate_dark = make_mat("Mat_Slate_Inner", (0.06, 0.075, 0.095, 1.0), roughness=0.46, specular=0.42)
    mat_black = make_mat("Mat_Black_Matte", (0.045, 0.05, 0.058, 1.0), roughness=0.52)
    mat_tube_black = make_mat("Mat_Tube_Black", (0.038, 0.042, 0.048, 1.0), roughness=0.38, specular=0.55)
    mat_tank_opaque = make_mat("Mat_Tank_Opaque", (0.075, 0.085, 0.095, 1.0), roughness=0.36, specular=0.48)
    mat_acrylic = make_mat("Mat_Clear_Acrylic", (0.93, 0.985, 0.995, 1.0), roughness=0.02, transmission=0.90, alpha=0.14, ior=1.49, webgl_color=(0.76, 0.91, 0.95, 0.20))
    mat_smoked_lid = make_mat("Mat_Smoked_Acrylic", (0.82, 0.91, 0.95, 1.0), roughness=0.03, transmission=0.84, alpha=0.20, ior=1.49, webgl_color=(0.68, 0.80, 0.88, 0.24))
    mat_water = make_mat("Mat_Nutrient_Water", (0.14, 0.66, 0.60, 1.0), roughness=0.04, transmission=0.72, alpha=0.58, ior=1.333, webgl_color=(0.14, 0.66, 0.60, 0.54))
    mat_alu = make_mat("Mat_Aluminum", (0.76, 0.79, 0.82, 1.0), roughness=0.22, metallic=0.94)
    mat_brass = make_mat("Mat_Brass", (0.82, 0.62, 0.22, 1.0), roughness=0.26, metallic=0.95)
    mat_lens_glass = make_mat("Mat_Lens_Glass", (0.06, 0.14, 0.24, 1.0), roughness=0.04, metallic=0.35, coat=0.9)
    mat_blue_pcb = make_mat("Mat_Blue_PCB", (0.03, 0.18, 0.54, 1.0), roughness=0.34, coat=0.28)
    mat_esp_pcb = make_mat("Mat_ESP32S3_PCB", (0.04, 0.055, 0.08, 1.0), roughness=0.32, coat=0.30)
    mat_relay_blue = make_mat("Mat_Relay_SkyBlue", (0.06, 0.42, 0.84, 1.0), roughness=0.26)
    mat_term_green = make_mat("Mat_Terminal_Green", (0.08, 0.56, 0.18, 1.0), roughness=0.38)
    mat_dark_green = make_mat("Mat_Dark_Green_Hydro", (0.06, 0.22, 0.14, 1.0), roughness=0.40)
    mat_white_tray = make_mat("Mat_White_Tray", (0.86, 0.88, 0.87, 1.0), roughness=0.32)
    mat_white = make_mat("Mat_White_Plastic", (0.90, 0.91, 0.90, 1.0), roughness=0.34)
    mat_rockwool = make_rockwool_mat()
    mat_verm = make_mat("Mat_Vermiculite", (0.64, 0.46, 0.16, 1.0), roughness=0.48, metallic=0.30)
    mat_leaf = make_mat("Mat_Lettuce_Leaf", (0.14, 0.56, 0.11, 1.0), roughness=0.36, subsurface=0.22)
    mat_stem = make_mat("Mat_Lettuce_Stem", (0.34, 0.64, 0.22, 1.0), roughness=0.40, subsurface=0.18)
    # Neutral white 5000K-6500K grow LED (v2 replaces purple/pink LED)
    mat_led_white = make_mat("Mat_Grow_LED_White", (0.98, 0.99, 1.0, 1.0), roughness=0.14, emission=(0.96, 0.98, 1.0, 1.0), emission_strength=5.8)
    mat_servo = make_mat("Mat_Servo_SG90", (0.08, 0.36, 0.78, 1.0), roughness=0.25, alpha=0.92, webgl_color=(0.09, 0.40, 0.84, 1.0))
    mat_led_red = make_mat("Mat_LED_Red", (0.95, 0.16, 0.12, 1.0), emission=(1.0, 0.15, 0.1, 1.0), emission_strength=3.5)
    mat_led_grn = make_mat("Mat_LED_Green", (0.14, 0.90, 0.26, 1.0), emission=(0.15, 1.0, 0.25, 1.0), emission_strength=3.0)
    mat_btn_grn = make_mat("Mat_Btn_Green", (0.12, 0.68, 0.28, 1.0), roughness=0.38)
    mat_yel = make_mat("Mat_Yellow_Band", (0.95, 0.76, 0.08, 1.0), roughness=0.40)
    mat_cap_blue = make_mat("Mat_Cap_Blue", (0.10, 0.26, 0.62, 1.0), roughness=0.32)
    mat_bottle = make_mat("Mat_Bottle", (0.86, 0.92, 0.96, 1.0), roughness=0.14, transmission=0.65, alpha=0.42, webgl_color=(0.82, 0.90, 0.95, 0.42))
    mat_part_a = make_mat("Mat_PartA_Blue", (0.10, 0.42, 0.84, 1.0), roughness=0.35)
    mat_part_b = make_mat("Mat_PartB_Green", (0.12, 0.62, 0.28, 1.0), roughness=0.35)
    mat_lcd, lcd_b64 = create_oled_material_and_b64()

    registry = []

    def register(pid, label, zone, pins, voltage, desc, explode, col, objs):
        joined, bmin, bmax, center = join_component(pid, objs, col)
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

    # Shared dimensions for greenhouse + integrated side control box
    gh_w, gh_d = 0.300, 0.240
    z_base_top, z_front, z_back = 0.016, 0.205, 0.245
    post_t, panel_t = 0.012, 0.004
    px_o, py_o = gh_w / 2 - post_t / 2, gh_d / 2 - post_t / 2
    roof_slope_rad = math.atan2(z_back - z_front, 2 * py_o)
    side_len = math.hypot(2 * py_o, z_back - z_front)
    side_z_mid = (z_front + z_back) / 2 - post_t / 2

    # Control box bolted flush onto greenhouse left edge X = -0.156
    bx_in, bx_out = -0.156, -0.254
    bx_w = bx_in - bx_out          # 0.098 m
    bx_cx = (bx_in + bx_out) * 0.5 # -0.205 m
    by_f, by_b = -0.120, 0.114
    by_d = by_b - by_f             # 0.234 m
    by_cy = (by_f + by_b) * 0.5    # -0.003 m
    bz_bot, bz_top = 0.0, 0.214    # rests flush on workbench Z=0.0
    bz_h = bz_top - bz_bot
    bw = 0.0045                    # shell wall thickness

    # Camera aperture centered on shared inner wall (right side of control box)
    cam_win_y, cam_win_z = -0.035, 0.168
    cam_hole_r = 0.0155

    # ------------------------------------------------------------------
    # ZONE 1 — Integrated Side Control Box (Bolted Flush on Left Wall)
    # ------------------------------------------------------------------
    register(
        "01_Ban_Go_De", "01. Bàn gỗ đế", "gh",
        "Đặt trên mặt phẳng khô ráo", "Kích thước 84×42×2.4 cm",
        "Mặt bàn gỗ làm đế đỡ toàn bộ trạm: hộp điều khiển gắn hông trái, nhà kính ở giữa, bình chứa chắn sáng bên phải.",
        (0.0, 0.0, -0.055), col_gh,
        [add_box((0.84, 0.42, 0.024), (0.03, 0.0, -0.012), col_gh, mat_desk, bevel=0.003)],
    )

    # Sloped front faceplate geometry (sits cleanly on front lower half)
    fp_tilt = math.radians(66.0) # faces -Y and tilts upward toward viewer
    fp_center = Vector((bx_cx, by_f + 0.014, 0.068))
    fp_m = Matrix.Translation(fp_center) @ Matrix.Rotation(fp_tilt, 4, 'X')

    box_objs = [
        # Bottom floor (resting flush on workbench Z=0.0) & top lid
        add_box((bx_w, by_d, bw + 0.002), (bx_cx, by_cy, bz_bot + (bw + 0.002) / 2), col_elec, mat_slate, bevel=0.0012),
        add_box((bx_w, by_d, bw), (bx_cx, by_cy, bz_top - bw / 2), col_elec, mat_slate, bevel=0.0012),
        # Back wall
        add_box((bx_w, bw, bz_h), (bx_cx, by_b - bw / 2, (bz_bot + bz_top) / 2), col_elec, mat_slate, bevel=0.001),
        # Upper front vertical fascia above the angled OLED faceplate
        add_box((bx_w, bw, 0.098), (bx_cx, by_f + bw / 2, 0.165), col_elec, mat_slate, bevel=0.001),
        # Front lower angled plinth + flush side cheek walls + upper lip closing gap above sloped OLED faceplate
        add_box((bx_w, 0.036, 0.012), (bx_cx, by_f + 0.018, 0.006), col_elec, mat_slate, bevel=0.0008),
        add_box((bw, 0.046, 0.106), (bx_out + bw / 2, by_f + 0.023, 0.065), col_elec, mat_slate),
        add_box((bw, 0.046, 0.106), (bx_in - bw / 2, by_f + 0.023, 0.065), col_elec, mat_slate),
        add_box((bx_w, 0.046, 0.005), (bx_cx, by_f + 0.023, 0.116), col_elec, mat_slate, bevel=0.0006),
        # Internal horizontal shelf (separates LM2596 lower bay from Relay/ESP32 upper bay)
        add_box((bx_w - 0.010, by_d - 0.036, 0.0035), (bx_cx, by_cy + 0.014, 0.072), col_elec, mat_slate_dark, bevel=0.0005),
        # Mounting L-flanges bolting box flush to greenhouse left post
        add_box((0.022, 0.012, 0.012), (bx_in + 0.006, by_b - 0.012, 0.194), col_elec, mat_alu, bevel=0.0006),
        add_box((0.022, 0.012, 0.012), (bx_in + 0.006, by_f + 0.012, 0.194), col_elec, mat_alu, bevel=0.0006),
        add_box((0.022, 0.012, 0.012), (bx_in + 0.006, by_b - 0.012, 0.032), col_elec, mat_alu, bevel=0.0006),
        add_box((0.022, 0.012, 0.012), (bx_in + 0.006, by_f + 0.012, 0.032), col_elec, mat_alu, bevel=0.0006),
        # Ventilation louver slots on back-upper wall (visual trim bars)
        add_box((0.056, 0.003, 0.004), (bx_cx, by_b + 0.001, 0.186), col_elec, mat_slate_dark),
        add_box((0.056, 0.003, 0.004), (bx_cx, by_b + 0.001, 0.174), col_elec, mat_slate_dark),
        add_box((0.056, 0.003, 0.004), (bx_cx, by_b + 0.001, 0.162), col_elec, mat_slate_dark),
        # Grommet hole trim on upper back-right for cables passing to tank/fans
        add_cyl(0.009, 0.008, (bx_cx + 0.024, by_b, 0.044), col_elec, mat_black, rot=(math.pi / 2, 0, 0), segs=18),
    ]
    # Shared inner wall (X = bx_in - bw/2) built in 4 segments leaving a clean window for OV2640 lens
    wy0, wy1 = cam_win_y - cam_hole_r, cam_win_y + cam_hole_r
    wz0, wz1 = cam_win_z - cam_hole_r, cam_win_z + cam_hole_r
    rw_x = bx_in - bw / 2
    box_objs.extend([
        add_box((bw, by_d, wz0 - bz_bot), (rw_x, by_cy, (bz_bot + wz0) * 0.5), col_elec, mat_slate),
        add_box((bw, by_d, bz_top - wz1), (rw_x, by_cy, (wz1 + bz_top) * 0.5), col_elec, mat_slate),
        add_box((bw, wy0 - by_f, wz1 - wz0), (rw_x, (by_f + wy0) * 0.5, cam_win_z), col_elec, mat_slate),
        add_box((bw, by_b - wy1, wz1 - wz0), (rw_x, (wy1 + by_b) * 0.5, cam_win_z), col_elec, mat_slate),
        # Circular camera bezel sleeve penetrating into greenhouse edge (unobstructed center!)
        add_ring_tube(0.020, cam_hole_r - 0.001, 0.020, (bx_in + 0.004, cam_win_y, cam_win_z), col_elec, mat_black, rot=(0.0, math.pi / 2, 0.0), segs=28),
        add_ring_tube(0.0215, 0.0175, 0.004, (bx_in + 0.012, cam_win_y, cam_win_z), col_elec, mat_alu, rot=(0.0, math.pi / 2, 0.0), segs=28),
        # Front angled lower faceplate backing plate (recessed cleanly behind by_f)
        add_box((bx_w - 0.002, 0.005, 0.112), (bx_cx, by_f + 0.024, 0.063), col_elec, mat_slate, rot=(math.radians(-24.0), 0.0, 0.0), bevel=0.0008),
    ])
    # Brass corner bosses inside outer-left rim for the removable inspection cover
    for sy in (by_f + 0.012, by_b - 0.012):
        for sz in (0.018, bz_top - 0.018):
            box_objs.append(add_cyl(0.0036, 0.008, (bx_out + 0.006, sy, sz), col_elec, mat_brass, rot=(0.0, math.pi / 2, 0.0), segs=12))
    # Subtle side status strip badge on upper front fascia
    box_objs.append(add_box((0.068, 0.002, 0.018), (bx_cx, by_f - 0.0005, 0.178), col_elec, mat_slate_dark, bevel=0.0004))
    box_objs.append(add_box((0.006, 0.0025, 0.006), (bx_cx - 0.024, by_f - 0.001, 0.178), col_elec, mat_led_grn))
    box_objs.append(add_box((0.006, 0.0025, 0.006), (bx_cx - 0.012, by_f - 0.001, 0.178), col_elec, mat_led_red))

    register(
        "02_Vo_Hop_Dieu_Khien_Gan_Hong", "02. Vỏ hộp điều khiển gắn hông", "elec",
        "Bắt vít sát vách trái nhà kính (4 tai nhôm)", "Nhựa/Mica tối 9.8×23.4×21.4 cm",
        "Hộp bảo vệ chống ẩm tích hợp bên trái nhà kính: khoét cửa sổ ống kính OV2640 quay vào trong, mặt trước vát nghiêng gắn OLED & nút G1/G2.",
        (-0.08, 0.0, 0.0), col_elec, box_objs,
    )

    # Removable outer-left lightly smoked inspection lid with 4 thumbscrews & USB-C slot frame
    lid_x = bx_out - 0.0022
    lid_objs = [
        add_box((0.004, by_d, bz_h), (lid_x, by_cy, (bz_bot + bz_top) * 0.5), col_elec, mat_smoked_lid, smooth=False),
        # USB-C port pass-through bezel ring near ESP32-S3-CAM upper bay
        add_box((0.006, 0.022, 0.014), (lid_x - 0.001, -0.035, 0.174), col_elec, mat_black, bevel=0.0006),
        add_box((0.007, 0.012, 0.006), (lid_x - 0.0015, -0.035, 0.174), col_elec, mat_slate_dark),
    ]
    for sy in (by_f + 0.012, by_b - 0.012):
        for sz in (0.018, bz_top - 0.018):
            lid_objs.append(add_cyl(0.0048, 0.007, (lid_x - 0.003, sy, sz), col_elec, mat_alu, rot=(0.0, math.pi / 2, 0.0), segs=16))
    register(
        "03_Nap_Hong_Bao_Ve_Trong", "03. Nắp hông kiểm tra (tháo nhanh)", "elec",
        "4 ốc tai nhôm · Khe nạp USB-C ngoài", "Acrylic khói nhẹ 4 mm",
        "Cho phép quan sát đèn LED báo trạng thái của ESP32-S3, Relay, LM2596 và cắm dây nạp code USB-C mà không cần tháo hộp.",
        (-0.23, 0.0, 0.0), col_elec, lid_objs,
    )

    # 04. ESP32-S3-WROOM-1 (N16R8) CAM — mounted in upper bay, OV2640 aimed 26° down/inward (+X)
    esp_x, esp_y, esp_z = -0.194, -0.035, 0.174
    esp_objs = [
        # Main dev board lying vertically-angled toward camera window? Keep board near-horizontal/bracketed for crisp USB-C access left
        add_box((0.056, 0.029, 0.0018), (esp_x, esp_y, esp_z), col_elec, mat_esp_pcb, bevel=0.0005),
        # Silver USB-C port facing outer-left lid slot
        add_box((0.009, 0.0095, 0.0038), (esp_x - 0.028, esp_y, esp_z + 0.0024), col_elec, mat_alu, bevel=0.0005),
        # RF Shield (ESP32-S3-WROOM-1 N16R8)
        add_box((0.019, 0.018, 0.0034), (esp_x - 0.005, esp_y, esp_z + 0.0026), col_elec, mat_alu, bevel=0.0004),
        # Pin header rows
        add_box((0.044, 0.0026, 0.007), (esp_x, esp_y + 0.012, esp_z - 0.004), col_elec, mat_black),
        add_box((0.044, 0.0026, 0.007), (esp_x, esp_y - 0.012, esp_z - 0.004), col_elec, mat_black),
        # Tiny status LEDs (power red + onboard NeoPixel/status green)
        add_box((0.0026, 0.0018, 0.0014), (esp_x - 0.018, esp_y + 0.009, esp_z + 0.0016), col_elec, mat_led_red),
        add_box((0.0026, 0.0018, 0.0014), (esp_x - 0.018, esp_y - 0.009, esp_z + 0.0016), col_elec, mat_led_grn),
        # Brass standoffs supporting ESP32-S3 bracket to box wall
        add_rod((esp_x - 0.018, esp_y + 0.010, esp_z - 0.006), (bx_cx - 0.018, esp_y + 0.010, 0.140), 0.0022, col_elec, mat_brass),
        add_rod((esp_x + 0.018, esp_y + 0.010, esp_z - 0.006), (bx_cx + 0.018, esp_y + 0.010, 0.140), 0.0022, col_elec, mat_brass),
        add_box((0.064, 0.036, 0.003), (esp_x, esp_y, 0.140), col_elec, mat_slate_dark, bevel=0.0005),
    ]
    # Angled OV2640 camera module + barrel poking cleanly through circular bezel (+X, tilted down 26° toward seedlings)
    cam_head = Vector((-0.156, cam_win_y, cam_win_z))
    cam_dir = Vector((math.cos(math.radians(26.0)), 0.09, -math.sin(math.radians(26.0)))).normalized()
    cam_q = Vector((0, 0, 1)).rotation_difference(cam_dir)
    cam_rot_m = Matrix.Translation(cam_head) @ cam_q.to_matrix().to_4x4()
    # FPC ribbon bridge from PCB right end to camera sensor back
    esp_objs.append(add_rod((esp_x + 0.024, esp_y, esp_z), cam_head - cam_dir * 0.008, 0.0032, col_elec, mat_black))
    # Sensor backing cube, barrel, and blue-coated lens glass
    for cobj, off in [
        (add_box((0.015, 0.015, 0.006), (0, 0, 0), col_elec, mat_black, bevel=0.0006), (0, 0, -0.003)),
        (add_cyl(0.0062, 0.014, (0, 0, 0), col_elec, mat_black, segs=24), (0, 0, 0.006)),
        (add_cyl(0.0068, 0.0028, (0, 0, 0), col_elec, mat_alu, segs=24), (0, 0, 0.0115)),
        (add_cyl(0.0046, 0.0020, (0, 0, 0), col_elec, mat_lens_glass, segs=24), (0, 0, 0.0132)),
    ]:
        cobj.matrix_world = cam_rot_m @ Matrix.Translation(off)
        esp_objs.append(cobj)
    register(
        "04_ESP32_S3_CAM_Va_Ong_Kinh", "04. ESP32-S3-WROOM-1 N16R8 CAM", "elec",
        "OV2640 (4-13,15-18) · TDS G1 · DHT22 G2 · DS18B20 G14 · Servo G21 · R1-R4 G38/39/40/48 · OLED G41/42 · Nút G47",
        "5.0V (LM2596) · Wi-Fi 2.4 GHz + NTP",
        "Mạch điều khiển duy nhất (ESP32-S3-CAM): hỗ trợ Cài đặt trực tiếp trên Web điện thoại (NVS) và Telegram Bot xem ảnh/cảnh báo qua 4G. Ống kính OV2640 nghiêng 26° quét trọn 12 cây con.",
        (-0.14, -0.03, 0.14), col_elec, esp_objs,
    )

    # 05. OLED 0.96" SSD1306 + Green Tactile G1/G2 Button on angled front faceplate
    # Faceplate normal tilts upward by 24° from -Y
    oled_m = Matrix.Translation((bx_cx, by_f + 0.019, 0.070)) @ Matrix.Rotation(math.radians(66.0), 4, 'X')
    oled_objs = []
    for sz, sloc, smat, sbev in [
        ((0.056, 0.044, 0.006), (-0.011, 0.0, 0.0), mat_black, 0.0012),       # printed trim bezel
        ((0.028, 0.028, 0.0022), (-0.011, 0.0, 0.0032), mat_blue_pcb, 0.0),   # SSD1306 blue PCB
        ((0.027, 0.019, 0.0026), (-0.011, 0.0015, 0.0046), mat_black, 0.0004),# OLED glass carrier
        ((0.018, 0.018, 0.0045), (0.029, 0.0, 0.0025), mat_slate_dark, 0.0005), # G1/G2 button housing
    ]:
        o = add_box(sz, sloc, col_elec, smat, bevel=sbev)
        o.matrix_world = oled_m @ Matrix.Translation(sloc)
        oled_objs.append(o)
    btn_cap = add_cyl(0.0062, 0.0065, (0, 0, 0), col_elec, mat_btn_grn, segs=22)
    btn_cap.matrix_world = oled_m @ Matrix.Translation((0.029, 0.0, 0.0072))
    oled_objs.append(btn_cap)
    # Crisp UV quad for OLED 0.96" display
    bm_q = bmesh.new()
    hw, hh = 0.0124, 0.0068
    v0 = bm_q.verts.new((-hw, -hh, 0.0))
    v1 = bm_q.verts.new(( hw, -hh, 0.0))
    v2 = bm_q.verts.new(( hw,  hh, 0.0))
    v3 = bm_q.verts.new((-hw,  hh, 0.0))
    fq = bm_q.faces.new((v0, v1, v2, v3))
    uvl = bm_q.loops.layers.uv.new("UVMap")
    for lp, uv in zip(fq.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uvl].uv = uv
    qmesh = bpy.data.meshes.new("OLED_Quad")
    bm_q.to_mesh(qmesh)
    bm_q.free()
    qobj = bpy.data.objects.new("OLED_Quad", qmesh)
    qobj.data.materials.append(mat_lcd)
    qobj.matrix_world = oled_m @ Matrix.Translation((-0.011, 0.0015, 0.0062))
    link_obj(qobj, col_elec)
    oled_objs.append(qobj)
    register(
        "05_Man_Hinh_OLED_Va_Nut_G1G2", "05. Màn hình OLED 0.96\" & Nút G1/G2", "elec",
        "I2C 3.3V: SDA→GPIO 41, SCL→GPIO 42 · Nút→GPIO 47", "3.3V · Địa chỉ 0x3C",
        "Gắn phẳng trên mặt vát phía trước hộp điều khiển. Hiển thị chế độ G1/G2, giờ NTP, nhiệt ẩm không khí, nhiệt nước, TDS và trạng thái 4 relay.",
        (-0.10, -0.14, 0.02), col_elec, oled_objs,
    )

    # 06. 4-Ch + 1-Ch Relay Modules (5 channels total, HIGH trigger jumper for 3.3V)
    rel_x, rel_y, rel_z = -0.194, 0.056, 0.128
    rel_m = Matrix.Translation((rel_x, rel_y, rel_z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
    rel_objs = []
    pcb_r = add_box((0.075, 0.055, 0.0018), (0, 0, 0), col_elec, mat_blue_pcb, bevel=0.0005)
    pcb_r.matrix_world = rel_m
    rel_objs.append(pcb_r)
    for i in range(4):
        cx = -0.026 + i * 0.0173
        for sz, sloc, smat in [
            ((0.015, 0.019, 0.015), (cx, 0.005, -0.0085), mat_relay_blue),
            ((0.0145, 0.008, 0.010), (cx, 0.021, -0.006), mat_term_green),
            ((0.005, 0.004, 0.005), (cx, -0.012, -0.003), mat_yel),
            ((0.0022, 0.0016, 0.0014), (cx, -0.019, -0.0016), mat_led_red if i == 3 else mat_led_grn),
        ]:
            ro = add_box(sz, (0, 0, 0), col_elec, smat)
            ro.matrix_world = rel_m @ Matrix.Translation(sloc)
            rel_objs.append(ro)
    # Extra 1-channel relay module (Relay 5 -> GPIO 3, Pump 2 Top Micro-Rain) mounted cleanly in front-upper vertical space
    r5_m = Matrix.Translation((rel_x, rel_y - 0.044, 0.105)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
    for sz, sloc, smat in [
        ((0.040, 0.026, 0.0018), (0, 0, 0), mat_blue_pcb),
        ((0.015, 0.019, 0.015), (0.004, 0.0, -0.0085), mat_relay_blue),
        ((0.0145, 0.008, 0.010), (0.014, 0.0, -0.006), mat_term_green),
        ((0.005, 0.004, 0.005), (-0.012, -0.005, -0.003), mat_yel),
        ((0.0024, 0.0016, 0.0014), (-0.015, 0.006, -0.0016), mat_led_grn),
    ]:
        ro = add_box(sz, (0, 0, 0), col_elec, smat)
        ro.matrix_world = r5_m @ Matrix.Translation(sloc)
        rel_objs.append(ro)
    register(
        "06_Module_Relay_5_Kenh_3V3", "06. Cụm Relay 4+1 kênh (kích HIGH 3.3V)", "elec",
        "IN1→G38 (Thủy triều) · IN2→G39 (Đối lưu) · IN3→G40 (Hút) · IN4→G48 (LED) · R5→G3 (Tưới mưa)",
        "5V cuộn hút · Jumper HIGH",
        "Gắn đứng trong khoang sau của hộp: 4 kênh + 1 kênh rời cho bơm tưới mưa. Chuyển jumper sang HIGH cho tín hiệu 3.3V và khóa chéo 2 bơm bằng phần mềm.",
        (-0.14, 0.09, 0.08), col_elec, rel_objs,
    )

    # 07. LM2596 Buck Converter + 2x 470uF Caps on lower internal shelf
    lx, ly, lz = -0.200, 0.044, 0.077
    register(
        "07_Mach_Ha_Ap_LM2596_Tu_Loc", "07. Hạ áp LM2596 & 2 tụ lọc 470µF", "elec",
        "IN: 12V Adapter · OUT: 5.0V (chỉnh VOM trước)", "12V → 5.0V DC (3A) + 2×470µF",
        "Đặt ở tầng dưới hộp điều khiển. Hạ áp ổn định xuống 5.0V; 2 tụ 470–1000µF lọc sạch xung sụt áp (brownout) khi ESP32-S3 phát Wi-Fi và Servo quay.",
        (-0.13, 0.05, -0.02), col_elec, [
            add_box((0.024, 0.048, 0.0018), (lx, ly, lz), col_elec, mat_blue_pcb, bevel=0.0004),
            add_cyl(0.0062, 0.0075, (lx, ly + 0.003, lz + 0.0046), col_elec, mat_black, segs=16),
            add_cyl(0.0042, 0.010, (lx - 0.005, ly - 0.015, lz + 0.006), col_elec, mat_alu, segs=16),
            add_cyl(0.0042, 0.010, (lx + 0.005, ly + 0.016, lz + 0.006), col_elec, mat_alu, segs=16),
            add_box((0.009, 0.005, 0.010), (lx + 0.006, ly - 0.004, lz + 0.006), col_elec, mat_relay_blue),
            add_cyl(0.0014, 0.002, (lx + 0.006, ly - 0.004, lz + 0.0114), col_elec, mat_brass, segs=12),
            # 2x 470uF capacitors right beside LM2596 output
            add_cyl(0.0048, 0.014, (lx + 0.024, ly - 0.008, lz + 0.0078), col_elec, mat_cap_blue, segs=18),
            add_cyl(0.0048, 0.014, (lx + 0.024, ly + 0.008, lz + 0.0078), col_elec, mat_cap_blue, segs=18),
            add_cyl(0.0042, 0.001, (lx + 0.024, ly - 0.008, lz + 0.0150), col_elec, mat_alu, segs=18),
            add_cyl(0.0042, 0.001, (lx + 0.024, ly + 0.008, lz + 0.0150), col_elec, mat_alu, segs=18),
        ],
    )

    # 08. 12V-3A Adapter brick resting behind-left on workbench
    register(
        "08_Nguon_Adapter_12V", "08. Nguồn Adapter 12V – 3A", "elec",
        "Cấp tải 12V qua Relay & cấp vào LM2596", "12V DC – 3A (hoặc 5A)",
        "Nguồn tổng cho cả trạm: toàn bộ bơm chìm, quạt đối lưu, quạt hút và thanh LED trắng đều dùng chuẩn 12V DC.",
        (-0.24, 0.08, 0.02), col_elec, [
            add_box((0.044, 0.098, 0.032), (-0.320, 0.064, 0.016), col_elec, mat_black, bevel=0.0025),
            add_box((0.0035, 0.0035, 0.002), (-0.320, 0.104, 0.0325), col_elec, mat_led_grn),
        ],
    )

    # ------------------------------------------------------------------
    # ZONE 2 — Mini Mica Greenhouse & 100% Hydroponic Tray (NO HEAT MAT)
    # ------------------------------------------------------------------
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
        "Khung chịu lực giữ 4 vách mica, bản lề cửa mái, thanh treo LED trắng, quạt đối lưu, quạt hút và bắt vít liền hộp điều khiển bên trái.",
        (0.0, 0.0, 0.0), col_gh, frame_objs,
    )

    inner_w, inner_d = gh_w - 2 * post_t, gh_d - 2 * post_t
    side_h_avg = ((z_front + z_back) / 2) - z_base_top - post_t
    register(
        "10_Vach_Mica_Trong", "10. 4 tấm vách mica trong suốt", "gh",
        "Dày 4 mm · Có thể ẩn nhanh", "Acrylic / Mica trong",
        "Bao kín buồng ươm giữ ẩm 80–90% ở G1. Nút 'Ẩn vách mica' đồng thời ẩn luôn nắp hông hộp điều khiển để soi rõ bên trong.",
        (0.0, -0.17, 0.0), col_gh, [
            add_box((inner_w, panel_t, z_front - z_base_top - post_t), (0.0, -py_o, (z_front - post_t + z_base_top) / 2), col_gh, mat_acrylic),
            add_box((inner_w, panel_t, z_back - z_base_top - post_t),  (0.0,  py_o, (z_back - post_t + z_base_top) / 2),  col_gh, mat_acrylic),
            add_box((panel_t, inner_d, side_h_avg), (-px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic),
            add_box((panel_t, inner_d, side_h_avg), ( px_o, 0.0, z_base_top + side_h_avg / 2), col_gh, mat_acrylic),
        ],
    )

    hinge_pos = Vector((0.0, py_o, z_back))
    open_rot_x = -math.radians(28.0)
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
        "Nắp mái gắn bản lề phía sau, mở tự động bởi Servo khi nhiệt/ẩm cao hoặc nước ấm vượt 26°C.",
        (0.0, 0.04, 0.23), col_gh, roof_objs,
    )

    srv_pos = Vector((0.128, -0.068, 0.178))
    horn_tip = srv_pos + Vector((-0.011, -0.014, 0.014))
    roof_attach_world = hinge_pos + (Matrix.Rotation(open_rot_x, 4, 'X') @ Vector((0.118, -0.182, 0.0)))
    register(
        "12_Servo_SG90_Mo_Mai", "12. Động cơ Servo SG90 & tay đẩy", "gh",
        "Tín hiệu → GPIO 21 (LEDC 50Hz) · Nguồn 5V", "SG90 / MG90S (5V)",
        "Điều khiển bằng phần cứng LEDC Timer 1 / Channel 2 của ESP32-S3, tự đưa duty về 0 sau 700ms để không rung/nóng.",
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
        "13_Den_LED_Trang_5000K", "13. Đèn LED trắng 5000K–6500K", "gh",
        "Relay 4 → GPIO 48 · NTP 06:00–20:00", "12V DC · Trắng trung tính",
        "Thay LED tím bằng LED trắng 5000K–6500K để ảnh camera OV2640 hiển thị màu lá thật tự nhiên, dễ theo dõi tình trạng cây con.",
        (0.0, 0.0, 0.19), col_gh, [
            add_box((0.228, 0.026, 0.013), (0.0, 0.0, led_z), col_gh, mat_alu, bevel=0.0015),
            add_box((0.214, 0.018, 0.003), (0.0, 0.0, led_z - 0.0072), col_gh, mat_led_white),
            add_rod((-px_o + 0.004, 0.0, side_z_mid), (px_o - 0.004, 0.0, side_z_mid), 0.0025, col_gh, mat_alu),
            add_rod((-0.088, 0.0, led_z + 0.006), (-0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu),
            add_rod(( 0.088, 0.0, led_z + 0.006), ( 0.088, 0.0, side_z_mid), 0.0015, col_gh, mat_alu),
        ],
    )

    # 14. Gentle Canopy Circulation Fan (45x45mm, replaces v1 heat mat)
    cf_x, cf_y, cf_z = -0.126, 0.052, 0.112
    cf_objs = [
        add_box((0.013, 0.045, 0.045), (cf_x, cf_y, cf_z), col_gh, mat_black, bevel=0.0018),
        add_cyl(0.0085, 0.015, (cf_x, cf_y, cf_z), col_gh, mat_slate, rot=(0, math.pi / 2, 0), segs=18),
        # L-bracket anchored cleanly to left inner post/rail
        add_box((0.018, 0.010, 0.006), (cf_x - 0.011, cf_y, cf_z - 0.025), col_gh, mat_alu),
        add_box((0.004, 0.010, 0.028), (cf_x - 0.018, cf_y, cf_z - 0.013), col_gh, mat_alu),
    ]
    for bi in range(7):
        ang = bi * (2 * math.pi / 7)
        cf_objs.append(add_box((0.0022, 0.014, 0.007), (cf_x, cf_y + math.cos(ang) * 0.0135, cf_z + math.sin(ang) * 0.0135), col_gh, mat_slate, rot=(ang, 0.45, 0)))
    register(
        "14_Quat_Doi_Luu_Tan_La", "14. Quạt đối lưu tán lá 12V (4.5×4.5 cm)", "gh",
        "Relay 2 → GPIO 39 (kèm diode 1N4007)", "12V DC · 15p bật / 15p nghỉ",
        "Thay tấm sưởi đáy! Thổi gió nhẹ ngang tán lá ở giai đoạn G2 giúp cây cứng thân, bay ẩm bề mặt hạn chế nấm và thối cổ rễ.",
        (-0.08, 0.04, 0.06), col_gh, cf_objs,
    )

    register(
        "15_Cam_Bien_DHT22", "15. Cảm biến nhiệt ẩm DHT22", "gh",
        "DATA → GPIO 2 (3.3V · kéo lên 10kΩ)", "3.3V · ±0.5°C / ±2%",
        "Đo liên tục nhiệt độ và độ ẩm không khí trong buồng ươm để điều khiển quạt hút và servo mở mái tự động.",
        (-0.09, 0.10, 0.11), col_gh, [
            add_box((0.016, 0.008, 0.025), (-0.128, 0.098, 0.160), col_gh, mat_white, bevel=0.001),
            add_box((0.012, 0.002, 0.014), (-0.128, 0.0935, 0.162), col_gh, mat_slate),
        ],
    )

    fan_x, fan_y, fan_z = 0.088, 0.110, 0.182
    fan_objs = [
        add_box((0.050, 0.014, 0.050), (fan_x, fan_y, fan_z), col_gh, mat_black, bevel=0.002),
        add_cyl(0.009, 0.016, (fan_x, fan_y, fan_z), col_gh, mat_slate, rot=(math.pi / 2, 0, 0), segs=20),
    ]
    for bi in range(7):
        ang = bi * (2 * math.pi / 7)
        fan_objs.append(add_box((0.016, 0.0025, 0.008), (fan_x + math.cos(ang) * 0.015, fan_y, fan_z + math.sin(ang) * 0.015), col_gh, mat_slate, rot=(0.45, -ang, 0)))
    register(
        "16_Quat_Hut_Xa_Nhiet_12V", "16. Quạt hút xả nhiệt 12V (5×5 cm)", "gh",
        "Relay 3 → GPIO 40 (kèm diode 1N4007)", "12V DC",
        "Hút khí nóng ẩm ra ngoài khi nhiệt >26.5°C, độ ẩm vượt ngưỡng hoặc nhiệt nước DS18B20 >26°C.",
        (0.08, 0.13, 0.14), col_gh, fan_objs,
    )

    # 17. Dual-Purpose Tidal Ebb & Flow + Safety Overflow Catch Tray (NO heat mat)
    catch_objs = add_hollow_tray((0.262, 0.196, 0.036), 0.0035, 0.0035, 0.016, (0.0, 0.0), col_gh, mat_dark_green)
    catch_objs.extend([
        # 8 mm aqua water layer representing tidal flood height before draining
        add_box((0.253, 0.187, 0.008), (0.0, 0.0, 0.0235), col_gh, mat_water),
        # Lower brass bulkhead (tidal flood / drain pipe)
        add_cyl(0.0065, 0.018, (0.133, -0.032, 0.022), col_gh, mat_brass, rot=(0, math.pi / 2, 0)),
        # Mid-height brass bulkhead (safety overflow pipe) + short internal standpipe
        add_cyl(0.0065, 0.018, (0.133,  0.018, 0.038), col_gh, mat_brass, rot=(0, math.pi / 2, 0)),
        add_cyl(0.0048, 0.016, (0.118,  0.018, 0.030), col_gh, mat_black, segs=14),
    ])
    register(
        "17_Khay_Hung_Thuy_Trieu", "17. Khay hứng thủy triều (xả đáy + chống tràn)", "gh",
        "1 đầu dâng/xả đáy + 1 ống chống tràn", "26.2×19.6×3.6 cm",
        "Đặt trực tiếp trên đáy gỗ (không tấm sưởi). Dùng được cả 2 chế độ: dâng nước thủy triều ngập 1/3 giá thể rồi rút cạn, hoặc hứng nước tưới mưa thoát ráo 100%.",
        (0.0, 0.0, 0.045), col_gh, catch_objs,
    )

    register(
        "18_Khay_Uom_Tren", "18. Khay ươm thủy canh có rãnh thoát", "gh",
        "Đặt lồng trên khay hứng thoát nước", "24.6×18.0×2.0 cm",
        "Khay phẳng nhiều rãnh thoáng khí giúp nước tưới mưa chảy xuyên qua giá thể xuống đáy ngay lập tức, giữ rễ giàu oxy trước khi lên tháp thủy canh.",
        (0.0, 0.0, 0.095), col_gh,
        add_hollow_tray((0.246, 0.180, 0.020), 0.003, 0.0035, 0.042, (0.0, 0.0), col_gh, mat_white_tray),
    )

    plant_objs = []
    for cy in (-0.052, 0.0, 0.052):
        for cx in (-0.084, -0.028, 0.028, 0.084):
            plant_objs.append(add_box((0.038, 0.038, 0.030), (cx, cy, 0.0605), col_gh, mat_rockwool, bevel=0.0022))
            for _ in range(5):
                plant_objs.append(add_box(
                    (random.uniform(0.003, 0.005), random.uniform(0.003, 0.005), 0.0018),
                    (cx + random.uniform(-0.011, 0.011), cy + random.uniform(-0.011, 0.011), 0.0762),
                    col_gh, mat_verm,
                    rot=(random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, math.pi)),
                ))
            plant_objs.extend(add_lettuce_seedling((cx, cy, 0.076), random.uniform(0.88, 1.18), col_gh, mat_leaf, mat_stem))
    register(
        "19_Gia_The_Rockwool_Cay_Con", "19. Rockwool + Vermiculite + 12 cây con", "gh",
        "Ươm 10–14 ngày rồi cắm Tháp thủy canh / DWC", "Ngâm pH 5.5–6.0 lúc gieo",
        "Nhúng ẩm 1 lần khi gieo, phủ Vermiculite chắn sáng rồi tưới mưa nhẹ hàng ngày. Khi rễ thò 3–5 cm & có 2–3 lá thật thì chuyển lên Tháp thủy canh hoặc thùng DWC.",
        (0.0, 0.0, 0.145), col_gh, plant_objs,
    )

    # ------------------------------------------------------------------
    # ZONE 3 — Anti-Algae Opaque Nutrient Reservoir (Right)
    # ------------------------------------------------------------------
    tk_x, tk_y = 0.258, -0.022
    tk_w, tk_d, tk_h = 0.125, 0.145, 0.142
    wall_t = 0.0045
    front_y = tk_y - tk_d / 2 + wall_t / 2
    slot_w = 0.018
    side_seg_w = (tk_w - slot_w) * 0.5
    tank_objs = [
        # Bottom, back, left, right opaque walls
        add_box((tk_w, tk_d, wall_t), (tk_x, tk_y, wall_t / 2), col_res, mat_tank_opaque, bevel=0.0008),
        add_box((tk_w, wall_t, tk_h - wall_t), (tk_x, tk_y + tk_d / 2 - wall_t / 2, wall_t + (tk_h - wall_t) / 2), col_res, mat_tank_opaque, bevel=0.0006),
        add_box((wall_t, tk_d - 2 * wall_t, tk_h - wall_t), (tk_x - tk_w / 2 + wall_t / 2, tk_y, wall_t + (tk_h - wall_t) / 2), col_res, mat_tank_opaque, bevel=0.0006),
        add_box((wall_t, tk_d - 2 * wall_t, tk_h - wall_t), (tk_x + tk_w / 2 - wall_t / 2, tk_y, wall_t + (tk_h - wall_t) / 2), col_res, mat_tank_opaque, bevel=0.0006),
        # Front opaque wall split around a slim vertical viewing slot
        add_box((side_seg_w, wall_t, tk_h - wall_t), (tk_x - slot_w / 2 - side_seg_w / 2, front_y, wall_t + (tk_h - wall_t) / 2), col_res, mat_tank_opaque, bevel=0.0005),
        add_box((side_seg_w, wall_t, tk_h - wall_t), (tk_x + slot_w / 2 + side_seg_w / 2, front_y, wall_t + (tk_h - wall_t) / 2), col_res, mat_tank_opaque, bevel=0.0005),
        add_box((slot_w, wall_t, 0.014), (tk_x, front_y, wall_t + 0.007), col_res, mat_tank_opaque),
        add_box((slot_w, wall_t, 0.014), (tk_x, front_y, tk_h - 0.007), col_res, mat_tank_opaque),
        # Clear flat acrylic viewing strip inside the slot
        add_box((slot_w + 0.001, 0.0025, tk_h - wall_t - 0.028), (tk_x, front_y, (wall_t + 0.014 + tk_h - 0.014) * 0.5), col_res, mat_acrylic, smooth=False),
        # Water level ticks next to slot
        add_box((0.007, 0.0015, 0.0015), (tk_x + slot_w / 2 + 0.006, tk_y - tk_d / 2 - 0.0004, 0.050), col_res, mat_white),
        add_box((0.007, 0.0015, 0.0015), (tk_x + slot_w / 2 + 0.006, tk_y - tk_d / 2 - 0.0004, 0.080), col_res, mat_white),
        add_box((0.007, 0.0015, 0.0015), (tk_x + slot_w / 2 + 0.006, tk_y - tk_d / 2 - 0.0004, 0.110), col_res, mat_white),
        # Nutrient water volume inside
        add_box((tk_w - 0.012, tk_d - 0.012, 0.098), (tk_x, tk_y, 0.0535), col_res, mat_water),
    ]
    register(
        "20_Binh_Chua_Chan_Sang", "20. Bình chứa đen chắn sáng (chống rêu)", "res",
        "Vạch xem mực nước mặt trước", "Nhựa mờ đen · 200–400 ppm",
        "Nâng cấp v2: đổi bình trong sang bình tối màu chắn sáng hoàn toàn để chặn rêu tảo, chừa khe trong mảnh mặt trước để theo dõi mực nước.",
        (0.11, 0.0, 0.0), col_res, tank_objs,
    )

    pump_ebb_pos  = (tk_x - 0.026, tk_y - 0.032, 0.024)
    pump_rain_pos = (tk_x - 0.026, tk_y + 0.032, 0.024)
    tds_x, tds_y  = tk_x + 0.028, tk_y + 0.038
    ds_x, ds_y    = tk_x + 0.028, tk_y - 0.032
    ovf_x, ovf_y  = tk_x + 0.002, tk_y + 0.004
    register(
        "21_Nap_Binh_Dinh_Duong", "21. Nắp bình & 5 gioăng cao su", "res",
        "Bơm Triều, Bơm Mưa, Xả tràn, TDS & DS18B20", "Nhựa tối màu chắn sáng",
        "Đậy kín bình chứa chắn sáng chống rêu. Bố trí 5 gioăng cao su kín khít cho 2 ống bơm, ống xả tràn, đầu dò TDS và DS18B20.",
        (0.11, 0.0, 0.11), col_res, [
            add_box((tk_w + 0.008, tk_d + 0.008, 0.010), (tk_x, tk_y, tk_h + 0.005), col_res, mat_dark_green, bevel=0.002),
            add_cyl(0.0075, 0.014, (pump_ebb_pos[0],  pump_ebb_pos[1],  tk_h + 0.007), col_res, mat_black),
            add_cyl(0.0075, 0.014, (pump_rain_pos[0], pump_rain_pos[1], tk_h + 0.007), col_res, mat_black),
            add_cyl(0.0075, 0.014, (ovf_x, ovf_y, tk_h + 0.007), col_res, mat_black),
            add_cyl(0.0080, 0.014, (tds_x, tds_y, tk_h + 0.007), col_res, mat_black),
            add_cyl(0.0072, 0.014, (ds_x, ds_y, tk_h + 0.007), col_res, mat_black),
        ],
    )

    register(
        "22_Cap_Bom_Thuy_Trieu_Va_Mua", "22. Cặp bơm chìm 12V (Thủy triều + Tưới mưa)", "res",
        "Bơm 1 (Triều): R1→G38 · Bơm 2 (Mưa, vòng vàng): R5→G3", "12V DC · Khóa chéo phần mềm",
        "2 bơm độc lập trong bình chắn sáng: bơm trước (không van 1 chiều) cho Thủy triều dâng/xả đáy; bơm sau (đai vàng) đẩy lên giàn tưới mưa 4 béc. Không bao giờ chạy cùng lúc.",
        (0.11, -0.04, 0.17), col_res, [
            # Pump 1 (front-left): Tidal Ebb & Flow
            add_box((0.040, 0.032, 0.036), pump_ebb_pos, col_res, mat_black, bevel=0.002),
            add_cyl(0.0052, 0.014, (pump_ebb_pos[0], pump_ebb_pos[1], pump_ebb_pos[2] + 0.024), col_res, mat_black),
            # Pump 2 (back-left): Overhead Micro-Rain (yellow collar band)
            add_box((0.040, 0.032, 0.036), pump_rain_pos, col_res, mat_black, bevel=0.002),
            add_box((0.042, 0.034, 0.006), (pump_rain_pos[0], pump_rain_pos[1], pump_rain_pos[2] + 0.010), col_res, mat_yel),
            add_cyl(0.0052, 0.014, (pump_rain_pos[0], pump_rain_pos[1], pump_rain_pos[2] + 0.024), col_res, mat_black),
        ],
    )

    register(
        "23_Cam_Bien_TDS", "23. Đầu dò & mạch cảm biến TDS", "res",
        "AOUT → GPIO 1 (ADC1, nguồn 3.3V)", "3.3V · 0–1000+ ppm",
        "Đo nồng độ dinh dưỡng trong bình chứa. Firmware lọc trung vị 15 mẫu và bù nhiệt chính xác theo đầu dò DS18B20.",
        (0.20, 0.09, 0.21), col_res, [
            add_cyl(0.0055, 0.100, (tds_x, tds_y, 0.114), col_res, mat_black, segs=20),
            add_cyl(0.0062, 0.010, (tds_x, tds_y, 0.160), col_res, mat_yel, segs=20),
            add_cyl(0.0012, 0.018, (tds_x - 0.0022, tds_y, 0.056), col_res, mat_alu, segs=12),
            add_cyl(0.0012, 0.018, (tds_x + 0.0022, tds_y, 0.056), col_res, mat_alu, segs=12),
            add_box((0.042, 0.032, 0.002), (tds_x, tk_y + tk_d / 2 + 0.006, 0.122), col_res, mat_blue_pcb, rot=(math.pi / 2, 0, 0)),
        ],
    )

    register(
        "24_Cam_Bien_Nhiet_Nuoc_DS18B20", "24. Đầu dò nhiệt nước DS18B20", "res",
        "DATA → GPIO 14 (kéo lên 4.7kΩ)", "3.3V · Inox chống nước Ø6 mm",
        "Cảm biến mới ở v2: đo trực tiếp nhiệt độ nước dinh dưỡng để bù nhiệt TDS và cảnh báo / bật quạt hút khi nước nóng >26°C.",
        (0.14, -0.09, 0.12), col_res, [
            add_cyl(0.0030, 0.052, (ds_x, ds_y, 0.066), col_res, mat_alu, segs=20),        # stainless probe
            add_cyl(0.0038, 0.020, (ds_x, ds_y, 0.100), col_res, mat_black, segs=18),      # heat-shrink collar
            add_cyl(0.0022, 0.062, (ds_x, ds_y, 0.140), col_res, mat_black, segs=14),      # waterproof lead up through grommet
        ],
    )

    # 25. Dual-Mode 3 Black Tubes: Tidal Ebb/Drain + Safety Overflow + Top Micro-Rain Bar (Z = 0.145)
    rain_z = 0.145
    rain_objs = [
        # Tube 1: Tidal Ebb & Flow supply/drain (Pump 1 front-left -> lower tray bulkhead Z=0.022)
        add_tube_mesh([
            (pump_ebb_pos[0], pump_ebb_pos[1], 0.048),
            (pump_ebb_pos[0], pump_ebb_pos[1], 0.148),
            (pump_ebb_pos[0], pump_ebb_pos[1], 0.178),
            (0.214, -0.048, 0.180),
            (0.182, -0.042, 0.118),
            (0.170, -0.034, 0.048),
            (0.156, -0.032, 0.024),
            (0.133, -0.032, 0.022),
        ], 0.0038, col_res, mat_tube_black),
        # Tube 2: Safety overflow return (tray mid bulkhead Z=0.038 -> tank overflow grommet)
        add_tube_mesh([
            (ovf_x, ovf_y, 0.088),
            (ovf_x, ovf_y, 0.148),
            (ovf_x, ovf_y, 0.174),
            (0.220, 0.010, 0.172),
            (0.184, 0.016, 0.120),
            (0.172, 0.018, 0.062),
            (0.156, 0.018, 0.040),
            (0.133, 0.018, 0.038),
        ], 0.0038, col_res, mat_tube_black),
        # Tube 3: Overhead micro-rain supply (Pump 2 back-left -> greenhouse right wall Z=0.145)
        add_tube_mesh([
            (pump_rain_pos[0], pump_rain_pos[1], 0.048),
            (pump_rain_pos[0], pump_rain_pos[1], 0.148),
            (pump_rain_pos[0], pump_rain_pos[1], 0.182),
            (0.214, 0.010, 0.184),
            (0.178, 0.004, 0.164),
            (0.148, 0.0, rain_z),
            (0.105, 0.0, rain_z),
        ], 0.0038, col_res, mat_tube_black),
        # Horizontal perforated black micro-rain bar spanning all 12 seedlings (below LED/CAM/DHT22)
        add_cyl(0.0046, 0.216, (0.0, 0.0, rain_z), col_res, mat_tube_black, rot=(0.0, math.pi / 2, 0.0), segs=18),
        add_cyl(0.0056, 0.008, (-0.108, 0.0, rain_z), col_res, mat_black, rot=(0.0, math.pi / 2, 0.0), segs=16),
        add_cyl(0.0068, 0.010, (0.144, 0.0, rain_z), col_res, mat_black, rot=(0.0, math.pi / 2, 0.0), segs=18),
    ]
    for nx in (-0.084, -0.028, 0.028, 0.084):
        rain_objs.append(add_cyl(0.0036, 0.008, (nx, 0.0, rain_z - 0.005), col_res, mat_brass, segs=14))
        rain_objs.append(add_cyl(0.0022, 0.004, (nx, 0.0, rain_z - 0.010), col_res, mat_black, segs=12))
    register(
        "25_He_Thong_Ong_Thuy_Trieu_Va_Mua", "25. 3 ống đen Thủy triều, Chống tràn & Giàn mưa", "res",
        "1 ống Triều + 1 ống Xả tràn + 1 giàn Mưa 4 béc", "Ống đen Ø8 mm chắn sáng",
        "Hệ thống tưới kép v2.2: chọn Thủy triều (dâng đáy & rút cạn), Tưới mưa nhẹ (4 béc thấp Z=14.5 cm không mờ camera) hoặc Tắt riêng cho từng giai đoạn G1/G2 qua Web & Telegram.",
        (0.06, -0.02, 0.12), col_res, rain_objs,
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
        "Hòa tan hoàn toàn Part A vào nước trước rồi mới thêm Part B để tránh kết tủa trắng CaSO₄.",
        (0.21, 0.0, 0.0), col_res, bottle_objs,
    )

    # Timeline & Lighting & Camera
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)

    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.94, 0.955, 0.95, 1.0)
        bg.inputs[1].default_value = 0.58

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        link_obj(lo, col_cams)

    add_area("Key_Light", (-0.85, -0.95, 1.02), (0.01, 0.0, 0.14), 72.0, 0.65, (1.0, 0.97, 0.92))
    add_area("Fill_Light", (0.95, -0.65, 0.65), (0.02, 0.0, 0.14), 26.0, 0.80, (0.88, 0.94, 1.0))
    add_area("Rim_Light", (0.10, 0.95, 0.88), (0.01, 0.0, 0.14), 42.0, 0.60, (0.96, 1.0, 0.96))

    cd = bpy.data.cameras.new("Cam_Studio")
    cd.lens = 42.0
    cam = bpy.data.objects.new("Cam_Studio", cd)
    link_obj(cam, col_cams)
    scene.camera = cam

    # 1. Build WebGL JSON buffers at Frame 1 (assembled)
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

    # 4. Cycles setup & 4 explicit renders (hero_iso, front_layout, top_overview close-up, exploded_view)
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

    # Frame 1 renders
    scene.frame_set(1)
    bpy.context.view_layer.update()

    set_camera(cam, (0.58, -1.26, 0.50), (0.02, -0.01, 0.12), lens=42.0)
    scene.render.filepath = OUT_PNG_HERO
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {OUT_PNG_HERO}")

    set_camera(cam, (0.02, -1.32, 0.18), (0.02, 0.0, 0.12), lens=44.0)
    scene.render.filepath = OUT_PNG_FRONT
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {OUT_PNG_FRONT}")

    # Front-left close-up showing integrated side control box, OLED 0.96", ESP32-S3-CAM window & seedlings
    set_camera(cam, (-0.44, -0.49, 0.27), (-0.15, -0.02, 0.12), lens=40.0)
    scene.render.filepath = OUT_PNG_BOX
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {OUT_PNG_BOX}")

    # Frame 60 exploded render
    scene.frame_set(60)
    bpy.context.view_layer.update()
    set_camera(cam, (0.64, -1.58, 0.62), (0.02, 0.0, 0.16), lens=38.0)
    scene.render.filepath = OUT_PNG_EXP
    bpy.ops.render.render(write_still=True)
    print(f"[OK] Rendered {OUT_PNG_EXP}")

    # 5. Reset to Frame 1 hero camera & save clean .blend with packed OLED image
    scene.frame_set(1)
    set_camera(cam, (0.58, -1.26, 0.50), (0.02, -0.01, 0.12), lens=42.0)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"[OK] Saved {OUT_BLEND}")


build_modular()
