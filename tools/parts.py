"""Detail work on a body shell: cladding that follows the skin, recessed panels, shut lines, glass, cabin, seats."""
import math
from shapely.geometry import Polygon, LineString
from core import *
from wheel import lathe


def rounded(outline, r, res=5):
    """Round the corners of a 2-D outline."""
    p = Polygon(outline).buffer(-r, join_style=1, resolution=res).buffer(r, join_style=1, resolution=res)
    return list(p.exterior.coords)[:-1]


def grown(outline, d):
    p = Polygon(outline).buffer(d, join_style=2)
    return list(p.exterior.coords)[:-1]


def strip(path, width):
    """A thin band along an open path (for shut lines)."""
    p = LineString(path).buffer(width / 2, cap_style=2, join_style=2)
    return list(p.exterior.coords)[:-1]


def flip_u(outline):
    return [(-u, v) for (u, v) in outline]


def inflate(ob, d):
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * d
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob


def clad(skin, d, region, material, name="clad", angle=40):
    """A panel standing d metres proud of the skin, wherever the region solid covers it."""
    c = copy(skin, name)
    inflate(c, d)
    boolean(c, region, "INTERSECT")
    set_material(c, material)
    sharpen(c, angle)
    return c


def pocket(shell, bvh, outline, axis, side, depth, material, h=0.04, proud=0.03, label=""):
    """Sink a panel into the shell: the floor and walls take the given material. If the cut goes wrong (the cutter is
    not a clean solid, or the body all but vanishes) the shell is left as it was and a warning is printed."""
    p = patch(outline, axis, side, bvh, h=h, lift=0.0, material=material, name="pocket")
    if len(p.data.polygons) == 0:
        bpy.data.objects.remove(p, do_unlink=True); print("WARN pocket missed the body", label, axis, side); return shell
    thicken(p, depth, proud, axis, side)
    set_material(p, material)
    if not is_closed(p):
        bpy.data.objects.remove(p, do_unlink=True); print("WARN pocket cutter not closed, skipped", label, axis, side, outline[:2]); return shell
    v0 = volume(shell); keep = shell.data.copy()
    boolean(shell, p, "DIFFERENCE")
    v1 = volume(shell)
    if v1 < 0.9 * v0 or v1 > v0 + 1e-4:
        print("WARN pocket broke the body, undone", label, axis, side, outline[:2], round(v0, 3), round(v1, 3))
        old = shell.data; shell.data = keep; bpy.data.meshes.remove(old)
    else:
        bpy.data.meshes.remove(keep)
    return shell


def groove(shell, bvh, path, axis, side, width=0.006, depth=0.014, material="pal_frit", h=0.05):
    return pocket(shell, bvh, strip(path, width), axis, side, depth, material, h=h, proud=0.02)


def ring_groove(shell, bvh, outline, axis, side, width=0.004, depth=0.008, material="pal_frit", h=0.05):
    """A shut line round a closed outline (a fuel flap, a hatch): cut as two open halves so neither cutter has a hole."""
    n = len(outline); k = n // 2
    a = outline[:k + 1]; b = outline[k:] + [outline[0]]
    shell = groove(shell, bvh, a, axis, side, width, depth, material, h)
    return groove(shell, bvh, b, axis, side, width, depth, material, h)


def raised(bvh, outline, axis, side, height, material, sink=0.004, lift=0.0, h=0.04, name="raised"):
    """A solid standing `height` above the skin (or above skin + lift) inside the outline."""
    p = patch(outline, axis, side, bvh, h=h, lift=lift, material=material, name=name)
    thicken(p, sink, height, axis, side)
    set_material(p, material)
    sharpen(p, 40)
    return p


def glass_pane(bvh, outline, axis, side, sink=0.005, h=0.06, frit=0.022):
    """A pane on the skin, slightly sunk, with a black band round its edge. Returns one object (glass + pal_frit)."""
    g = patch(outline, axis, side, bvh, h=h, lift=-sink, material="glass", name="glass")
    if frit:
        ring_outer = Polygon(outline); ring_inner = ring_outer.buffer(-frit, join_style=1)
        # the band as four-ish strips: the outline minus its shrunken self, cut in two so neither piece has a hole
        ring = ring_outer.difference(ring_inner)
        minx, miny, maxx, maxy = ring.bounds
        cx = (minx + maxx) / 2
        halves = [ring.intersection(Polygon([(minx - 1, miny - 1), (cx, miny - 1), (cx, maxy + 1), (minx - 1, maxy + 1)])),
                  ring.intersection(Polygon([(cx, miny - 1), (maxx + 1, miny - 1), (maxx + 1, maxy + 1), (cx, maxy + 1)]))]
        parts = [g]
        for hv in halves:
            geoms = [hv] if hv.geom_type == "Polygon" else list(hv.geoms)
            for q in geoms:
                if q.area < 1e-5:
                    continue
                parts.append(patch(list(q.exterior.coords)[:-1], axis, side, bvh, h=h, lift=-sink + 0.0015, material="pal_frit", name="frit"))
        g = join(parts, "glass")
    return g


# ---------------------------------------------------------------- cabin fittings
def seat(x, y_top, z, width=0.52, depth=0.50, back_h=0.62, lean_deg=18, material="pal_seat_grey", headrest=True, name="seat"):
    """A seat whose cushion top is at y_top and whose hip point is about (x, y_top, z). Faces +z."""
    parts = []
    cush = rounded_box((x - width / 2, y_top - 0.13, z - 0.10), (x + width / 2, y_top, z + depth - 0.10), 0.035, material, "cushion", 3)
    parts.append(cush)
    a = math.radians(lean_deg)
    # the back: a rounded slab, leaned about its bottom edge
    bw = width * 0.94
    back = rounded_box((x - bw / 2, 0.0, -0.11), (x + bw / 2, back_h, 0.0), 0.04, material, "back", 3)
    for v in back.data.vertices:
        cx, cy, cz = unB(v.co)
        ny = cy * math.cos(a) + cz * math.sin(a) * 0  # keep it simple: shear back with height
        v.co = Vector(B((cx, y_top - 0.04 + cy * math.cos(a), z - 0.10 + cz - cy * math.sin(a))))
    parts.append(back)
    if headrest:
        hy = y_top - 0.04 + (back_h + 0.03) * math.cos(a); hz = z - 0.10 - (back_h + 0.03) * math.sin(a)
        hr = rounded_box((x - 0.13, hy, hz - 0.10), (x + 0.13, hy + 0.17, hz + 0.0), 0.035, material, "headrest", 3)
        parts.append(hr)
    s = join(parts, name); sharpen(s, 50)
    return s


def bench(x0, x1, y_top, z, depth=0.48, back_h=0.58, lean_deg=14, material="pal_seat_grey", name="bench"):
    parts = [rounded_box((x0, y_top - 0.13, z - 0.10), (x1, y_top, z + depth - 0.10), 0.035, material, "cushion", 3)]
    a = math.radians(lean_deg)
    back = rounded_box((x0, 0.0, -0.11), (x1, back_h, 0.0), 0.04, material, "back", 3)
    for v in back.data.vertices:
        cx, cy, cz = unB(v.co)
        v.co = Vector(B((cx, y_top - 0.04 + cy * math.cos(a), z - 0.10 + cz - cy * math.sin(a))))
    parts.append(back)
    s = join(parts, name); sharpen(s, 50)
    return s


def steering_wheel(rim_r=0.19, tube=0.016, material="pal_interior_dark"):
    """Built about the origin, facing -z towards the driver (the rim lies in the x-y plane). Returns one object."""
    verts, faces = [], []
    seg, sub = 28, 8
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(sub):
            b = 2 * math.pi * j / sub
            r = rim_r + tube * math.cos(b)
            verts.append((r * math.cos(a), r * math.sin(a), tube * math.sin(b)))
    for i in range(seg):
        for j in range(sub):
            a0 = i * sub + j; a1 = i * sub + (j + 1) % sub; b0 = ((i + 1) % seg) * sub + j; b1 = ((i + 1) % seg) * sub + (j + 1) % sub
            faces.append((a0, a1, b1, b0))
    rim = new_obj("rim", verts, faces, material)
    hub = rounded_box((-0.07, -0.055, -0.01), (0.07, 0.055, 0.05), 0.02, material, "hub", 2)
    spokes = [rounded_box((-rim_r, -0.018, 0.0), (rim_r, 0.018, 0.022), 0.006, material, "spoke", 1),
              rounded_box((-0.02, -rim_r, 0.0), (0.02, 0.0, 0.022), 0.006, material, "spoke", 1)]
    w = join([rim, hub] + spokes, "steering_wheel"); sharpen(w, 50)
    return w


def mirror_unit(x_skin, y, z, reach=0.20, height=0.17, width=0.10, material="pal_black_plastic", name="mirror"):
    """A door mirror on the left side: an arm from the skin and a housing with a mirror face looking back."""
    arm = rounded_box((x_skin - 0.02, y - 0.03, z - 0.035), (x_skin + reach * 0.6, y + 0.02, z + 0.035), 0.012, "pal_black_plastic", "arm", 2)
    hx0, hx1 = x_skin + reach * 0.42, x_skin + reach + 0.03
    house = rounded_box((hx0, y - 0.02, z - width * 0.45), (hx1, y - 0.02 + height, z + width * 0.55), 0.03, material, "housing", 3)
    face = box((hx0 + 0.018, y - 0.02 + 0.018, z - width * 0.45 - 0.002), (hx1 - 0.018, y - 0.02 + height - 0.018, z - width * 0.45 + 0.004), "pal_mirror", "mirror_face")
    m = join([arm, house, face], name); sharpen(m, 50)
    return m


def tube_x(x0, x1, y, z, r, material, seg=12, name="tube"):
    return cylinder_x(x0, x1, y, z, r, seg, material, name)


def tube_z(z0, z1, x, y, r, material, seg=12, name="tube"):
    verts, faces = [], []
    for zz in (z0, z1):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((x + r * math.cos(a), y + r * math.sin(a), zz))
    faces.append(tuple(range(seg))); faces.append(tuple(range(2 * seg - 1, seg - 1, -1)))
    for i in range(seg):
        k = (i + 1) % seg
        faces.append((i, k, seg + k, seg + i))
    o = new_obj(name, verts, faces, material)
    sharpen(o, 40)
    return o
