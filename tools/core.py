"""Shared helpers for building vehicles in Blender (used as a Python library).

Working space ("car space"): metres, x = left (+) / right (-), y = up, z = forward. This is the space the game uses
(Y up, the car faces +Z). Blender is Z up, so every point goes through B() on its way in: (x, y, z) -> (x, -z, y).
The glTF exporter turns that back into car space.
"""
import math
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from scipy.interpolate import PchipInterpolator


def B(p):
    return (float(p[0]), float(-p[2]), float(p[1]))


def unB(p):
    return (p[0], p[2], -p[1])


class Curve:
    """A smooth curve through control points [(z, value), ...]; never overshoots."""

    def __init__(self, pts):
        pts = sorted(pts)
        self.z = [p[0] for p in pts]
        self.f = PchipInterpolator(self.z, [p[1] for p in pts], extrapolate=True)

    def __call__(self, z):
        return float(self.f(min(max(z, self.z[0]), self.z[-1])))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)


# ---------------------------------------------------------------- materials
MATS = {
    # name: (linear colour, roughness, metalness, extras)
    "paint1": ((0.55, 0.02, 0.02), 0.28, 0.6, {"coat": 1.0}),
    "paint2": ((0.04, 0.04, 0.04), 0.3, 0.6, {"coat": 1.0}),
    "glass": ((0.05, 0.07, 0.08), 0.05, 0.0, {"alpha": 0.4}),
    "headlight": ((0.8, 0.85, 0.9), 0.1, 0.0, {"emit": (0.54, 0.74, 1.0), "emit_strength": 0.6}),
    "brakelight": ((0.3, 0.0, 0.0), 0.2, 0.0, {"emit": (0.7, 0.0, 0.0), "emit_strength": 0.5}),
    "signallight": ((0.5, 0.22, 0.0), 0.2, 0.0, {"emit": (0.8, 0.35, 0.0), "emit_strength": 0.2}),
    "beacon": ((0.6, 0.26, 0.0), 0.15, 0.0, {"emit": (0.9, 0.4, 0.0), "emit_strength": 0.2}),
}
# Plain-coloured parts share one "palette" material in the exported file; while modelling each is its own material
# called pal_<id>. The first 21 entries are the same as the concept car's strip, so one strip serves every vehicle.
PALETTE = [
    ("black_plastic", (0.03, 0.03, 0.033), 0.75, 0.0),
    ("mechanical", (0.05, 0.05, 0.055), 0.65, 0.6),
    ("interior_dark", (0.04, 0.04, 0.043), 0.55, 0.0),
    ("floor_mat", (0.03, 0.03, 0.032), 0.9, 0.0),
    ("hardware", (0.27, 0.27, 0.27), 0.45, 1.0),
    ("seat_trim", (0.16, 0.11, 0.08), 0.5, 0.0),
    ("seat_main", (0.06, 0.06, 0.065), 0.6, 0.0),
    ("plate", (0.8, 0.8, 0.78), 0.6, 0.0),
    ("mirror", (0.9, 0.9, 0.9), 0.05, 1.0),
    ("caliper", (0.65, 0.0, 0.0), 0.3, 0.6),
    ("disc", (0.55, 0.55, 0.56), 0.5, 1.0),
    ("tyre_wall", (0.02, 0.02, 0.02), 0.85, 0.0),
    ("tyre_tread", (0.015, 0.015, 0.015), 0.95, 0.0),
    ("rim_bright", (0.85, 0.85, 0.86), 0.15, 1.0),
    ("rim_dark", (0.02, 0.02, 0.022), 0.45, 0.3),
    ("panel", (0.045, 0.045, 0.05), 0.5, 0.0),
    ("far_glass", (0.02, 0.025, 0.03), 0.05, 0.0),
    ("far_headlight", (0.75, 0.8, 0.85), 0.2, 0.0),
    ("far_brakelight", (0.3, 0.0, 0.0), 0.3, 0.0),
    ("far_signallight", (0.5, 0.22, 0.0), 0.3, 0.0),
    ("far_dashboard", (0.02, 0.02, 0.02), 0.5, 0.0),
    # added for the everyday vehicles
    ("chrome", (0.75, 0.75, 0.77), 0.12, 1.0),
    ("steel_grey", (0.2, 0.2, 0.21), 0.5, 0.8),
    ("steel_painted", (0.012, 0.012, 0.013), 0.4, 0.5),
    ("seat_grey", (0.11, 0.11, 0.12), 0.8, 0.0),
    ("seat_tan", (0.3, 0.22, 0.14), 0.7, 0.0),
    ("headliner", (0.35, 0.35, 0.34), 0.9, 0.0),
    ("bedliner", (0.018, 0.018, 0.02), 0.9, 0.0),
    ("amber_lens", (0.75, 0.3, 0.0), 0.2, 0.0),
    ("red_lens", (0.45, 0.01, 0.01), 0.2, 0.0),
    ("clear_lens", (0.7, 0.72, 0.74), 0.08, 0.0),
    ("lamp_bowl", (0.6, 0.6, 0.62), 0.2, 1.0),
    ("white_paint", (0.82, 0.82, 0.8), 0.35, 0.0),
    ("yellow_paint", (0.75, 0.45, 0.01), 0.4, 0.0),
    ("wood_deck", (0.2, 0.13, 0.07), 0.8, 0.0),
    ("mud", (0.07, 0.06, 0.05), 0.95, 0.0),
    ("underbody", (0.012, 0.012, 0.013), 0.85, 0.0),
    ("frit", (0.008, 0.008, 0.009), 0.35, 0.0),
    ("snow", (0.85, 0.87, 0.9), 0.8, 0.0),
    ("safety_orange", (0.8, 0.18, 0.01), 0.5, 0.0),
    ("hazard_yellow", (0.8, 0.6, 0.02), 0.5, 0.0),
    ("aluminium", (0.6, 0.6, 0.62), 0.35, 1.0),
]
PAL_INDEX = {p[0]: i for i, p in enumerate(PALETTE)}


def mat(name):
    """Get (or make) a Blender material by name: one of MATS, or pal_<palette id>."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if name.startswith("pal_"):
        _, col, rough, metal = PALETTE[PAL_INDEX[name[4:]]]
        extra = {}
    else:
        col, rough, metal, extra = MATS[name]
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if "coat" in extra:
        bsdf.inputs["Coat Weight"].default_value = extra["coat"]
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    if "alpha" in extra:
        bsdf.inputs["Alpha"].default_value = extra["alpha"]
        bsdf.inputs["Transmission Weight"].default_value = 0.0
    if "emit" in extra:
        bsdf.inputs["Emission Color"].default_value = (*extra["emit"], 1)
        bsdf.inputs["Emission Strength"].default_value = extra["emit_strength"]
    return m


# ---------------------------------------------------------------- meshes
def new_obj(name, verts, faces, material=None, smooth=True):
    """verts in car space."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([B(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if material:
        me.materials.append(mat(material))
    fix_normals(ob)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def fix_normals(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free(); ob.data.update()


def set_material(ob, material):
    ob.data.materials.clear(); ob.data.materials.append(mat(material))
    for p in ob.data.polygons:
        p.material_index = 0


def boolean(a, b, op, solver="EXACT", keep_b=False):
    """a = a (op) b, in place.  op: 'DIFFERENCE' | 'UNION' | 'INTERSECT'.  Faces cut from b keep b's material.
    If the exact solver hands back next to nothing from a full mesh (it can on a shell it reads as touching itself),
    the cut is run once more with the solver's self-intersection handling on, and that result is kept if it is larger."""
    def run(use_self):
        md = a.modifiers.new("b", "BOOLEAN")
        md.operation = op; md.object = b; md.solver = solver
        try:
            md.material_mode = "TRANSFER"
        except Exception:
            pass
        if use_self:
            md.use_self = True
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(a.evaluated_get(dg))
        a.modifiers.remove(md)
        return me
    n0 = len(a.data.polygons)
    me = run(False)
    lost = len(me.polygons) < 8 if op == "INTERSECT" else len(me.polygons) < 0.5 * n0
    if solver == "EXACT" and n0 > 100 and lost:
        me2 = run(True)
        if len(me2.polygons) > len(me.polygons):
            bpy.data.meshes.remove(me); me = me2
            print(f"[boolean] {op} on {a.name}: plain result had lost the mesh, kept the self-intersection-aware result ({len(me.polygons)} faces)", flush=True)
        else:
            bpy.data.meshes.remove(me2)
    old = a.data; a.data = me; bpy.data.meshes.remove(old)
    if not keep_b:
        bpy.data.objects.remove(b, do_unlink=True)
    return a


def join(objs, name=None):
    """Join objects into the first one (no boolean)."""
    objs = [o for o in objs if o is not None]
    if len(objs) == 1:
        if name: objs[0].name = name
        return objs[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    if name:
        objs[0].name = name
    return objs[0]


def copy(ob, name=None):
    c = ob.copy(); c.data = ob.data.copy(); bpy.context.scene.collection.objects.link(c)
    if name: c.name = name
    return c


def sharpen(ob, angle_deg=32):
    """Smooth shading, with edges sharper than the angle kept crisp."""
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(me)
    lim = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= lim
            if e.link_faces[0].material_index != e.link_faces[1].material_index and e.calc_face_angle(0.0) > math.radians(12):
                e.smooth = False
        else:
            e.smooth = False
    bm.to_mesh(me); bm.free(); me.update()


def volume(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    v = bm.calc_volume(signed=True); bm.free()
    return abs(v)


def is_closed(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    ok = len(bm.faces) > 0 and all(len(e.link_faces) == 2 for e in bm.edges)
    bm.free()
    return ok


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def bvh_of(ob):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    return BVHTree.FromObject(ob, dg)


# ---------------------------------------------------------------- lofts
def ring_from_half(half):
    """half: points from bottom centre (x=0) round the +x side to top centre (x=0). Returns the full closed ring."""
    other = [(-x, y) for (x, y) in half[-2:0:-1]]
    return half + other


def loft(rings_z, rings, cap_front="pole", cap_back="pole"):
    """rings_z: station z values (increasing).  rings: list of [(x, y), ...] with the same count.  Returns verts, faces.
    A cap is 'pole' (fan to the ring's centre) or 'flat' (one n-gon)."""
    n = len(rings[0])
    verts, faces = [], []
    for z, r in zip(rings_z, rings):
        verts += [(x, y, z) for (x, y) in r]
    for i in range(len(rings) - 1):
        a, b = i * n, (i + 1) * n
        for j in range(n):
            k = (j + 1) % n
            faces.append((a + j, a + k, b + k, b + j))
    for idx, kind in ((0, cap_back), (len(rings) - 1, cap_front)):
        base = idx * n
        if kind == "flat":
            faces.append(tuple(range(base, base + n)))
        else:
            cx = 0.0; cy = sum(p[1] for p in rings[idx]) / n
            verts.append((cx, cy, rings_z[idx]))
            c = len(verts) - 1
            for j in range(n):
                faces.append((base + j, base + (j + 1) % n, c))
    return verts, faces


def cap_samples(n, k):
    """Superellipse end rounding: k samples of (u = distance along the cap 0..1, e = scale 1..0)."""
    th = np.linspace(0, math.pi / 2, k + 1)[1:]
    return [(math.sin(t) ** (2 / n), max(math.cos(t), 0.0) ** (2 / n)) for t in th]


def stations(z0, z1, step, knots=()):
    zs = set(np.round(np.arange(z0, z1 + 1e-9, step), 5).tolist()) | {round(k, 5) for k in knots if z0 <= k <= z1}
    zs |= {round(z0, 5), round(z1, 5)}
    return sorted(zs)


# ---------------------------------------------------------------- prisms and projected patches
def chart_to_3d(axis, u, v, a):
    """A point of a chart plane in car space. axis 'x': chart (z, y); 'y': chart (x, z); 'z': chart (x, y)."""
    if axis == "x":
        return (a, v, u)
    if axis == "y":
        return (u, a, v)
    return (u, v, a)


def prism(outline, axis, a0, a1, material=None, name="prism"):
    """A closed prism: the 2-D outline (chart coordinates) pushed along the axis from a0 to a1."""
    n = len(outline)
    verts = [chart_to_3d(axis, u, v, a0) for (u, v) in outline] + [chart_to_3d(axis, u, v, a1) for (u, v) in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for j in range(n):
        k = (j + 1) % n
        faces.append((j, k, n + k, n + j))
    return new_obj(name, verts, faces, material, smooth=False)


def gridded_polygon(outline, h):
    """A flat polygon cut into cells of about h. Returns a bmesh in chart coordinates (u, v, 0)."""
    bm = bmesh.new()
    vs = [bm.verts.new((u, v, 0)) for (u, v) in outline]
    bm.faces.new(vs)
    us = [p[0] for p in outline]; vv = [p[1] for p in outline]
    for axis_i, (lo, hi) in enumerate(((min(us), max(us)), (min(vv), max(vv)))):
        nrm = (1, 0, 0) if axis_i == 0 else (0, 1, 0)
        k = max(1, int(math.ceil((hi - lo) / h)))
        for i in range(1, k):
            c = lo + (hi - lo) * i / k
            co = (c, 0, 0) if axis_i == 0 else (0, c, 0)
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=nrm, dist=1e-6)
    # split long boundary edges so the rim follows the surface as closely as the inside does
    for _ in range(6):
        long = [e for e in bm.edges if e.calc_length() > 1.6 * h]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return bm


def patch(outline, axis, side, bvh, h=0.04, lift=0.0, material=None, name="patch", far=8.0):
    """The piece of a body's skin inside a 2-D outline, found by looking along the axis from outside.
    side: +1 looks from the + end of the axis (towards -), -1 from the other end.  lift moves it off the skin (m)."""
    bm = gridded_polygon(outline, h)
    d = {"x": Vector((-side, 0, 0)), "y": Vector((0, -side, 0)), "z": Vector((0, 0, -side))}[axis]
    dB = Vector(B(d))
    dead = []; hits = []
    ax_i = {"x": 0, "y": 1, "z": 2}[axis]
    for v in bm.verts:
        uv = (v.co.x, v.co.y)
        p = chart_to_3d(axis, uv[0], uv[1], side * far)
        hit, nrm, _, _ = bvh.ray_cast(Vector(B(p)), dB)
        if hit is None:
            dead.append((v, uv)); continue
        if nrm.dot(dB) > 0:
            nrm = -nrm
        hits.append(unB(hit)[ax_i])
        v.co = hit + nrm * lift
    if dead and hits:
        # a ray that missed (the outline pokes past the body's edge): snap that corner to the nearest skin instead of
        # dropping it, so the patch stays one clean sheet
        mid = sum(hits) / len(hits)
        for v, uv in dead:
            p = chart_to_3d(axis, uv[0], uv[1], mid)
            loc, nrm, _, _ = bvh.find_nearest(Vector(B(p)))
            if nrm.dot(dB) > 0:
                nrm = -nrm
            v.co = loc + nrm * lift
    elif dead:
        bmesh.ops.delete(bm, geom=[d[0] for d in dead], context="VERTS")
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if material:
        me.materials.append(mat(material))
    # face normals must point back at the viewer
    bm = bmesh.new(); bm.from_mesh(me)
    for f in bm.faces:
        if f.normal.dot(dB) > 0:
            f.normal_flip()
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return ob


def thicken(ob, inward, outward, axis, side):
    """Turn a skin patch into a closed solid reaching `inward` below and `outward` above the skin, measured along the
    chart axis (so it can never fold over itself, however the skin curves)."""
    d = {"x": Vector((side, 0, 0)), "y": Vector((0, side, 0)), "z": Vector((0, 0, side))}[axis]
    dB = Vector(B(d))
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts:
        v.co += dB * outward
    res = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co -= dB * (inward + outward)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()
    return ob


def box(lo, hi, material=None, name="box"):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return new_obj(name, v, f, material, smooth=False)


def cylinder_x(cx_lo, cx_hi, cy, cz, r, seg=40, material=None, name="cyl"):
    """A closed cylinder whose axis runs along x."""
    verts, faces = [], []
    for x in (cx_lo, cx_hi):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((x, cy + r * math.sin(a), cz + r * math.cos(a)))
    faces.append(tuple(range(seg))); faces.append(tuple(range(2 * seg - 1, seg - 1, -1)))
    for i in range(seg):
        k = (i + 1) % seg
        faces.append((i, k, seg + k, seg + i))
    return new_obj(name, verts, faces, material, smooth=False)


def bevel(ob, width, segments=2, angle_deg=40):
    md = ob.modifiers.new("bev", "BEVEL")
    md.width = width; md.segments = segments; md.limit_method = "ANGLE"; md.angle_limit = math.radians(angle_deg)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
    return ob


def rounded_box(lo, hi, r, material=None, name="rbox", segments=2):
    return bevel(box(lo, hi, material, name), r, segments, 80)


def subsurf(ob, levels=2):
    md = ob.modifiers.new("ss", "SUBSURF"); md.levels = levels; md.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def decimate(ob, ratio):
    md = ob.modifiers.new("dec", "DECIMATE"); md.ratio = ratio
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
    return ob


def mirror_x(ob, name=None):
    """A mirrored copy across the car's centre plane."""
    c = copy(ob, name)
    bm = bmesh.new(); bm.from_mesh(c.data)
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(c.data); bm.free(); c.data.update()
    return c


# ---------------------------------------------------------------- look at it
def render(path, view="front34", size=(960, 600), samples=24, target=(0, 0.9, 0), dist=9.0, ground=True, hide=()):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.device = "CPU"
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 88
    sc.render.filepath = path
    sc.view_settings.view_transform = "Standard"
    # winter daylight: pale sky, low sun
    w = bpy.data.worlds.get("W") or bpy.data.worlds.new("W")
    sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground"); out = nt.nodes.new("ShaderNodeOutputWorld")
    grad = nt.nodes.new("ShaderNodeTexGradient"); tc = nt.nodes.new("ShaderNodeTexCoord"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, math.radians(-90), 0)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.75, 0.8, 0.9, 1)
    ramp.color_ramp.elements[1].position = 0.9; ramp.color_ramp.elements[1].color = (0.25, 0.42, 0.8, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    for o in [o for o in bpy.data.objects if o.name.startswith("_rig")]:
        bpy.data.objects.remove(o, do_unlink=True)
    sun = bpy.data.objects.new("_rig_sun", bpy.data.lights.new("_rig_sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.2; sun.data.angle = math.radians(2); sun.data.color = (1.0, 0.96, 0.9)
    sun.rotation_euler = (math.radians(62), 0, math.radians(-40))
    if ground:
        me = bpy.data.meshes.new("_rig_ground"); s = 60
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new("_rig_ground", me); sc.collection.objects.link(g)
        gm = bpy.data.materials.get("_ground") or bpy.data.materials.new("_ground"); gm.use_nodes = True
        b = gm.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.62, 0.64, 0.68, 1); b.inputs["Roughness"].default_value = 0.85
        me.materials.append(gm)
    views = {
        "front34": (-0.62, 0.30, 0.72), "rear34": (0.62, 0.30, -0.72), "side": (1, 0.12, 0.02), "front": (0.02, 0.15, 1),
        "rear": (0.02, 0.2, -1), "top": (0.02, 1, 0.02), "high34": (-0.55, 0.62, 0.6), "low34": (-0.7, 0.1, 0.7), "sideR": (-1, 0.12, 0.02),
        "rear34L": (-0.62, 0.3, -0.72),
    }
    d = Vector(views[view]).normalized() if isinstance(view, str) else Vector(view).normalized()
    cam = bpy.data.objects.new("_rig_cam", bpy.data.cameras.new("_rig_cam")); sc.collection.objects.link(cam)
    cam.data.lens = 50
    cam.location = Vector(B(Vector(target) + d * dist))
    look = Vector(B(target)) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    for o in hide:
        o.hide_render = True
    bpy.ops.render.render(write_still=True)
    for o in hide:
        o.hide_render = False
