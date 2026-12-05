"""Common last stage for every vehicle: unwrap, bake shading, make three levels of detail, export, describe."""
import os, json, math, subprocess, hashlib
from core import *
from finish import *
from parts import *
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
INTERIOR = {"pal_interior_dark", "pal_headliner", "pal_seat_grey", "pal_seat_tan", "pal_floor_mat"}


def _place_wheels(spin, cal, wheel_pos, with_cal=True):
    out = {}
    for name, (x, y, z) in wheel_pos.items():
        left = x > 0
        s = copy(spin, name + "_s") if left else mirror_x(spin, name + "_s")
        s.location = Vector(B((x, y, z)))
        c = None
        if with_cal and cal is not None:
            c = copy(cal, name + "_c") if left else mirror_x(cal, name + "_c")
            c.location = Vector(B((x, y, z)))
        out[name] = (s, c)
    return out


def _facts(ob_list):
    lo = [1e9] * 3; hi = [-1e9] * 3
    bpy.context.view_layer.update()
    for o in ob_list:
        for v in o.data.vertices:
            p = unB(o.matrix_world @ v.co)
            for i in range(3):
                lo[i] = min(lo[i], p[i]); hi[i] = max(hi[i], p[i])
    return lo, hi


def package(vid, P, out_dir, previews=("front34", "rear34", "side")):
    """P: body, door_l, door_pivot (x, y, z of the left hinge), sw, sw_centre, sw_tilt (radians), spin, cal,
    wheel_pos {name: (x, y, z)}, plus anything else for the description (passed through as P['meta'])."""
    os.makedirs(out_dir, exist_ok=True)
    body, door_l, sw, spin, cal = P["body"], P["door_l"], P["sw"], P["spin"], P.get("cal")
    extra_wheels = P.get("extra_wheels", {})                    # e.g. inner twin wheels: {name: (x, y, z)} joined into the axle's node
    base = [o for o in (body, door_l, sw, spin, cal) if o is not None]
    for o in base:
        o.name = "_src_" + o.name; o.data.name = o.name
    add_uv_sets(base)
    img = bpy.data.images.new("ao", AO_SIZE, AO_SIZE, alpha=False, float_buffer=False)
    img.generated_color = (1, 1, 1, 1)
    # occluders for the body bake
    occ_door = mirror_x(door_l, "_occ_door") if door_l is not None else None
    occ_wheels = _place_wheels(spin, None, {**P["wheel_pos"], **extra_wheels}, with_cal=False)
    occ = [w[0] for w in occ_wheels.values()] + ([occ_door] if occ_door else [])
    sw.rotation_euler = (Matrix.Rotation(P["sw_tilt"], 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")).to_euler()
    sw.location = Vector(B(P["sw_centre"]))
    bake_ao([o for o in (body, door_l, sw) if o is not None], img, occluders=occ, samples=P.get("ao_samples", 20))
    bake_ao([o for o in (spin, cal) if o is not None], img, samples=P.get("ao_samples", 20))
    for o in occ:
        bpy.data.objects.remove(o, do_unlink=True)
    ao_png = os.path.join(out_dir, "ao.png")
    img.filepath_raw = ao_png; img.file_format = "PNG"; img.save()
    sw.rotation_euler = (0, 0, 0); sw.location = (0, 0, 0)

    facts = {"id": vid, "lods": []}
    door_pivot = P.get("door_pivot")

    def build_level(level):
        b = copy(body, "b")
        dl = copy(door_l, "dl") if door_l is not None else None
        dr = mirror_x(door_l, "dr") if door_l is not None else None
        s = copy(spin, "s"); c = copy(cal, "c") if cal is not None else None
        st = copy(sw, "st")
        roots = []
        if level == 0:
            wheels = _place_wheels(s, c, P["wheel_pos"])
            twins = _place_wheels(s, None, extra_wheels, with_cal=False)
            for o in [b, dl, dr, st] + [x for w in wheels.values() for x in w if x] + [t[0] for t in twins.values()]:
                if o is not None:
                    to_palette(o)
            nb = node("body"); hang(b, nb, "body"); roots.append(nb)
            if dl is not None:
                for nm, o, sx in (("door_l", dl, 1), ("door_r", dr, -1)):
                    nd = node(nm, (sx * door_pivot[0], door_pivot[1], door_pivot[2])); hang(o, nd, nm); roots.append(nd)
            ns = node("steering", P["sw_centre"], (Matrix.Rotation(P["sw_tilt"], 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")).to_euler())
            nss = node("steering_spin", P["sw_centre"], parent=ns)
            nss.matrix_world = ns.matrix_world.copy()
            st.matrix_world = ns.matrix_world.copy(); hang(st, nss, "steering_spin"); roots.append(ns)
            for nm, (ws, wc) in wheels.items():
                pos = P["wheel_pos"][nm]
                nw = node(nm, pos); nsp = node(nm + "_spin", pos, parent=nw)
                # twin wheels on the same axle end ride with this one
                mates = [twins[k][0] for k in twins if k.startswith(nm)]
                if mates:
                    ws = join([ws] + mates)
                    bpy.context.view_layer.update()
                    # the joined mesh keeps the first wheel's origin
                hang(ws, nsp, nm + "_spin")
                if wc is not None:
                    nc = node(nm + "_caliper", pos, parent=nw); hang(wc, nc, nm + "_caliper")
                roots.append(nw)
            bpy.data.objects.remove(s, do_unlink=True)
            if c is not None: bpy.data.objects.remove(c, do_unlink=True)
            use = "the vehicle being driven, or seen from a few metres"
        elif level == 1:
            parts = [b] + [o for o in (dl, dr) if o is not None]
            b = join(parts, "b")
            drop_materials(b, INTERIOR)
            to_palette(b, far=True)
            decimate(b, P.get("lod1_ratio", 0.42)); sharpen(b, 40)
            decimate(s, 0.3); to_palette(s, far=True); sharpen(s, 40)
            wheels = _place_wheels(s, None, {**P["wheel_pos"]}, with_cal=False)
            twins = _place_wheels(s, None, extra_wheels, with_cal=False)
            nb = node("body"); hang(b, nb, "body"); roots.append(nb)
            for nm, (ws, _) in wheels.items():
                mates = [twins[k][0] for k in twins if k.startswith(nm)]
                if mates:
                    ws = join([ws] + mates)
                nw = node(nm, P["wheel_pos"][nm]); hang(ws, nw, nm); roots.append(nw)
            for o in (s, c, st):
                if o is not None: bpy.data.objects.remove(o, do_unlink=True)
            use = "parked and passing vehicles at middle distance (about 12 to 40 metres)"
        else:
            decimate(s, 0.12)
            wheels = _place_wheels(s, None, {**P["wheel_pos"], **extra_wheels}, with_cal=False)
            parts = [b] + [o for o in (dl, dr) if o is not None]
            b = join(parts, "b")
            drop_materials(b, INTERIOR | {"pal_underbody", "pal_mechanical", "pal_steel_grey"})
            decimate(b, P.get("lod2_ratio", 0.10))
            for w in wheels.values():
                w[0].data.transform(w[0].matrix_world); w[0].matrix_world = Matrix.Identity(4)
            b = join([b] + [w[0] for w in wheels.values()], "b")
            to_palette(b, far=True); sharpen(b, 45)
            nb = node("body"); hang(b, nb, "body"); roots.append(nb)
            for o in (s, c, st):
                if o is not None: bpy.data.objects.remove(o, do_unlink=True)
            use = "far vehicles (beyond about 40 metres)"
        raw = os.path.join(out_dir, f"{vid}_lod{level}.raw.glb")
        export_glb(raw, roots)
        meshes = []
        def walk(o):
            if o.type == "MESH": meshes.append(o)
            for ch in o.children: walk(ch)
        for r in roots: walk(r)
        lo, hi = _facts(meshes)
        tris = sum(tri_count(m) for m in meshes)
        facts["lods"].append({"level": level, "use": use, "raw": raw, "triangles_blender": tris, "bounds": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]}})
        # clear this level's objects
        def kill(o):
            for ch in list(o.children): kill(ch)
            bpy.data.objects.remove(o, do_unlink=True)
        for r in roots: kill(r)

    for level in (0, 1, 2):
        build_level(level)
    facts["meta"] = P.get("meta", {})
    facts["wheel_pos"] = P["wheel_pos"]; facts["door_pivot"] = door_pivot
    facts["sw_centre"] = P["sw_centre"]; facts["sw_tilt"] = P["sw_tilt"]
    json.dump(facts, open(os.path.join(out_dir, "facts.json"), "w"), indent=1)
    return facts


def package_shell(vid, body, out_dir):
    """A build-stage model for the plant floor: the welded body with its doors hung, as ONE static mesh with ONE
    material (paint1), baked shading and two levels of detail. The game tints paint1: bare metal for the body in
    white, the car's colour after the paint shop."""
    os.makedirs(out_dir, exist_ok=True)
    body.name = "_src_shell"; body.data.name = body.name
    add_uv_sets([body])
    img = bpy.data.images.new("ao", AO_SIZE, AO_SIZE, alpha=False, float_buffer=False)
    img.generated_color = (1, 1, 1, 1)
    bake_ao([body], img, samples=20)
    img.filepath_raw = os.path.join(out_dir, "ao.png"); img.file_format = "PNG"; img.save()
    facts = {"id": vid, "lods": []}
    for level, ratio, use in ((0, 1.0, "a body on the line seen from a few metres"),
                              (1, 0.22, "bodies on the line seen from across the hall (beyond about 12 metres)")):
        b = copy(body, "b")
        if ratio < 1:
            decimate(b, ratio); sharpen(b, 40)
        to_palette(b)
        nb = node("body"); hang(b, nb, "body")
        raw = os.path.join(out_dir, f"{vid}_lod{level}.raw.glb")
        export_glb(raw, [nb])
        lo, hi = _facts([b])
        facts["lods"].append({"level": level, "use": use, "raw": raw, "triangles_blender": tri_count(b),
                              "bounds": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]}})
        bpy.data.objects.remove(b, do_unlink=True); bpy.data.objects.remove(nb, do_unlink=True)
    json.dump(facts, open(os.path.join(out_dir, "facts.json"), "w"), indent=1)
    return facts
