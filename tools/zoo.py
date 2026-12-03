"""The animals. Usage: python zoo.py <id> look | pack"""
import sys, os, math, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from animal import *

S2 = math.sin; C2 = math.cos; TAU = 2 * math.pi
EYE, DARK = (0.006, 0.005, 0.004), (0.02, 0.015, 0.012)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def fleck(p, amount=0.06, scale=90.0):
    """A little unevenness so a coat does not look like plastic."""
    h = math.sin(p.x * scale * 1.3 + p.y * scale * 0.7) * math.sin(p.z * scale + p.y * scale * 1.9) * math.sin(p.x * scale * 0.5 - p.z * scale * 1.7)
    return 1.0 + amount * h


def near(p, c, r):
    return c is not None and (p - c).length < r


def nearx(p, c, r):
    """Same, for a part that exists on both sides."""
    return c is not None and (Vector((abs(p.x), p.y, p.z)) - Vector((abs(c.x), c.y, c.z))).length < r


def quad_gait(A, f, t, stride, duty, lift, phases, bob=0.006, nod=0.04, wag=0.2, pitch0=0.0, pitch_amp=0.01, tail=("tail1", "tail2"), nod_bones=("neck",)):
    for leg, ph in phases.items():
        dz, dy = gait_paw((t + ph) % 1.0, duty, stride, lift)
        A.paw(leg, f, dy=dy, dz=dz)
    A.move_root(f, dy=-bob + bob * C2(2 * TAU * t), roll=0.025 * S2(TAU * t), pitch=pitch0 + pitch_amp * S2(2 * TAU * t))
    for b in nod_bones:
        A.rot(b, f, pitch=-nod * C2(2 * TAU * t))
    for i, b in enumerate(tail):
        A.rot(b, f, yaw=wag * S2(TAU * t - 0.6 * i))


def bound_gait(A, f, t, stride, lift, air, rock=0.16, tail=()):
    """Hares and squirrels: the hind feet push off together, the body is in the air, the fore feet land, the hind feet swing through."""
    ph = {"fl": 0.0, "fr": 0.08, "hl": 0.45, "hr": 0.45}
    for leg, p0 in ph.items():
        dz, dy = gait_paw((t + p0) % 1.0, 0.32, stride, lift)
        A.paw(leg, f, dy=dy, dz=dz)
    A.move_root(f, dy=air * max(0.0, S2(TAU * (t - 0.05))), pitch=rock * S2(TAU * (t + 0.2)))
    for b in A.S.get("ear_bones", ()):
        A.rot(b, f, pitch=-0.25 - 0.15 * S2(TAU * t))
    for i, b in enumerate(tail):
        A.rot(b, f, pitch=0.15 * S2(TAU * t - 0.5 * i))


def face(A, eye_r, eye_dir, nose_r=None, snout_bone="snout", head_bone="head", eye_from=None):
    """Eyes set into the head and a nose on the end of the snout. Returns (eye centre, nose centre)."""
    hd = Vector(A.J[head_bone])
    src = eye_from if eye_from is not None else hd
    e = None
    for sx in (1, -1):
        d = Vector((sx * eye_dir[0], eye_dir[1], eye_dir[2]))
        c = A.stud(tuple(Vector(src) + d.normalized() * 0.6), tuple(-d), (eye_r,) * 3, head_bone, sink=0.45)
        if sx == 1:
            e = c
    n = None
    if nose_r:
        tipp = A.tip((0, -0.1, 1))
        n = Vector((0, tipp.y + nose_r * 0.3, tipp.z - nose_r * 0.4))
        A.add_part(ellipsoid(tuple(n), (nose_r * 1.15, nose_r * 0.9, nose_r), name="nose", seg=8, rings=5), snout_bone)
    A._bvh = None
    return e, n


def dog():
    S = dict(
        id="dog", name="Medium dog (retriever build)", root="hip", mirror=("fl_", "hl_"), subdiv=2,
        joints={"hip": (0, 0.55, -0.30), "loin": (0, 0.565, -0.12), "mid": (0, 0.56, 0.06), "chest": (0, 0.545, 0.26), "neck": (0, 0.67, 0.37), "head": (0, 0.79, 0.46), "snout": (0, 0.74, 0.64),
                "tail1": (0, 0.57, -0.42), "tail2": (0, 0.52, -0.56), "tail3": (0, 0.44, -0.66),
                "fl_sh": (0.09, 0.47, 0.27), "fl_el": (0.095, 0.31, 0.24), "fl_wr": (0.095, 0.13, 0.26), "fl_paw": (0.095, 0.045, 0.275),
                "hl_hip": (0.095, 0.47, -0.30), "hl_kn": (0.105, 0.32, -0.21), "hl_hock": (0.105, 0.15, -0.36), "hl_paw": (0.105, 0.045, -0.33)},
        edges=[("hip", "loin"), ("loin", "mid"), ("mid", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "snout"), ("hip", "tail1"), ("tail1", "tail2"), ("tail2", "tail3"),
               ("chest", "fl_sh"), ("fl_sh", "fl_el"), ("fl_el", "fl_wr"), ("fl_wr", "fl_paw"), ("hip", "hl_hip"), ("hl_hip", "hl_kn"), ("hl_kn", "hl_hock"), ("hl_hock", "hl_paw")],
        radii={"hip": (0.15, 0.155), "loin": (0.135, 0.14), "mid": (0.155, 0.17), "chest": (0.165, 0.195), "neck": (0.10, 0.115), "head": (0.115, 0.11), "snout": (0.06, 0.055),
               "tail1": (0.045, 0.045), "tail2": (0.032, 0.032), "tail3": (0.018, 0.018),
               "fl_sh": (0.075, 0.08), "fl_el": (0.055, 0.06), "fl_wr": (0.04, 0.042), "fl_paw": (0.05, 0.04),
               "hl_hip": (0.10, 0.11), "hl_kn": (0.07, 0.075), "hl_hock": (0.04, 0.042), "hl_paw": (0.05, 0.04)},
    )
    A = Animal(S)
    hd = Vector(A.J["head"])
    eye, nose = face(A, 0.014, (0.55, 0.42, 0.75), nose_r=0.02)
    ears = []
    for sx in (1, -1):
        hit, nrm = A.skin_at((sx * 0.6, hd.y + 0.02, hd.z - 0.03), (-sx, 0, 0))
        c = hit + Vector((sx * 0.004, -0.05, -0.01)); ears.append(c)
        A.add_part(ellipsoid(tuple(c), (0.014, 0.07, 0.045), name="ear", rot_x=0.2), "head")
    back, belly, earc = (0.30, 0.17, 0.06), (0.52, 0.36, 0.17), (0.2, 0.11, 0.04)
    def colour(p, i):
        if near(p, nose, 0.03): return DARK
        if nearx(p, eye, 0.016): return EYE
        if nearx(p, ears[0], 0.075) and abs(p.x) > abs(ears[0].x) - 0.016: return earc
        c = mix(belly, back, (p.y - 0.38) / 0.28); k = fleck(p)
        return (c[0] * k, c[1] * k, c[2] * k)
    A.paint(colour)
    A.setup_ik({"fl": ("fl_paw", 3), "fr": ("fl_paw_r", 3), "hl": ("hl_paw", 3), "hr": ("hl_paw_r", 3)})
    walk_ph = {"hl": 0.0, "fl": 0.25, "hr": 0.5, "fr": 0.75}
    trot_ph = {"hl": 0.0, "fr": 0.0, "hr": 0.5, "fl": 0.5}
    def idle(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        A.move_root(f, dy=0.004 * S2(2 * TAU * t))
        A.rot("neck", f, yaw=0.30 * S2(TAU * t), pitch=0.04 * S2(2 * TAU * t)); A.rot("head", f, yaw=0.18 * S2(TAU * t))
        A.rot("tail1", f, yaw=0.35 * S2(3 * TAU * t)); A.rot("tail2", f, yaw=0.3 * S2(3 * TAU * t - 0.6))
    def sit(A, f, t):
        for leg in ("fl", "fr"): A.paw(leg, f, dz=-0.07)
        for leg in ("hl", "hr"): A.paw(leg, f, dz=0.05)
        A.move_root(f, dy=-0.215 + 0.003 * S2(2 * TAU * t), dz=-0.03, pitch=0.36)
        A.rot("neck", f, pitch=-0.22, yaw=0.25 * S2(TAU * t)); A.rot("head", f, pitch=-0.14, yaw=0.15 * S2(TAU * t))
        A.rot("tail1", f, yaw=0.25 * S2(2 * TAU * t), pitch=-0.5); A.rot("tail2", f, yaw=0.2 * S2(2 * TAU * t - 0.6), pitch=-0.2)
    A.clip("idle", 3.0, idle)
    A.clip("walk", 0.8, lambda A, f, t: quad_gait(A, f, t, 0.44, 0.65, 0.05, walk_ph), speed=0.44 / 0.8)
    A.clip("run", 0.46, lambda A, f, t: quad_gait(A, f, t, 0.86, 0.45, 0.10, trot_ph, bob=0.014, nod=0.03, wag=0.1, pitch0=-0.02), speed=0.86 / 0.46)
    A.clip("sit", 3.0, sit)
    return A


def cat():
    S = dict(
        id="cat", name="Domestic cat, grey tabby with white chest and paws", root="hip", mirror=("fl_", "hl_"), subdiv=2,
        joints={"hip": (0, 0.26, -0.16), "mid": (0, 0.265, 0.0), "chest": (0, 0.255, 0.14), "neck": (0, 0.30, 0.20), "head": (0, 0.355, 0.255), "snout": (0, 0.335, 0.325),
                "tail1": (0, 0.27, -0.24), "tail2": (0, 0.29, -0.34), "tail3": (0, 0.34, -0.42), "tail4": (0, 0.41, -0.45),
                "fl_sh": (0.045, 0.21, 0.14), "fl_el": (0.048, 0.14, 0.125), "fl_wr": (0.048, 0.06, 0.135), "fl_paw": (0.048, 0.02, 0.145),
                "hl_hip": (0.05, 0.21, -0.16), "hl_kn": (0.055, 0.14, -0.10), "hl_hock": (0.055, 0.07, -0.19), "hl_paw": (0.055, 0.02, -0.17)},
        edges=[("hip", "mid"), ("mid", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "snout"), ("hip", "tail1"), ("tail1", "tail2"), ("tail2", "tail3"), ("tail3", "tail4"),
               ("chest", "fl_sh"), ("fl_sh", "fl_el"), ("fl_el", "fl_wr"), ("fl_wr", "fl_paw"), ("hip", "hl_hip"), ("hl_hip", "hl_kn"), ("hl_kn", "hl_hock"), ("hl_hock", "hl_paw")],
        radii={"hip": (0.075, 0.08), "mid": (0.075, 0.085), "chest": (0.075, 0.085), "neck": (0.055, 0.06), "head": (0.068, 0.065), "snout": (0.035, 0.032),
               "tail1": (0.022, 0.022), "tail2": (0.02, 0.02), "tail3": (0.018, 0.018), "tail4": (0.014, 0.014),
               "fl_sh": (0.035, 0.038), "fl_el": (0.026, 0.028), "fl_wr": (0.02, 0.021), "fl_paw": (0.026, 0.02),
               "hl_hip": (0.045, 0.05), "hl_kn": (0.033, 0.035), "hl_hock": (0.02, 0.021), "hl_paw": (0.026, 0.02)},
    )
    A = Animal(S)
    hd = Vector(A.J["head"])
    eye, nose = face(A, 0.0095, (0.5, 0.35, 0.8), nose_r=0.008)
    ears = []
    for sx in (1, -1):
        hit, nrm = A.skin_at((sx * 0.032, hd.y + 0.5, hd.z - 0.012), (0, -1, 0))
        c = hit + Vector((0, 0.016, 0)); ears.append(c)
        A.add_part(ellipsoid(tuple(c), (0.02, 0.03, 0.009), name="ear", seg=8, rings=5), "head")
    grey, stripe, white, pink = (0.16, 0.15, 0.14), (0.035, 0.033, 0.03), (0.72, 0.70, 0.66), (0.5, 0.25, 0.22)
    def colour(p, i):
        if near(p, nose, 0.011): return pink
        if nearx(p, eye, 0.011): return (0.25, 0.3, 0.05) if (Vector((abs(p.x), p.y, p.z)) - eye).length > 0.006 else EYE
        if p.y < 0.045: return white
        if p.z > 0.06 and p.y < 0.235 and abs(p.x) < 0.045 and p.z < 0.24: return white
        if p.z > 0.27 and p.y < 0.345: return white
        band = S2(p.z * 62 + 0.6 * S2(p.y * 40)) if p.z < 0.19 else S2(p.y * 80)
        c = mix(grey, stripe, (band - 0.45) * 3.0) if p.y > 0.2 or p.z < -0.2 else mix(grey, white, (0.2 - p.y) * 6)
        k = fleck(p, 0.05, 140)
        return (c[0] * k, c[1] * k, c[2] * k)
    A.paint(colour)
    A.setup_ik({"fl": ("fl_paw", 3), "fr": ("fl_paw_r", 3), "hl": ("hl_paw", 3), "hr": ("hl_paw_r", 3)})
    walk_ph = {"hl": 0.0, "fl": 0.25, "hr": 0.5, "fr": 0.75}
    trot_ph = {"hl": 0.0, "fr": 0.0, "hr": 0.5, "fl": 0.5}
    T = ("tail1", "tail2", "tail3")
    def idle(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        A.move_root(f, dy=0.002 * S2(2 * TAU * t))
        A.rot("neck", f, yaw=0.35 * S2(TAU * t)); A.rot("head", f, yaw=0.25 * S2(TAU * t), roll=0.1 * S2(2 * TAU * t))
        for i, b in enumerate(T): A.rot(b, f, yaw=0.3 * S2(TAU * t - 0.7 * i))
    def sit(A, f, t):
        for leg in ("fl", "fr"): A.paw(leg, f, dz=-0.045)
        for leg in ("hl", "hr"): A.paw(leg, f, dz=0.03)
        A.move_root(f, dy=-0.105 + 0.0015 * S2(2 * TAU * t), dz=-0.01, pitch=0.5)
        A.rot("neck", f, pitch=-0.3, yaw=0.3 * S2(TAU * t)); A.rot("head", f, pitch=-0.2, yaw=0.2 * S2(TAU * t))
        A.rot("tail1", f, pitch=-0.6, yaw=0.5); A.rot("tail2", f, yaw=0.6 + 0.1 * S2(TAU * t), pitch=-0.3); A.rot("tail3", f, yaw=0.6 + 0.15 * S2(TAU * t - 0.5), pitch=-0.4)
    A.clip("idle", 3.0, idle)
    A.clip("walk", 0.7, lambda A, f, t: quad_gait(A, f, t, 0.22, 0.65, 0.025, walk_ph, bob=0.003, nod=0.03, wag=0.12, tail=T), speed=0.22 / 0.7)
    A.clip("run", 0.4, lambda A, f, t: quad_gait(A, f, t, 0.5, 0.42, 0.05, trot_ph, bob=0.008, nod=0.02, wag=0.06, tail=T), speed=0.5 / 0.4)
    A.clip("sit", 3.0, sit)
    return A


def hare():
    S = dict(
        id="hare", name="White-tailed jackrabbit in its white winter coat", root="hip", mirror=("fl_", "hl_", "ear"), subdiv=2, ear_bones=("ear1", "ear1_r"),
        joints={"hip": (0, 0.20, -0.14), "mid": (0, 0.235, 0.02), "chest": (0, 0.20, 0.17), "neck": (0, 0.27, 0.235), "head": (0, 0.345, 0.275), "snout": (0, 0.315, 0.355),
                "tail1": (0, 0.21, -0.25),
                "ear1": (0.03, 0.43, 0.25), "ear2": (0.04, 0.52, 0.225),
                "fl_sh": (0.05, 0.16, 0.17), "fl_el": (0.052, 0.10, 0.155), "fl_wr": (0.052, 0.045, 0.17), "fl_paw": (0.052, 0.018, 0.185),
                "hl_hip": (0.07, 0.17, -0.14), "hl_kn": (0.085, 0.13, 0.0), "hl_hock": (0.085, 0.05, -0.15), "hl_paw": (0.085, 0.02, -0.02)},
        edges=[("hip", "mid"), ("mid", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "snout"), ("hip", "tail1"), ("head", "ear1"), ("ear1", "ear2"),
               ("chest", "fl_sh"), ("fl_sh", "fl_el"), ("fl_el", "fl_wr"), ("fl_wr", "fl_paw"), ("hip", "hl_hip"), ("hl_hip", "hl_kn"), ("hl_kn", "hl_hock"), ("hl_hock", "hl_paw")],
        radii={"hip": (0.105, 0.115), "mid": (0.10, 0.115), "chest": (0.085, 0.095), "neck": (0.06, 0.065), "head": (0.062, 0.062), "snout": (0.038, 0.036),
               "tail1": (0.04, 0.04), "ear1": (0.03, 0.012), "ear2": (0.024, 0.009),
               "fl_sh": (0.035, 0.038), "fl_el": (0.025, 0.027), "fl_wr": (0.019, 0.02), "fl_paw": (0.024, 0.018),
               "hl_hip": (0.06, 0.07), "hl_kn": (0.045, 0.05), "hl_hock": (0.024, 0.026), "hl_paw": (0.03, 0.02)},
    )
    A = Animal(S)
    eye, nose = face(A, 0.011, (0.9, 0.25, 0.35), nose_r=0.007)
    white, cream, tipc = (0.80, 0.80, 0.78), (0.62, 0.58, 0.50), (0.03, 0.03, 0.03)
    etop = A.J["ear2"][1]
    def colour(p, i):
        if near(p, nose, 0.0095): return (0.25, 0.14, 0.13)
        if nearx(p, eye, 0.0125): return EYE
        if p.y > etop - 0.035: return tipc
        c = mix(white, cream, (p.y - 0.30) * 4 if p.z > 0.2 else 0.0); k = fleck(p, 0.03, 160)
        return (c[0] * k, c[1] * k, c[2] * k)
    A.paint(colour)
    A.setup_ik({"fl": ("fl_paw", 3), "fr": ("fl_paw_r", 3), "hl": ("hl_paw", 3), "hr": ("hl_paw_r", 3)})
    def idle(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        A.move_root(f, dy=0.002 * S2(3 * TAU * t))
        A.rot("neck", f, yaw=0.25 * S2(TAU * t)); A.rot("head", f, yaw=0.2 * S2(TAU * t), pitch=0.03 * S2(6 * TAU * t))
        A.rot("ear1", f, pitch=0.18 * max(0, S2(2 * TAU * t)), yaw=0.2 * S2(TAU * t)); A.rot("ear1_r", f, pitch=0.18 * max(0, S2(2 * TAU * t + 1)), yaw=-0.2 * S2(TAU * t))
    def alert(A, f, t):
        for leg in ("fl", "fr"): A.paw(leg, f, dy=0.16, dz=-0.10)
        for leg in ("hl", "hr"): A.paw(leg, f)
        A.move_root(f, dy=0.03, dz=-0.03, pitch=1.0)
        A.rot("neck", f, pitch=-0.55, yaw=0.3 * S2(TAU * t)); A.rot("head", f, pitch=-0.45, yaw=0.3 * S2(TAU * t))
        A.rot("ear1", f, pitch=0.25 + 0.1 * S2(2 * TAU * t)); A.rot("ear1_r", f, pitch=0.25 + 0.1 * S2(2 * TAU * t + 1.3))
    A.clip("idle", 3.0, idle)
    A.clip("hop", 0.55, lambda A, f, t: bound_gait(A, f, t, 0.45, 0.05, 0.04, rock=0.14), speed=0.45 / 0.55)
    A.clip("run", 0.36, lambda A, f, t: bound_gait(A, f, t, 1.3, 0.10, 0.10, rock=0.22), speed=1.3 / 0.36)
    A.clip("alert", 3.0, alert)
    return A


def squirrel():
    S = dict(
        id="squirrel", name="Red squirrel", root="hip", mirror=("fl_", "hl_"), subdiv=2,
        joints={"hip": (0, 0.062, -0.07), "mid": (0, 0.078, 0.0), "chest": (0, 0.066, 0.06), "neck": (0, 0.09, 0.085), "head": (0, 0.116, 0.108), "snout": (0, 0.106, 0.146),
                "tail1": (0, 0.075, -0.115), "tail2": (0, 0.135, -0.155), "tail3": (0, 0.205, -0.135), "tail4": (0, 0.255, -0.085),
                "fl_sh": (0.02, 0.05, 0.06), "fl_el": (0.022, 0.03, 0.055), "fl_wr": (0.022, 0.013, 0.066), "fl_paw": (0.022, 0.007, 0.076),
                "hl_hip": (0.028, 0.05, -0.07), "hl_kn": (0.034, 0.04, -0.02), "hl_hock": (0.034, 0.016, -0.075), "hl_paw": (0.034, 0.007, -0.03)},
        edges=[("hip", "mid"), ("mid", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "snout"), ("hip", "tail1"), ("tail1", "tail2"), ("tail2", "tail3"), ("tail3", "tail4"),
               ("chest", "fl_sh"), ("fl_sh", "fl_el"), ("fl_el", "fl_wr"), ("fl_wr", "fl_paw"), ("hip", "hl_hip"), ("hl_hip", "hl_kn"), ("hl_kn", "hl_hock"), ("hl_hock", "hl_paw")],
        radii={"hip": (0.046, 0.048), "mid": (0.046, 0.05), "chest": (0.04, 0.042), "neck": (0.03, 0.031), "head": (0.032, 0.031), "snout": (0.017, 0.016),
               "tail1": (0.03, 0.03), "tail2": (0.042, 0.042), "tail3": (0.046, 0.046), "tail4": (0.034, 0.034),
               "fl_sh": (0.015, 0.016), "fl_el": (0.011, 0.012), "fl_wr": (0.009, 0.009), "fl_paw": (0.011, 0.009),
               "hl_hip": (0.026, 0.028), "hl_kn": (0.018, 0.02), "hl_hock": (0.01, 0.01), "hl_paw": (0.013, 0.01)},
    )
    A = Animal(S)
    hd = Vector(A.J["head"])
    eye, nose = face(A, 0.0055, (0.85, 0.3, 0.45), nose_r=0.004)
    ears = []
    for sx in (1, -1):
        hit, nrm = A.skin_at((sx * 0.016, hd.y + 0.3, hd.z - 0.008), (0, -1, 0))
        c = hit + Vector((0, 0.008, 0)); ears.append(c)
        A.add_part(ellipsoid(tuple(c), (0.008, 0.014, 0.005), name="ear", seg=8, rings=5), "head")
    red, belly, tailc = (0.22, 0.07, 0.025), (0.62, 0.58, 0.5), (0.26, 0.09, 0.03)
    def colour(p, i):
        if near(p, nose, 0.0055): return DARK
        if nearx(p, eye, 0.0065): return EYE
        if p.z < -0.09: c = tailc
        else: c = mix(belly, red, (p.y - 0.045) * 45 if abs(p.x) < 0.03 else 1.0)
        k = fleck(p, 0.07, 300)
        return (c[0] * k, c[1] * k, c[2] * k)
    A.paint(colour)
    A.setup_ik({"fl": ("fl_paw", 3), "fr": ("fl_paw_r", 3), "hl": ("hl_paw", 3), "hr": ("hl_paw_r", 3)})
    T = ("tail2", "tail3", "tail4")
    def idle(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        A.move_root(f, dy=0.001 * S2(3 * TAU * t))
        A.rot("neck", f, yaw=0.3 * S2(TAU * t)); A.rot("head", f, yaw=0.25 * S2(TAU * t))
        fl = max(0.0, S2(4 * TAU * t)) ** 3
        for i, b in enumerate(T): A.rot(b, f, pitch=0.25 * fl, yaw=0.1 * S2(2 * TAU * t - i))
    def eat(A, f, t):
        for leg in ("fl", "fr"): A.paw(leg, f, dy=0.075, dz=-0.012, dx=(-0.012 if leg == "fl" else 0.012))
        for leg in ("hl", "hr"): A.paw(leg, f)
        A.move_root(f, dy=0.012, dz=-0.012, pitch=1.05)
        A.rot("neck", f, pitch=-0.5); A.rot("head", f, pitch=-0.45 + 0.08 * S2(8 * TAU * t), yaw=0.15 * S2(TAU * t))
        A.rot("tail1", f, pitch=-0.6)
        for i, b in enumerate(T): A.rot(b, f, yaw=0.06 * S2(2 * TAU * t - i))
    A.clip("idle", 3.0, idle)
    A.clip("hop", 0.4, lambda A, f, t: bound_gait(A, f, t, 0.16, 0.02, 0.015, rock=0.12, tail=T), speed=0.16 / 0.4)
    A.clip("run", 0.26, lambda A, f, t: bound_gait(A, f, t, 0.42, 0.035, 0.03, rock=0.2, tail=T), speed=0.42 / 0.26)
    A.clip("eat", 3.0, eat)
    return A


def magpie():
    S = dict(
        id="magpie", name="Black-billed magpie", root="body", mirror=("l_", "w_"), subdiv=2, roughness=0.55,
        joints={"body": (0, 0.135, 0.0), "rump": (0, 0.125, -0.075), "breast": (0, 0.135, 0.06), "neck": (0, 0.17, 0.085), "head": (0, 0.198, 0.10), "beak": (0, 0.192, 0.152),
                "tail1": (0, 0.118, -0.15), "tail2": (0, 0.105, -0.34),
                "l_hip": (0.026, 0.105, -0.012), "l_knee": (0.028, 0.072, 0.012), "l_ank": (0.028, 0.036, -0.012), "l_foot": (0.028, 0.008, 0.0),
                "w_sh": (0.046, 0.152, 0.04), "w_mid": (0.052, 0.138, -0.05), "w_tip": (0.044, 0.12, -0.15)},
        edges=[("body", "rump"), ("body", "breast"), ("breast", "neck"), ("neck", "head"), ("head", "beak"), ("rump", "tail1"), ("tail1", "tail2"),
               ("body", "l_hip"), ("l_hip", "l_knee"), ("l_knee", "l_ank"), ("l_ank", "l_foot")],
        bone_edges=[("breast", "w_sh"), ("w_sh", "w_mid"), ("w_mid", "w_tip")],
        radii={"body": (0.062, 0.062), "rump": (0.045, 0.042), "breast": (0.058, 0.06), "neck": (0.036, 0.036), "head": (0.034, 0.033), "beak": (0.007, 0.007),
               "tail1": (0.02, 0.012), "tail2": (0.008, 0.005),
               "l_hip": (0.022, 0.022), "l_knee": (0.014, 0.014), "l_ank": (0.006, 0.006), "l_foot": (0.006, 0.006),
               "w_sh": (0.018, 0.02), "w_mid": (0.008, 0.012), "w_tip": (0.005, 0.006)},
    )
    A = Animal(S)
    eye, _ = face(A, 0.0055, (0.9, 0.2, 0.35), nose_r=None, snout_bone="beak")
    J = A.J
    A.add_part(ellipsoid((0, J["tail1"][1] - 0.004, -0.245), (0.03, 0.005, 0.115), name="tail_feathers", seg=10, rings=6), "tail2")
    for sx, suf in ((1, ""), (-1, "_r")):
        A.add_part(ellipsoid((sx * 0.055, J["w_mid"][1] + 0.004, -0.005), (0.009, 0.05, 0.064), name="wing_in", seg=10, rings=6), "w_mid" + suf)
        A.add_part(ellipsoid((sx * 0.05, J["w_tip"][1] + 0.01, -0.105), (0.007, 0.044, 0.078), name="wing_out", seg=10, rings=6), "w_tip" + suf)
        A.add_part(ellipsoid((sx * 0.028, 0.004, 0.012), (0.011, 0.004, 0.026), name="foot", seg=8, rings=4), "l_foot" + suf)
    black, white, blue, green = (0.012, 0.012, 0.016), (0.82, 0.82, 0.8), (0.01, 0.035, 0.09), (0.01, 0.06, 0.04)
    ybody = J["body"][1]
    def colour(p, i):
        if nearx(p, eye, 0.0065): return EYE
        if p.z < -0.13 and abs(p.x) < 0.035: return green                                   # the long tail
        if abs(p.x) > 0.041 and p.z < 0.06: 
            if p.z > -0.045 and p.y > ybody + 0.005: return white                            # shoulder patch
            return blue                                                                      # folded wing
        if p.y < ybody - 0.012 and -0.07 < p.z < 0.055 and abs(p.x) < 0.045 and p.y > 0.06: return white   # belly
        return black
    A.paint(colour)
    A.setup_ik({"l": ("l_foot", 3), "r": ("l_foot_r", 3)})
    HALF = math.pi / 2
    def wings(A, f, spread, flap, fold_lag=0.0):
        for sx, suf in ((1, ""), (-1, "_r")):
            A.rot_steps("w_mid" + suf, f, [((0, 0, 1), sx * HALF * spread), ((0, 1, 0), -sx * HALF * spread), ((0, 0, 1), sx * flap)])
            A.rot_steps("w_tip" + suf, f, [((0, -1, 0), sx * fold_lag)])
    def idle(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        A.move_root(f, dy=0.001 * S2(2 * TAU * t))
        k = 1.0 if (t * 3) % 1 < 0.5 else -1.0
        A.rot("neck", f, yaw=0.5 * S2(TAU * t)); A.rot("head", f, yaw=0.35 * k * abs(S2(TAU * t)), roll=0.15 * S2(2 * TAU * t))
        fl = max(0.0, S2(3 * TAU * t)) ** 4
        A.rot("tail1", f, pitch=0.35 * fl); wings(A, f, 0.0, 0.0)
    def walk(A, f, t):
        for leg, ph in (("l", 0.0), ("r", 0.5)):
            dz, dy = gait_paw((t + ph) % 1.0, 0.6, 0.11, 0.022); A.paw(leg, f, dy=dy, dz=dz)
        A.move_root(f, dy=0.002 * C2(2 * TAU * t), roll=0.06 * S2(TAU * t))
        A.rot("neck", f, pitch=0.12 * S2(2 * TAU * t)); A.rot("head", f, pitch=-0.12 * S2(2 * TAU * t))
        A.rot("tail1", f, pitch=0.05 * S2(2 * TAU * t), yaw=0.06 * S2(TAU * t)); wings(A, f, 0.0, 0.0)
    def hop(A, f, t):
        for leg in A.legs:
            dz, dy = gait_paw(t, 0.4, 0.16, 0.03); A.paw(leg, f, dy=dy, dz=dz)
        A.move_root(f, dy=0.03 * max(0.0, S2(TAU * (t - 0.4) / 0.6 * 0.5)) if t > 0.4 else 0.0, pitch=0.1 * S2(TAU * t))
        A.rot("tail1", f, pitch=0.2 * S2(TAU * t)); wings(A, f, 0.04, 0.0)
    def peck(A, f, t):
        for leg in A.legs: A.paw(leg, f)
        d = max(0.0, S2(2 * TAU * t)) ** 2
        A.move_root(f, pitch=-0.75 * d, dy=-0.012 * d)
        A.rot("neck", f, pitch=-0.5 * d); A.rot("head", f, pitch=-0.2 * d); A.rot("tail1", f, pitch=0.5 * d); wings(A, f, 0.0, 0.0)
    def fly(A, f, t):
        for leg in A.legs: A.paw(leg, f, dy=0.055, dz=-0.05)
        fl = 0.75 * S2(TAU * t)
        A.move_root(f, dy=0.012 * S2(TAU * t - 1.2), pitch=-0.08)
        A.rot("neck", f, pitch=-0.25); A.rot("head", f, pitch=0.1); A.rot("tail1", f, pitch=0.1)
        wings(A, f, 1.0, fl, fold_lag=0.45 * S2(TAU * t - 0.9))
    A.clip("idle", 3.0, idle)
    A.clip("walk", 0.5, walk, speed=0.11 / 0.5)
    A.clip("hop", 0.4, hop, speed=0.16 / 0.4)
    A.clip("peck", 2.0, peck)
    A.clip("fly", 0.3, fly, speed=9.0)
    return A


ZOO = {"dog": dog, "cat": cat, "hare": hare, "squirrel": squirrel, "magpie": magpie}


if __name__ == "__main__":
    vid = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "look"
    A = ZOO[vid]()
    print(json.dumps(A.clips))
    print("tris", tri_count(A.body), "bones", len(A.arm.data.bones))
    out = "work/look"
    if mode == "look":
        H = max(p[1] for p in A.J.values()); Lz = max(p[2] for p in A.J.values()) - min(p[2] for p in A.J.values())
        n1 = A.clips[1]["frames"]; n2 = A.clips[2]["frames"]
        shots = [(0, 0), (1, 0), (1, n1 // 4), (1, n1 // 2), (2, n2 // 4), (2, 3 * n2 // 4), (3, A.clips[3]['frames'] // 4), (len(A.clips) - 1, A.clips[-1]['frames'] // 4)]
        from PIL import Image
        tiles = []
        for k, (ci, fr) in enumerate(shots):
            A.show(ci, fr)
            p = f"{out}/{vid}_shot{k}.jpg"
            render(p, (1, 0.18, 0.35) if k % 2 == 0 else (0.8, 0.25, 0.8), size=(480, 360), samples=12, target=(0, H * 0.5, 0.0), dist=max(H, Lz) * 3.6)
            tiles.append(Image.open(p))
        sheet = Image.new("RGB", (480 * 4, 360 * 2))
        for k, im in enumerate(tiles):
            sheet.paste(im, ((k % 4) * 480, (k // 4) * 360))
        sheet.save(f"{out}/{vid}_sheet.jpg", quality=88)
    else:
        A.finish_clips()
        os.makedirs(f"work/dist/animals/{vid}", exist_ok=True)
        A.export(f"work/dist/animals/{vid}/{vid}.raw.glb")
        lo = [min(unB(v.co)[i] for v in A.body.data.vertices) for i in range(3)]; hi = [max(unB(v.co)[i] for v in A.body.data.vertices) for i in range(3)]
        json.dump({"id": vid, "name": A.S["name"], "clips": A.clips, "triangles": tri_count(A.body), "bones": len(A.arm.data.bones),
                   "bounds": {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]}}, open(f"work/dist/animals/{vid}/facts.json", "w"), indent=1)
        print("packed", vid)
