"""Turn a built vehicle into game files: second UV set + baked shading, three levels of detail, glTF files.

The node names and their meaning are the same as the concept car already in the library:
  body, door_l, door_r, steering > steering_spin, wheel_xx > wheel_xx_spin (+ wheel_xx_caliper)
Every named node carries its mesh on a child called <name>_mesh.
"""
import os, json, math, subprocess
from core import *

AO_SIZE = 1024


def _select(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def add_uv_sets(objs):
    """First UV set: left for the palette. Second ("AO"): every face has its own place, shared by all the objects."""
    for o in objs:
        me = o.data
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVMap"); me.uv_layers.new(name="AO")
        me.uv_layers.active = me.uv_layers["AO"]; me.uv_layers["AO"].active_render = True
    _select(objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015, area_weight=0.0, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
    except Exception as e:
        print("pack_islands:", e)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake_ao(objs, image, occluders=(), samples=24, distance=1.2):
    """Bake ambient occlusion for objs into the image (second UV set). Only objs and occluders take part."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.bake_type = "AO"
    try:
        sc.world.light_settings.distance = distance
    except Exception:
        pass
    part = set(objs) | set(occluders)
    was = {}
    for o in bpy.data.objects:
        was[o.name] = o.hide_render
        o.hide_render = o not in part
    for o in objs:
        for m in o.data.materials:
            nt = m.node_tree
            node = nt.nodes.get("_bake") or nt.nodes.new("ShaderNodeTexImage")
            node.name = "_bake"; node.image = image
            for n in nt.nodes:
                n.select = False
            node.select = True; nt.nodes.active = node
    _select(objs)
    bpy.ops.object.bake(type="AO", margin=6, use_clear=False)
    for o in bpy.data.objects:
        o.hide_render = was.get(o.name, False)


def to_palette(ob, far=False):
    """Merge the pal_* materials of a mesh into one material "palette", pointing the first UV set at each colour's
    square in the strip. With far=True glass and lamps also become palette colours (one draw call fewer each)."""
    me = ob.data
    names = [m.name for m in me.materials]
    FAR = {"glass": "far_glass", "headlight": "far_headlight", "brakelight": "far_brakelight", "signallight": "far_signallight", "beacon": "amber_lens"}
    uv = me.uv_layers["UVMap"].data
    order, remap, new_index = [], {}, []
    n = len(PALETTE)
    for p in me.polygons:
        nm = names[p.material_index]
        if far and nm in FAR:
            nm = "pal_" + FAR[nm]
        if nm.startswith("pal_"):
            u = (PAL_INDEX[nm[4:]] + 0.5) / n
            for li in p.loop_indices:
                uv[li].uv = (u, 0.5)
            nm = "palette"
        else:
            for li in p.loop_indices:
                uv[li].uv = (0.0, 0.0)
        if nm not in remap:
            remap[nm] = len(order); order.append(nm)
        new_index.append(remap[nm])
    me.materials.clear()                                   # note: this resets every face to slot 0
    for nm in order:
        m = bpy.data.materials.get(nm)
        if m is None:
            m = bpy.data.materials.new(nm); m.use_nodes = True
        me.materials.append(m)
    me.polygons.foreach_set("material_index", new_index)
    me.update()


def drop_materials(ob, names):
    """Delete the faces that use any of the named materials (cabin walls and fittings, for the distant versions)."""
    me = ob.data
    idx = {i for i, m in enumerate(me.materials) if m.name in names}
    bm = bmesh.new(); bm.from_mesh(me)
    dead = [f for f in bm.faces if f.material_index in idx]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(me); bm.free(); me.update()


def node(name, location=(0, 0, 0), rotation=None, parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = Vector(B(location))
    if rotation is not None:
        e.rotation_euler = rotation
    if parent is not None:
        e.parent = parent
    bpy.context.view_layer.update()
    if parent is not None:
        e.matrix_parent_inverse = parent.matrix_world.inverted()
        e.location = Vector(B(location)); bpy.context.view_layer.update()
    return e


def hang(mesh_ob, parent, name):
    """Put a mesh under a named node as <name>_mesh, without moving it."""
    bpy.context.view_layer.update()
    mw = mesh_ob.matrix_world.copy()
    mesh_ob.name = name + "_mesh"; mesh_ob.data.name = name + "_mesh"
    mesh_ob.parent = parent
    mesh_ob.matrix_parent_inverse = parent.matrix_world.inverted()
    mesh_ob.matrix_world = mw
    return mesh_ob


def bake_transform(ob):
    """Apply an object's own transform to its vertices (so moving it later starts from identity)."""
    bpy.context.view_layer.update()
    me = ob.data; me.transform(ob.matrix_world); ob.matrix_world = Matrix.Identity(4) if False else ob.matrix_world
    from mathutils import Matrix as M
    ob.matrix_world = M.Identity(4)
    me.update()


def export_glb(path, roots):
    objs = []
    def walk(o):
        objs.append(o)
        for c in o.children:
            walk(c)
    for r in roots:
        walk(r)
    for o in objs:
        if o.type == "MESH":
            o.data.validate(verbose=False); o.data.update()
    _select(objs, roots[0])
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="NONE",
                              export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False,
                              export_extras=False)
    return path
