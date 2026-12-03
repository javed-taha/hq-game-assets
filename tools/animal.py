"""Animals from a stick skeleton: a smooth body (Blender's Skin modifier), a rig, colour painted by rule,
and motion clips whose feet are placed on the ground by inverse kinematics and then baked to the bones.

Usage: python animal.py <id> look | pack
Car space is used throughout (x left, y up, z forward, metres); B() converts to Blender on the way in.
"""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
from mathutils import Quaternion

FPS = 30


def ellipsoid(centre, radii, material=None, seg=10, rings=6, name="blob", rot_x=0.0):
    verts, faces = [], []
    cx, cy, cz = centre; rx, ry, rz = radii
    ca, sa = math.cos(rot_x), math.sin(rot_x)
    def put(x, y, z):
        y, z = y * ca - z * sa, y * sa + z * ca
        verts.append((cx + x, cy + y, cz + z))
    put(0, ry, 0)
    for i in range(1, rings):
        t = math.pi * i / rings
        for j in range(seg):
            p = 2 * math.pi * j / seg
            put(rx * math.sin(t) * math.cos(p), ry * math.cos(t), rz * math.sin(t) * math.sin(p))
    put(0, -ry, 0)
    for j in range(seg):
        faces.append((0, 1 + j, 1 + (j + 1) % seg))
    for i in range(rings - 2):
        a = 1 + i * seg; b = a + seg
        for j in range(seg):
            k = (j + 1) % seg
            faces.append((a + j, b + j, b + k, a + k))
    last = len(verts) - 1; a = 1 + (rings - 2) * seg
    for j in range(seg):
        faces.append((last, a + (j + 1) % seg, a + j))
    return new_obj(name, verts, faces, material)


class Animal:
    def __init__(self, S):
        self.S = S
        reset()
        bpy.context.scene.render.fps = FPS; bpy.context.scene.render.fps_base = 1.0
        self.J = dict(S["joints"])
        self.E = list(S["edges"])
        R = dict(S["radii"])
        side = S.get("mirror", ())                              # joint-name prefixes that exist on both sides
        for n in list(self.J):
            if n.startswith(side):
                x, y, z = self.J[n]; self.J[n + "_r"] = (-x, y, z); R[n + "_r"] = R[n]
        for a, b in list(self.E):
            if b.startswith(side):
                self.E.append((a + "_r" if a.startswith(side) else a, b + "_r"))
        # bones that carry rigid parts only (wings): in the rig, not in the skin
        self.XE = list(S.get("bone_edges", []))
        for a, b in list(self.XE):
            if b.startswith(side):
                self.XE.append((a + "_r" if a.startswith(side) else a, b + "_r"))
        self.R = R
        self.root_joint = S["root"]
        self._body(); self._rig(); self._weights(self.body)
        self.clips = []

    # ---- mesh
    def _body(self):
        used = {n for e in self.E for n in e}
        names = [n for n in self.J if n in used]
        me = bpy.data.meshes.new("sk")
        me.from_pydata([B(self.J[n]) for n in names], [(names.index(a), names.index(b)) for a, b in self.E], []); me.update()
        ob = bpy.data.objects.new("sk", me); bpy.context.scene.collection.objects.link(ob)
        ob.modifiers.new("skin", "SKIN")
        for i, sv in enumerate(me.skin_vertices[0].data):
            sv.radius = self.R[names[i]]; sv.use_root = (names[i] == self.root_joint)
        ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = self.S.get("subdiv", 2); ss.render_levels = ss.levels
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        body = bpy.data.objects.new("body", bpy.data.meshes.new_from_object(ob.evaluated_get(dg)))
        bpy.context.scene.collection.objects.link(body)
        bpy.data.objects.remove(ob, do_unlink=True)
        for p in body.data.polygons:
            p.use_smooth = True
        # stand it on the ground: the smoothing shrinks the paws a little, so measure and drop the whole animal
        low = min(v.co.z for v in body.data.vertices)
        for v in body.data.vertices:
            v.co.z -= low
        self.J = {n: (x, y - low, z) for n, (x, y, z) in self.J.items()}
        self.body = body

    def skin_at(self, origin, direction):
        """Where a ray from a point (car space) first meets the body, and the outward direction there."""
        if getattr(self, "_bvh", None) is None:
            self._bvh = bvh_of(self.body)
        hit, nrm, _, _ = self._bvh.ray_cast(Vector(B(origin)), Vector(B(direction)).normalized())
        if hit is None:
            return None, None
        d = Vector(B(direction))
        if nrm.dot(d) > 0:
            nrm = -nrm
        return Vector(unB(hit)), Vector(unB(nrm))

    def stud(self, origin, direction, radii, bone, sink=0.3, rot_x=0.0, seg=8, rings=5):
        """Set a small rounded part into the skin where the ray lands (an eye, a nose): returns its centre."""
        hit, nrm = self.skin_at(origin, direction)
        if hit is None:
            return None
        c = hit - nrm * (min(radii) * sink)
        self.marks = getattr(self, "marks", [])
        self.add_part(ellipsoid(tuple(c), radii, name="stud", seg=seg, rings=rings, rot_x=rot_x), bone)
        return c

    def tip(self, direction, half_width=0.03):
        """The body's furthest point along a direction (car space), near the centre line: where a nose or beak goes."""
        d = Vector(direction).normalized(); best = None
        for v in self.body.data.vertices:
            p = Vector(unB(v.co))
            if abs(p.x) <= half_width and (best is None or p.dot(d) > best.dot(d)):
                best = p
        return best

    # ---- rig: one bone per skeleton edge, named after the joint it ends at
    def _rig(self):
        ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad); bpy.context.scene.collection.objects.link(arm)
        bpy.context.view_layer.objects.active = arm; arm.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        eb = ad.edit_bones
        rj = Vector(B(self.J[self.root_joint]))
        root = eb.new("root"); root.head = rj; root.tail = rj + Vector((0, 0, 0.06))
        children = {}
        for a, b in self.E + self.XE:
            children.setdefault(a, []).append(b)
        order = []; stack = [self.root_joint]
        while stack:
            a = stack.pop()
            for b in children.get(a, []):
                order.append((a, b)); stack.append(b)
        for a, b in order:
            e = eb.new(b); e.head = Vector(B(self.J[a])); e.tail = Vector(B(self.J[b]))
            e.parent = eb["root"] if a == self.root_joint else eb[a]; e.use_connect = False
        bpy.ops.object.mode_set(mode="OBJECT")
        self.arm = arm; self.bones = [b for _, b in order]
        self.parent_of = {b: a for a, b in order}

    def _weights(self, ob, only=None):
        """Weight each vertex to its nearest bones (inverse distance to the fourth power, three bones at most)."""
        skinned = {b for _, b in self.E}
        segs = [(b, Vector(B(self.J[self.parent_of[b]])), Vector(B(self.J[b]))) for b in self.bones if b in skinned]
        for b in self.bones + ["root"]:
            if b not in ob.vertex_groups:
                ob.vertex_groups.new(name=b)
        for v in ob.data.vertices:
            if only:
                ob.vertex_groups[only].add([v.index], 1.0, "REPLACE"); continue
            ds = []
            for name, h, t in segs:
                d = t - h; L2 = d.length_squared
                u = max(0.0, min(1.0, (v.co - h).dot(d) / L2)) if L2 > 0 else 0.0
                ds.append(((v.co - (h + d * u)).length, name))
            ds.sort()
            top = ds[:3]
            ws = [1.0 / (d + 1e-4) ** 4 for d, _ in top]; s = sum(ws)
            for (d, name), w in zip(top, ws):
                if w / s > 0.02:
                    ob.vertex_groups[name].add([v.index], w / s, "REPLACE")
        if "rig" not in [m.name for m in ob.modifiers]:
            md = ob.modifiers.new("rig", "ARMATURE"); md.object = self.arm
        ob.parent = self.arm

    def add_part(self, ob, bone):
        """A rigid extra (ear, eye, beak) that rides on one bone; joined into the body."""
        self._weights(ob, only=bone)
        for m in list(ob.modifiers):
            ob.modifiers.remove(m)
        join([self.body, ob], "body")

    def paint(self, fn):
        """fn(position in car space) -> linear (r, g, b). Stored as the vertex colour 'Col'."""
        me = self.body.data
        col = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for v in me.vertices:
            c = fn(Vector(unB(v.co)), v.index)
            col.data[v.index].color = (c[0], c[1], c[2], 1.0)
        me.color_attributes.active_color = col
        try:
            me.color_attributes.render_color_index = list(me.color_attributes).index(col)
        except Exception:
            pass
        m = bpy.data.materials.new("fur"); m.use_nodes = True
        nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = self.S.get("roughness", 0.9)
        a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"
        nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
        me.materials.clear(); me.materials.append(m)

    # ---- motion
    def setup_ik(self, legs):
        """legs: {leg name: (paw bone, chain length)}. An empty at each paw joint drives the leg."""
        self.legs = {}
        for name, (bone, chain) in legs.items():
            e = bpy.data.objects.new("ik_" + name, None); bpy.context.scene.collection.objects.link(e)
            e.location = Vector(B(self.J[bone]))
            c = self.arm.pose.bones[bone].constraints.new("IK"); c.target = e; c.chain_count = chain; c.iterations = 200
            self.legs[name] = (e, Vector(self.J[bone]))

    def _rest(self, bone):
        return self.arm.data.bones[bone].matrix_local.to_3x3()

    def rot(self, bone, frame, pitch=0.0, yaw=0.0, roll=0.0):
        """Turn a bone from its rest pose: pitch about the side axis (x, nose-up positive), yaw about up (y, left positive), roll about forward (z)."""
        q = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), -pitch) @ Quaternion((0, -1, 0), roll)      # in Blender axes: up = z, side = x, forward = -y
        R = self._rest(bone)
        ql = (R.inverted() @ q.to_matrix() @ R).to_quaternion()
        pb = self.arm.pose.bones[bone]; pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = ql
        pb.keyframe_insert("rotation_quaternion", frame=frame)

    def rot_steps(self, bone, frame, steps):
        """Turn a bone from its rest pose by a list of (axis in car space, angle) turns, applied in order."""
        q = Quaternion()
        for axis, angle in steps:
            q = Quaternion(Vector(B(axis)), angle) @ q
        R = self._rest(bone)
        pb = self.arm.pose.bones[bone]; pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (R.inverted() @ q.to_matrix() @ R).to_quaternion()
        pb.keyframe_insert("rotation_quaternion", frame=frame)

    def move_root(self, frame, dx=0.0, dy=0.0, dz=0.0, pitch=0.0, yaw=0.0, roll=0.0):
        R = self._rest("root")
        pb = self.arm.pose.bones["root"]
        pb.location = R.inverted() @ Vector(B((dx, dy + getattr(self, "_lift", 0.0), dz)))
        pb.keyframe_insert("location", frame=frame)
        self.rot("root", frame, pitch, yaw, roll)

    def paw(self, leg, frame, dy=0.0, dz=0.0, dx=0.0):
        e, p0 = self.legs[leg]
        e.location = Vector(B((p0.x + dx, p0.y + dy + getattr(self, "_lift", 0.0), p0.z + dz)))
        e.keyframe_insert("location", frame=frame)

    def clip(self, name, seconds, fn, speed=0.0, loop=True):
        """fn(self, frame, t) keys one frame (t runs 0..1 over the clip). The result is baked to plain bone rotations.
        If any part of the body dips below the ground during the clip, the whole clip is raised by that much and baked again,
        so no frame ever has a foot through the floor."""
        n = int(round(seconds * FPS))
        arm = self.arm
        self._lift = 0.0
        for attempt in range(3):
            for f in range(n + 1):
                fn(self, f, f / n)
            bpy.context.scene.frame_start = 0; bpy.context.scene.frame_end = n
            bpy.ops.object.select_all(action="DESELECT")
            arm.select_set(True); bpy.context.view_layer.objects.active = arm
            bpy.ops.object.mode_set(mode="POSE"); bpy.ops.pose.select_all(action="SELECT")
            ctrl = arm.animation_data.action
            bpy.ops.nla.bake(frame_start=0, frame_end=n, only_selected=False, visual_keying=True, clear_constraints=False, use_current_action=False, bake_types={"POSE"})
            bpy.ops.object.mode_set(mode="OBJECT")
            baked = arm.animation_data.action; baked.name = name
            low = 1e9
            for f in range(0, n + 1):
                bpy.context.scene.frame_set(f)
                dg = bpy.context.evaluated_depsgraph_get()
                ev = self.body.evaluated_get(dg); m = ev.to_mesh()
                low = min(low, min((ev.matrix_world @ v.co).z for v in m.vertices)); ev.to_mesh_clear()
            # clear the controls
            arm.animation_data.action = None
            if ctrl and ctrl != baked:
                bpy.data.actions.remove(ctrl)
            for e, _ in self.legs.values():
                if e.animation_data and e.animation_data.action:
                    a = e.animation_data.action; e.animation_data.action = None; bpy.data.actions.remove(a)
            for pb in arm.pose.bones:
                pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
            for leg, (e, p0) in self.legs.items():
                e.location = Vector(B(p0))
            if low >= -0.0005 or attempt == 2:
                break
            bpy.data.actions.remove(baked)
            self._lift += -low + 0.0005
        self.clips.append({"name": name, "seconds": round(n / FPS, 3), "frames": n, "loop": loop, "speed_m_s": round(speed, 3), "lowest_point_m": round(low, 4), "raised_by_m": round(self._lift, 4)})
        self._lift = 0.0
        self._baked = getattr(self, "_baked", []) + [baked]
        return baked

    def finish_clips(self):
        arm = self.arm
        for pb in arm.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
        if arm.animation_data is None:
            arm.animation_data_create()
        for a in self._baked:
            tr = arm.animation_data.nla_tracks.new(); tr.name = a.name
            st = tr.strips.new(a.name, 0, a); st.name = a.name
            tr.mute = True
        arm.animation_data.action = None

    def show(self, clip_index, frame):
        arm = self.arm
        a = self._baked[clip_index]
        arm.animation_data.action = a
        try:
            arm.animation_data.action_slot = a.slots[0]
        except Exception:
            pass
        bpy.context.scene.frame_set(frame)

    def export(self, path):
        bpy.ops.object.select_all(action="DESELECT")
        for o in (self.arm, self.body):
            o.select_set(True)
        bpy.context.view_layer.objects.active = self.arm
        self.arm.animation_data.action = None
        kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_skins=True, export_animations=True,
                  export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_materials="EXPORT", export_image_format="NONE",
                  export_cameras=False, export_lights=False, export_morph=False, export_extras=False, export_def_bones=False)
        try:
            bpy.ops.export_scene.gltf(export_vertex_color="ACTIVE", export_all_vertex_colors=False, **kw)
        except TypeError:
            bpy.ops.export_scene.gltf(**kw)
        return path


def gait_paw(u, duty, stride, lift):
    """Where a paw is in its cycle (u in 0..1): returns (dz, dy) from its rest place. On the ground it moves straight back at constant speed."""
    if u < duty:
        return stride / 2 - stride * (u / duty), 0.0
    s = (u - duty) / (1 - duty)
    ease = 0.5 - 0.5 * math.cos(math.pi * s)
    return -stride / 2 + stride * ease, lift * math.sin(math.pi * s)
