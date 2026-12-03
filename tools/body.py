"""Body shells: a lower body and a cabin ("greenhouse"), each swept from cross-sections along the car's length."""
import math
import numpy as np
from scipy.interpolate import PchipInterpolator
from core import *


def C(v):
    """Number or list of (z, value) control points -> a function of z."""
    if isinstance(v, (int, float)):
        return lambda z, v=v: float(v)
    return Curve(v)


def lower_half_section(yb, ys, yt, w, wb, rb, rt, ywm, tuck, nb=4, na=4, ns=9, nt=7):
    """Half of a lower-body cross-section, from the bottom centre round the side to the top centre."""
    pts = []
    xb = max(wb - rb, 0.0)
    for i in range(nb):
        pts.append((xb * i / (nb - 1), yb))
    for i in range(1, na + 1):
        a = -math.pi / 2 + (math.pi / 2) * i / na
        pts.append((xb + rb * math.cos(a), yb + rb + rb * math.sin(a)))
    y0, y1 = yb + rb, ys - rt
    ywm = min(max(ywm, y0 + 0.02), y1 - 0.02)
    side = PchipInterpolator([y0, ywm, y1], [wb, w, w - tuck])
    for i in range(1, ns + 1):
        y = y0 + (y1 - y0) * i / ns
        pts.append((float(side(y)), y))
    cx = w - tuck - rt
    for i in range(1, na + 1):
        a = (math.pi / 2) * i / na
        pts.append((cx + rt * math.cos(a), ys - rt + rt * math.sin(a)))
    for i in range(1, nt + 1):
        x = cx * (1 - i / nt)
        pts.append((x, ys + (yt - ys) * (1 - (x / cx) ** 2)))
    return pts


def build_lower(L):
    """L: dict of curves (yb, ys, yt, w, wb, tuck, rt, rb, ywm), z_rear, z_front, cap_rear=(length, n), cap_front=(length, n)."""
    f = {k: C(L[k]) for k in ("yb", "ys", "yt", "w", "wb", "tuck", "rt", "rb", "ywm")}
    z0, z1 = L["z_rear"], L["z_front"]
    (lr, nr), (lf, nf) = L["cap_rear"], L["cap_front"]
    knots = []
    for k in ("yb", "ys", "yt", "w", "wb"):
        if not isinstance(L[k], (int, float)):
            knots += [p[0] for p in L[k]]
    zs = stations(z0 + lr, z1 - lf, L.get("step", 0.10), knots)
    kcap = L.get("cap_rings", 7)
    plan = [(z, 1.0) for z in zs]
    plan = [(z0 + lr - lr * u, e) for (u, e) in cap_samples(nr, kcap)][::-1] + plan + [(z1 - lf + lf * u, e) for (u, e) in cap_samples(nf, kcap)]
    rings_z, rings = [], []
    for z, e in plan:
        if e < 1e-4:
            continue
        zc = min(max(z, z0 + lr), z1 - lf) if e < 1.0 else z
        p = {k: f[k](z if e == 1.0 else z) for k in f}
        half = lower_half_section(p["yb"], p["ys"], p["yt"], p["w"], p["wb"], p["rb"], p["rt"], p["ywm"], p["tuck"])
        if e < 1.0:
            ym = L.get("cap_mid", 0.5) * (p["yb"] + p["yt"])
            ym = p["yb"] + (p["yt"] - p["yb"]) * L.get("cap_mid", 0.5)
            half = [(x * e, ym + (y - ym) * e) for (x, y) in half]
        rings_z.append(z); rings.append(ring_from_half(half))
    v, fc = loft(rings_z, rings, "pole", "pole")
    return new_obj("lower", v, fc, "paint1")


def green_half_section(y0, ybelt, yroof, wg, wr, yr, rr, crown, nb=3, ns=7, na=4, nt=7):
    """Half of a cabin cross-section. The side leans in along one plane from (wg, ybelt) to (wr, yroof);
    yr is how high the roof edge is at this station."""
    lean = (wg - wr) / (yroof - ybelt)
    xs = lambda y: wg - lean * max(y - ybelt, 0.0)
    h = yr - y0
    r = min(rr, 0.45 * h)
    pts = []
    for i in range(nb):
        pts.append((wg * i / (nb - 1), y0))
    ytop = yr - r
    for i in range(1, ns + 1):
        y = y0 + (ytop - y0) * i / ns
        pts.append((xs(y), y))
    cx = xs(ytop) - r
    for i in range(1, na + 1):
        a = (math.pi / 2) * i / na
        pts.append((cx + r * math.cos(a), ytop + r * math.sin(a)))
    for i in range(1, nt + 1):
        x = cx * (1 - i / nt)
        pts.append((x, yr + crown * (1 - (x / cx) ** 2)))
    return pts


def build_green(G):
    """G: y0, ybelt, yroof, wg (curve), wr (curve), yr (curve of roof-edge height), rr, crown (curve), z_rear, z_front,
    cap_rear=(length, n) for an upright rounded back wall, or None when the back slopes down to the base."""
    f = {k: C(G[k]) for k in ("wg", "wr", "yr", "crown")}
    z0, z1 = G["z_rear"], G["z_front"]
    knots = []
    for k in ("yr", "wg", "wr", "crown"):
        if not isinstance(G[k], (int, float)):
            knots += [p[0] for p in G[k]]
    cap = G.get("cap_rear")
    lr = cap[0] if cap else 0.0
    zs = stations(z0 + lr, z1, G.get("step", 0.08), knots)
    plan = [(z, 1.0) for z in zs]
    if cap:
        plan = [(z0 + lr - lr * u, e) for (u, e) in cap_samples(cap[1], 6)][::-1] + plan
    capf = G.get("cap_front")
    if capf:
        plan = [p for p in plan if p[0] <= z1 - capf[0] + 1e-9] + [(z1 - capf[0] + capf[0] * u, e) for (u, e) in cap_samples(capf[1], 6)]
    y0 = G["y0"]; hmin = 0.015
    rings_z, rings = [], []
    for z, e in plan:
        yr = f["yr"](z)
        yr = y0 + max((yr - y0) * e, hmin)
        half = green_half_section(y0, G["ybelt"], G["yroof"], f["wg"](z), f["wr"](z), yr, G["rr"], f["crown"](z) * e)
        rings_z.append(z); rings.append(ring_from_half(half))
    v, fc = loft(rings_z, rings, "flat", "flat")
    return new_obj("green", v, fc, "paint1")
