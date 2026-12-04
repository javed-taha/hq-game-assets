// Adds winter clothing to a converted character: a padded jacket, gloves, a knitted hat and a scarf.
// Version 3: headwear is fitted to the measured skull instead of an oval: a knitted toque (folded ribbed cuff, soft crown with a little
// slack, optional pom-pom), a baseball cap (fitted crown and a curved bill) or ear muffs (two pads and a band over the hair).
// The toque and the scarf carry texture coordinates for the tiling knit picture (tools/knit.py): one unit = one rib across, 2 cm up.
// A part that the input model already has is taken out and built again, so this can be run over an earlier winter model.
// Nothing is modelled by hand. The jacket and gloves are the character's own surface, copied, pushed outward a little and
// given the same bone weights, so they follow every motion clip exactly. The hat is a shape fixed to the head bone. The scarf lies on the jacket and takes the jacket's own bone weights.
// New parts are extra primitives named <prefix>_jacket, _gloves, _hat, _scarf: hide them to get the character as before.
// Usage: node winter.mjs <in.glb> <out.glb> <parts> [colours.json]
//   parts: any of jacket, gloves, scarf, toque, toque_pom, cap, muffs (one of toque / toque_pom / cap at most)
//   colours: {"hat":"#rrggbb","scarf":"#rrggbb","muffs":"#rrggbb","jacket":...,"gloves":...} written into the materials
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { readFileSync } from 'node:fs';
const [inp, out, partsArg, colArg] = process.argv.slice(2); const want = new Set((partsArg || 'jacket,gloves,toque,scarf').split(','));
const COL = colArg ? JSON.parse(readFileSync(colArg, 'utf8')) : {};
const hex = (h, d) => { if (!h) return d; const n = parseInt(h.slice(1), 16), s = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return [s(n >> 16), s((n >> 8) & 255), s(n & 255)]; };
const hatKind = want.has('toque_pom') ? 'toque_pom' : want.has('toque') ? 'toque' : want.has('cap') ? 'cap' : null;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(inp); const root = doc.getRoot();
const skin = root.listSkins()[0], joints = skin.listJoints(), names = joints.map(j => j.getName()), ibm = skin.getInverseBindMatrices();
const mesh = root.listMeshes()[0], buf = root.listBuffers()[0];
const prim = (suffix) => mesh.listPrimitives().find(p => p.getMaterial().getName().endsWith('_' + suffix));
const prefix = mesh.listPrimitives()[0].getMaterial().getName().split('_')[0];
const hadJacket = !!prim('jacket');
for (const s of new Set([...want].filter(s => s === 'jacket' || s === 'gloves').concat(['hat', 'muffs', 'scarf']))) { const p = prim(s); if (p) { const m = p.getMaterial(); const acc = [...p.listAttributes(), p.getIndices()]; mesh.removePrimitive(p); p.dispose(); acc.forEach(a => { if (a && a.listParents().length <= 1) a.dispose(); }); if (m) m.dispose(); } }
function invert(m){const [a00,a01,a02,a03,a10,a11,a12,a13,a20,a21,a22,a23,a30,a31,a32,a33]=m;const b00=a00*a11-a01*a10,b01=a00*a12-a02*a10,b02=a00*a13-a03*a10,b03=a01*a12-a02*a11,b04=a01*a13-a03*a11,b05=a02*a13-a03*a12,b06=a20*a31-a21*a30,b07=a20*a32-a22*a30,b08=a20*a33-a23*a30,b09=a21*a32-a22*a31,b10=a21*a33-a23*a31,b11=a22*a33-a23*a32;let det=1/(b00*b11-b01*b10+b02*b09+b03*b08-b04*b07+b05*b06);return[0,0,0,0,0,0,0,0,0,0,0,0,(a11*b07-a10*b09-a12*b06)*det,(a00*b09-a01*b07+a02*b06)*det,(a31*b01-a30*b03-a32*b00)*det];}
const bonePos = (n) => { const i = names.indexOf(n); const v = invert(ibm.getElement(i, [])); return [v[12], v[13], v[14]]; };   // where a bone sits in the rest pose, in the mesh's own space (metres, z up)
const idx = (list) => new Set(list.map(n => names.indexOf(n)).filter(i => i >= 0));
const side = (n) => ['L', 'R'].map(s => `Bip01 ${s} ${n}`);
const HANDS = idx(names.filter(n => / (Hand|Finger\d*)$/.test(n)));
const ARMS = idx([...side('UpperArm'), ...side('Forearm')]);
const TORSO = idx(['Bip01 Spine', 'Bip01 Spine1', 'Bip01 Spine2', 'Bip01 Pelvis', 'Bip01 Neck', ...side('Clavicle')]);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = (a) => Math.hypot(...a), nrm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

function read(p) {
  const P = p.getAttribute('POSITION'), N = p.getAttribute('NORMAL'), J = p.getAttribute('JOINTS_0'), W = p.getAttribute('WEIGHTS_0'), I = p.getIndices(), n = P.getCount();
  const v = []; for (let i = 0; i < n; i++) v.push({ p: P.getElement(i, []), n: N.getElement(i, []), j: J.getElement(i, []), w: W.getElement(i, []) });
  const tri = []; for (let i = 0; i < I.getCount(); i += 3) tri.push([I.getScalar(i), I.getScalar(i + 1), I.getScalar(i + 2)]);
  return { v, tri };
}
const weight = (vx, set) => vx.j.reduce((s, j, k) => s + (set.has(j) ? vx.w[k] : 0), 0);
function addPrim(name, verts, tris, color) {
  const mat = doc.createMaterial(`${prefix}_${name}`).setBaseColorFactor([...color, 1]).setRoughnessFactor(0.9).setMetallicFactor(0);
  const f32 = (arr, type) => doc.createAccessor().setType(type).setArray(new Float32Array(arr.flat())).setBuffer(buf);
  const p = doc.createPrimitive().setMaterial(mat)
    .setAttribute('POSITION', f32(verts.map(v => v.p), 'VEC3')).setAttribute('NORMAL', f32(verts.map(v => v.n), 'VEC3'))
    .setAttribute('TEXCOORD_0', f32(verts.map(v => v.uv), 'VEC2'))
    .setAttribute('JOINTS_0', doc.createAccessor().setType('VEC4').setArray(new Uint16Array(verts.flatMap(v => v.j))).setBuffer(buf))
    .setAttribute('WEIGHTS_0', f32(verts.map(v => v.w), 'VEC4'))
    .setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint16Array(tris.flat())).setBuffer(buf));
  mesh.addPrimitive(p); return tris.length;
}
// a copy of part of the character's own surface, pushed outward
function shell(src, keep, push, uvOf) {
  const map = new Map(), verts = [], tris = [];
  for (const t of src.tri) { if (!t.every(i => keep(src.v[i]))) continue;
    tris.push(t.map(i => { if (!map.has(i)) { const s = src.v[i], d = push(s); map.set(i, verts.length);
      verts.push({ p: [s.p[0] + s.n[0] * d, s.p[1] + s.n[1] * d, s.p[2] + s.n[2] * d], n: s.n, j: s.j, w: s.w, uv: uvOf(s) }); } return map.get(i); })); }
  return { verts, tris };
}
// a simple shape fixed to one bone
function rigid(points, tris, bone) { const j = names.indexOf(bone); return { verts: points.map(q => ({ p: q.p, n: q.n, uv: q.uv, j: [j, 0, 0, 0], w: [1, 0, 0, 0] })), tris }; }

const body = read(prim('body')), head = read(prim('head')), hair = prim('opacity') ? read(prim('opacity')) : { v: [], tri: [] };
const pelvis = bonePos('Bip01 Pelvis'), BAND = 0.075, report = {};
const shoulder = { L: bonePos('Bip01 L UpperArm'), R: bonePos('Bip01 R UpperArm') }, hand = { L: bonePos('Bip01 L Hand'), R: bonePos('Bip01 R Hand') };
const armDir = { L: nrm(sub(hand.L, shoulder.L)), R: nrm(sub(hand.R, shoulder.R)) };
const armSide = (vx) => { let l = 0, r = 0; vx.j.forEach((j, k) => { const n = names[j] || ''; if (/ L (UpperArm|Forearm)$/.test(n)) l += vx.w[k]; if (/ R (UpperArm|Forearm)$/.test(n)) r += vx.w[k]; }); return l + r < 0.5 ? null : (l > r ? 'L' : 'R'); };

let jacketBuilt = null;
if (want.has('jacket')) {
  // torso and arms down to the wrists, ending at the hip line; quilted bands run round the body and round each sleeve
  const HEM = pelvis[2] - 0.075;
  const keep = (vx) => weight(vx, TORSO) + weight(vx, ARMS) >= 0.5 && weight(vx, HANDS) < 0.35 && vx.p[2] >= HEM;
  const push = (vx) => 0.022 + 0.012 * Math.min(1, Math.max(0, (vx.p[2] - HEM) / 0.10));                 // 3.4 cm of padding, slimmer at the hem so it does not flare
  const uvOf = (vx) => { const s = armSide(vx); const along = s ? dot(sub(vx.p, shoulder[s]), armDir[s]) : vx.p[2]; return [0.5, along / BAND]; };
  const s = shell(body, keep, push, uvOf); jacketBuilt = { v: s.verts, tri: s.tris }; report.jacket = addPrim('jacket', s.verts, s.tris, hex(COL.jacket, [0.11, 0.16, 0.27]));
}
if (want.has('gloves')) {
  const s = shell(body, (vx) => weight(vx, HANDS) >= 0.5, () => 0.004, () => [0.5, 0.5]); report.gloves = addPrim('gloves', s.verts, s.tris, hex(COL.gloves, [0.06, 0.06, 0.07]));
}

const eyeL = bonePos('Bip01 LEye'), eyeR = names.includes('Bip01 REye') ? bonePos('Bip01 REye') : [-eyeL[0], eyeL[1], eyeL[2]], eyeZ = (eyeL[2] + eyeR[2]) / 2;
const headB = bonePos('Bip01 Head');
const F = nrm([(eyeL[0] + eyeR[0]) / 2 - headB[0], (eyeL[1] + eyeR[1]) / 2 - headB[1], 0]), S = [-F[1], F[0], 0];          // forward and sideways, level
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), se = (x, e) => Math.sign(x) * Math.abs(x) ** e;
// smooth normals from the triangles themselves; "same" names the vertex whose normal a seam copy shares; faces are turned outward
function finish(P, T) {
  const acc = P.map(() => [0, 0, 0]), of = (i) => P[i].same ?? i;
  for (const t of T) { const [a, b, c] = t.map(i => P[i].p), n = cross(sub(b, a), sub(c, a)); for (const i of t) { const k = of(i); acc[k][0] += n[0]; acc[k][1] += n[1]; acc[k][2] += n[2]; } }
  P.forEach((q, i) => { q.n = nrm(acc[of(i)]); });
  let out = 0; P.forEach(q => { out += dot(q.n, sub(q.p, q.ref)); });
  if (out < 0) { T.forEach(t => { const x = t[1]; t[1] = t[2]; t[2] = x; }); P.forEach(q => { q.n = q.n.map(v => -v); }); }
  return { verts: P.map(q => ({ p: q.p, n: q.n, uv: q.uv, j: q.j ?? [names.indexOf(q.bone), 0, 0, 0], w: q.w ?? [1, 0, 0, 0] })), tris: T };
}
const grid = (rows, cols, T, base = 0) => { for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const a = base + r * (cols + 1) + c, b = a + 1, c2 = a + cols + 1, d2 = c2 + 1; T.push([a, b, c2], [b, d2, c2]); } };

// ---------- the head, measured: a centre inside the skull and the skull's radius in every direction from it
const Z = [0, 0, 1], headPts = head.v.map(v => v.p), hairPts = hair.v.map(v => v.p);
const mid = (a) => (Math.min(...a) + Math.max(...a)) / 2, half = (a) => (Math.max(...a) - Math.min(...a)) / 2;
const skullPts = headPts.filter(p => p[2] >= eyeZ + 0.030);
const sv = skullPts.map(p => dot(sub(p, headB), S)), fv = skullPts.map(p => dot(sub(p, headB), F)), zv = skullPts.map(p => p[2]);
let cf = mid(fv); if (Math.abs(cf - 0.012) > 0.03 || half(fv) < 0.075) cf = 0.012;                       // a head mesh without its back: trust the bone
const cs = Math.abs(mid(sv)) > 0.01 ? 0 : mid(sv);
const C = [headB[0] + S[0] * cs + F[0] * cf, headB[1] + S[1] * cs + F[1] * cf, eyeZ + 0.035];
const rs0 = clamp(half(sv), 0.070, 0.092), rf0 = clamp(half(fv), 0.085, 0.110), rz0 = clamp(Math.max(...zv) - C[2], 0.082, 0.105);
const dirOf = (a, e) => { const ce = Math.cos(e), ca = Math.cos(a), sa = Math.sin(a); return [(S[0] * ca + F[0] * sa) * ce, (S[1] * ca + F[1] * sa) * ce, Math.sin(e)]; };   // a = 90 deg is straight ahead, e = 90 deg is up
const ell = (a, e) => { const ce = Math.cos(e); return 1 / Math.hypot(Math.cos(a) * ce / rs0, Math.sin(a) * ce / rf0, Math.sin(e) / rz0); };
const polar = (p, c) => { const d = sub(p, c), r = len(d) || 1e-6; return { r, u: [d[0] / r, d[1] / r, d[2] / r], p }; };
const headPol = headPts.map(p => polar(p, C)), SIG = 0.105, COSMAX = Math.cos(0.21);
const rCache = new Map();
function skullR(a, e) {                                                                                  // the head's own surface, averaged over a 6 degree spot; an oval where the mesh has no skull
  const key = Math.round(a * 4000) + ':' + Math.round(e * 4000); if (rCache.has(key)) return rCache.get(key);
  const u = dirOf(a, e); let sw = 0.15, sr = 0.15 * ell(a, e);
  for (const q of headPol) { const cd = dot(u, q.u); if (cd < COSMAX) continue; const ang = Math.acos(Math.min(1, cd)), w = Math.exp(-(ang * ang) / (2 * SIG * SIG)); sw += w; sr += w * q.r; }
  const r = sr / sw; rCache.set(key, r); return r; }
const COS4 = Math.cos(0.10); let pokeMax = 0;
function headMax(a, e) { const u = dirOf(a, e); let m = 0; for (const q of headPol) if (dot(u, q.u) > COS4) m = Math.max(m, q.r); return m; }   // the farthest bit of the head itself in a 6 degree spot: a tuft or a bun modelled into the head
let seedN = 12345; const rnd = () => { seedN = (seedN * 1664525 + 1013904223) >>> 0; return seedN / 4294967296; };

// a shell that follows the skull from a lower edge (its height given all round the head) up to the top of the head
function fittedShell({ zb, cuffH = 0, cuffOff = 0, crownOff, slackUp = 0, slackBack = 0, bulge = null, ribCuff = 0, ribCrown = 0, U = 64, KC = 8 }) {
  const cols = [];
  for (let iu = 0; iu < U; iu++) { const a = 2 * Math.PI * iu / U, sa = Math.sin(a), ca = Math.cos(a), z0 = zb(sa, ca);
    let lo = -1.3, hi = 1.2; for (let k = 0; k < 22; k++) { const m = (lo + hi) / 2; if (C[2] + (skullR(a, m) + crownOff) * Math.sin(m) < z0) lo = m; else hi = m; }
    const e0 = (lo + hi) / 2, dE = cuffH ? cuffH / (skullR(a, e0 + 0.3) + cuffOff) : 0; cols.push({ a, sa, ca, e0, ec: e0 + dE }); }
  const EP = 1.50, rows = [];
  rows.push({ f: (c) => ({ e: c.e0 + 0.03, off: 0.0015, s: 0 }), rib: 0 });                               // turned under, so nobody looks up into a hollow shell
  if (cuffH) { [[0, 0.75], [0.12, 1], [0.5, 1.12], [0.88, 1], [1, 0.72]].forEach(([t, k]) => rows.push({ f: (c) => ({ e: c.e0 + (c.ec - c.e0) * t, off: cuffOff * k, s: 0 }), rib: ribCuff }));
    rows.push({ f: (c) => ({ e: c.ec + 0.025, off: crownOff + 0.0008, s: 0 }), rib: ribCrown }); }
  else rows.push({ f: (c) => ({ e: c.e0, off: crownOff * 0.85, s: 0 }), rib: 0 });
  for (let k = 1; k <= KC; k++) rows.push({ f: (c) => { const b = c.ec + (cuffH ? 0.025 : 0); return { e: b + (EP - b) * k / KC, off: crownOff, s: k / KC }; }, rib: ribCrown });
  const pos = (c, iu, r) => { const q = r.f(c), ribA = r.rib * (1 - 0.7 * q.s) * (iu % 2 ? 1 : -1), d = dirOf(c.a, q.e); let R = skullR(c.a, q.e) + q.off + ribA;
    if (q.off > 0.002) { const earW = q.s > 0 ? 1 : 1 - clamp((Math.abs(c.ca) - 0.75) / 0.2, 0, 1), hm = headMax(c.a, q.e) + 0.004;      // cover a tuft of the head mesh that would poke through (not the ears)
      if (hm > R && earW > 0) { pokeMax = Math.max(pokeMax, hm - R); R += Math.min(hm - R, 0.02) * earW; } }
    const up = slackUp * q.s ** 1.6, fb = (bulge ? bulge(c.sa, q.s) : 0) - slackBack * q.s ** 2;
    return [C[0] + d[0] * R + F[0] * fb, C[1] + d[1] * R + F[1] * fb, C[2] + d[2] * R + up]; };
  const g = rows.map(r => cols.map((c, iu) => pos(c, iu, r))), vAt = [0], P = [], T = [];
  for (let r = 1; r < rows.length; r++) { let s = 0; for (let iu = 0; iu < U; iu++) s += len(sub(g[r][iu], g[r - 1][iu])); vAt.push(vAt[r - 1] + s / U / 0.02); }
  rows.forEach((r, ri) => { for (let iu = 0; iu <= U; iu++) { const q = { p: g[ri][iu % U], ref: C, uv: [iu / 2, vAt[ri]], bone: 'Bip01 Head' }; if (iu === U) q.same = ri * (U + 1); P.push(q); } });
  grid(rows.length - 1, U, T);
  const last = (rows.length - 1) * (U + 1), top = [0, 0, 0]; for (let iu = 0; iu < U; iu++) for (let k = 0; k < 3; k++) top[k] += g[rows.length - 1][iu][k] / U;
  top[2] += 0.0015; const pole = P.length; P.push({ p: top, ref: C, uv: [U / 4, vAt[vAt.length - 1] + 0.3], bone: 'Bip01 Head' });
  for (let iu = 0; iu < U; iu++) T.push([last + iu, last + iu + 1, pole]);
  return { P, T, cols, top, edge: g[1], U };
}
// a rough ball: a pom-pom or an ear pad. ax = three half-axes as vectors
function ball(c, ax, seg, rings, noise, uvOf) { const P = [], T = [];
  for (let r = 0; r <= rings; r++) for (let s = 0; s <= seg; s++) { const th = Math.PI * r / rings, ph = 2 * Math.PI * (s % seg) / seg, k = (r === 0 || r === rings) ? 1 : 1 + noise * (rnd() * 2 - 1);
    const d = [Math.sin(th) * Math.cos(ph) * k, Math.sin(th) * Math.sin(ph) * k, Math.cos(th) * k];
    const q = { p: [0, 1, 2].map(i => c[i] + ax[0][i] * d[0] + ax[1][i] * d[1] + ax[2][i] * d[2]), ref: c, uv: uvOf(r / rings, s / seg), bone: 'Bip01 Head' };
    if (s === seg) { q.same = r * (seg + 1); q.p = P[q.same].p; } P.push(q); }
  grid(rings, seg, T); return { P, T }; }
const join = (parts) => { const verts = [], tris = []; for (const part of parts) { const f = finish(part.P, part.T), b = verts.length; verts.push(...f.verts); tris.push(...f.tris.map(t => t.map(i => i + b))); } return { verts, tris }; };

// preview only (PREVIEW_CUT=1): take out the hair above the hat's lower edge, as the game does while the hat is worn
function cutHair(zb) { const pr = prim('opacity'); if (!pr || !process.env.PREVIEW_CUT) return; const Pa = pr.getAttribute('POSITION'), I = pr.getIndices(), keep = [];
  const above = (i) => { const p = Pa.getElement(i, []), d = sub(p, C), a = Math.atan2(dot(d, F), dot(d, S)); return p[2] > zb(Math.sin(a), Math.cos(a)) + 0.002; };
  for (let i = 0; i < I.getCount(); i += 3) { const t = [I.getScalar(i), I.getScalar(i + 1), I.getScalar(i + 2)]; if (!t.some(above)) keep.push(...t); }
  pr.setIndices(doc.createAccessor().setType('SCALAR').setArray(new Uint16Array(keep)).setBuffer(buf)); }
const ZB_TOQUE = (sa, ca) => eyeZ + 0.003 + 0.043 * sa - 0.013 * ca * ca, ZB_CAP = (sa, ca) => eyeZ + 0.028 + 0.024 * sa - 0.006 * ca * ca;
if (hatKind === 'toque' || hatKind === 'toque_pom') {
  cutHair(ZB_TOQUE);
  // a knitted toque: sits mid-forehead, comes down over the tops of the ears and to the nape, a folded ribbed cuff about a third of its height,
  // and a soft crown that stands a little above the skull and leans back, as wool does. Sized from the skull, not the hair.
  const sh = fittedShell({ zb: ZB_TOQUE, cuffH: 0.055, cuffOff: 0.0105, crownOff: 0.0050,
    slackUp: 0.010, slackBack: 0.012, ribCuff: 0.0022, ribCrown: 0.0013 });
  const parts = [sh];
  if (hatKind === 'toque_pom') { const rp = 0.036, c = [sh.top[0], sh.top[1], sh.top[2] + rp * 0.66];
    parts.push(ball(c, [[rp, 0, 0], [0, rp, 0], [0, 0, rp]], 16, 10, 0.05, (v, u) => [0.5 + 0.02 * rnd(), 0.1 + 0.02 * rnd()])); }
  const s = join(parts); report.hat = addPrim('hat', s.verts, s.tris, hex(COL.hat, [0.30, 0.09, 0.10])); report.hat_kind = hatKind; report.hat_poke_cm = +(pokeMax * 100).toFixed(1);
}
if (hatKind === 'cap') {
  // a baseball cap: a close crown that sits above the ears, the front standing a little more upright, and a curved bill
  cutHair(ZB_CAP);
  const sh = fittedShell({ zb: ZB_CAP, crownOff: 0.0055, U: 48, KC: 8,
    bulge: (sa, s) => 0.011 * Math.max(0, sa) ** 2 * Math.sin(Math.PI * Math.min(1, s * 1.6)) });
  const U = sh.U, PH = 1.08, bill = { P: [], T: [] }, NB = 4, TH = 0.004, idx = [];
  for (let iu = 0; iu < U; iu++) { const a = 2 * Math.PI * iu / U; let ph = a - Math.PI / 2; if (ph > Math.PI) ph -= 2 * Math.PI; if (Math.abs(ph) <= PH + 1e-6) idx.push({ iu, ph }); }
  idx.sort((x, y) => x.ph - y.ph);
  for (const layer of [0, 1]) for (const { iu, ph } of idx) for (let j = 0; j <= NB; j++) { const inner = sh.edge[iu], L = 0.074 * Math.sqrt(Math.max(0, 1 - (ph / PH) ** 2)), t = j / NB;
    const lat = dot(sub(inner, C), S), p = [inner[0] + F[0] * L * t, inner[1] + F[1] * L * t, inner[2] + 0.004 - 0.16 * L * t - 1.1 * lat * lat * t - layer * TH];
    bill.P.push({ p, ref: [p[0], p[1], p[2] + (layer ? TH : -TH)], uv: [ph, t], bone: 'Bip01 Head' }); }
  const n = idx.length; grid(n - 1, NB, bill.T, 0); grid(n - 1, NB, bill.T, n * (NB + 1));
  for (let i = 0; i < n - 1; i++) { const a = i * (NB + 1) + NB, b = a + NB + 1, c2 = a + n * (NB + 1), d2 = b + n * (NB + 1); bill.T.push([a, b, c2], [b, d2, c2]); }   // the front rim
  // the two faces are turned outward separately (a thin plate has no single inside point)
  const topF = { P: bill.P.slice(0, n * (NB + 1)), T: bill.T.slice(0, (n - 1) * NB * 2) };
  const botF = { P: bill.P.slice(n * (NB + 1)), T: bill.T.slice((n - 1) * NB * 2, (n - 1) * NB * 4).map(t => t.map(i => i - n * (NB + 1))) };
  const s = join([sh, topF, botF]); report.hat = addPrim('hat', s.verts, s.tris, hex(COL.hat, [0.07, 0.09, 0.14])); report.hat_kind = 'cap'; report.hat_poke_cm = +(pokeMax * 100).toFixed(1);
}
if (want.has('muffs')) {
  // ear muffs: a soft pad over each ear and a narrow band over the top of the head, resting on the hair
  const all = [...headPts, ...hairPts], zE0 = eyeZ - 0.018, pads = [], side = [1, -1];
  const earOf = (sg) => { const near = headPts.filter(p => Math.abs(p[2] - zE0) < 0.03).map(p => ({ p, l: sg * dot(sub(p, C), S) })).sort((x, y) => y.l - x.l).slice(0, 10);
    const f = near.reduce((s, q) => s + dot(sub(q.p, C), F), 0) / near.length, z = near.reduce((s, q) => s + q.p[2], 0) / near.length;
    const fe = clamp(f, -0.03, 0.01), ze = clamp(z, eyeZ - 0.035, eyeZ - 0.005);
    let lat = near[0].l; for (const p of all) { const d = sub(p, C); if (Math.abs(dot(d, F) - fe) < 0.03 && Math.abs(p[2] - ze) < 0.035) lat = Math.max(lat, sg * dot(d, S)); }
    return { f: fe, z: ze, lat: Math.min(lat, near[0].l + 0.03) + 0.010 }; };
  const ears = side.map(earOf), fe = (ears[0].f + ears[1].f) / 2, C2 = [C[0] + F[0] * fe, C[1] + F[1] * fe, C[2]];
  const parts = [];
  ears.forEach((e, k) => { const c = [C2[0] + S[0] * side[k] * e.lat, C2[1] + S[1] * side[k] * e.lat, e.z];
    parts.push(ball(c, [[S[0] * 0.021, S[1] * 0.021, 0], [F[0] * 0.040, F[1] * 0.040, 0], [0, 0, 0.046]], 14, 8, 0.07, (v, u) => [u * 4, v * 4])); pads.push(c); });
  // the band: over the head in the plane of the ears, on top of the hair
  const NB = 28, allPol = all.map(p => polar(p, C2)), th0 = Math.atan2(pads[0][2] - C2[2], dot(sub(pads[0], C2), S)), th1 = Math.PI - Math.atan2(pads[1][2] - C2[2], -dot(sub(pads[1], C2), S));
  const raw = []; for (let i = 0; i <= NB; i++) { const th = th0 + (th1 - th0) * i / NB, u = [S[0] * Math.cos(th), S[1] * Math.cos(th), Math.sin(th)]; const near = [];
    for (const q of allPol) if (dot(u, q.u) > 0.985 && Math.abs(dot(sub(q.p, C2), F)) < 0.03) near.push(q.r); near.sort((x, y) => y - x);
    const r = near.length ? near[Math.min(near.length - 1, Math.floor(near.length * 0.5))] : 0.085; raw.push({ th, u, r: clamp(r, 0.080, skullR(th <= Math.PI / 2 ? 0 : Math.PI, th <= Math.PI / 2 ? th : Math.PI - th) + 0.013) }); }
  const sm = raw.map((q, i) => { let s = 0, n = 0; for (let k = -2; k <= 2; k++) if (raw[i + k]) { s += raw[i + k].r; n++; } return s / n; });
  const rEnd = [len(sub(pads[0], C2)), len(sub(pads[1], C2))], band = { P: [], T: [] };
  raw.forEach((q, i) => { const t = i / NB, w = Math.min(1, Math.min(t, 1 - t) * 6), R = (sm[i] + 0.005) * w + (t < 0.5 ? rEnd[0] : rEnd[1]) * (1 - w), ctr = [C2[0] + q.u[0] * R, C2[1] + q.u[1] * R, C2[2] + q.u[2] * R];
    [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].forEach(([wf, wn], k) => { const p = [ctr[0] + F[0] * wf * 0.011 + q.u[0] * wn * 0.003, ctr[1] + F[1] * wf * 0.011 + q.u[1] * wn * 0.003, ctr[2] + q.u[2] * wn * 0.003];
      const v = { p, ref: ctr, uv: [k / 4, t * 8], bone: 'Bip01 Head' }; if (k === 4) v.same = i * 5; band.P.push(v); }); });
  grid(NB, 4, band.T); parts.push(band);
  const s = join(parts); report.muffs = addPrim('muffs', s.verts, s.tris, hex(COL.muffs, [0.75, 0.72, 0.66]));
}
if (want.has('scarf')) {
  // A scarf that lies on the collar and shoulders and moves with them. Every point is set just outside the outermost
  // surface under it (the jacket where there is one, otherwise the body) and takes the bone weights of that surface,
  // so the jacket cannot come through it in any pose. One turn round the neck, thick and rounded, and one end hanging
  // down the chest that follows the chest across its width.
  const jk = jacketBuilt || (prim('jacket') ? read(prim('jacket')) : null);
  const neck = bonePos('Bip01 Neck'), zc0 = neck[2] + 0.030, ring = [...body.v, ...head.v].filter(v => Math.abs(v.p[2] - zc0) < 0.02).map(v => v.p);
  const cx = ring.reduce((s, p) => s + p[0], 0) / ring.length, cy = ring.reduce((s, p) => s + p[1], 0) / ring.length;
  const R0 = Math.min(0.082, Math.max(...ring.map(p => Math.hypot(p[0] - cx, p[1] - cy))) + 0.006), TH = 0.024, U = 40, V = 6, NV2 = 2 * V, P = [], T = [];
  // the surfaces the scarf may rest on, as triangles in (side, forward, up) round the neck's axis
  const loc = (p) => { const dx = p[0] - cx, dy = p[1] - cy; return [dx * S[0] + dy * S[1], dx * F[0] + dy * F[1], p[2]]; };
  const layers = [jk, body, { v: head.v, tri: head.tri.filter(t => t.every(i => head.v[i].p[2] < eyeZ - 0.085)) }].filter(Boolean);
  const tris3 = [], pts = [];
  for (const m of layers) { for (const t of m.tri) { const q = t.map(i => loc(m.v[i].p)); const z0 = Math.min(q[0][2], q[1][2], q[2][2]), z1 = Math.max(q[0][2], q[1][2], q[2][2]); if (z1 > zc0 - 0.45 && z0 < zc0 + 0.12) tris3.push({ q, z0, z1 }); }
    for (const v of m.v) if (Math.abs(v.p[2] - zc0) < 0.45) pts.push(v); }
  const cache = new Map();
  const slice = (z) => { const key = Math.round(z * 2000); if (cache.has(key)) return cache.get(key); const segs = [];
    for (const t of tris3) { if (t.z0 > z || t.z1 < z) continue; const c = [];
      for (let e = 0; e < 3; e++) { const a = t.q[e], b = t.q[(e + 1) % 3]; if ((a[2] - z) * (b[2] - z) < 0 || (a[2] === z && b[2] !== z)) { const f = (z - a[2]) / (b[2] - a[2]); c.push([a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]); } }
      if (c.length >= 2) segs.push([c[0], c[1]]); }
    cache.set(key, segs); return segs; };
  // how far out the outermost surface is, seen from the axis in direction a at height z
  const rSurf = (a, z) => { const dx = Math.cos(a), dy = Math.sin(a); let m = -1;
    for (const [p, q] of slice(z)) { const ex = q[0] - p[0], ey = q[1] - p[1], den = dx * ey - dy * ex; if (Math.abs(den) < 1e-9) continue;
      const t = (p[0] * ey - p[1] * ex) / den, u = (p[0] * dy - p[1] * dx) / den; if (t > 0 && u >= -0.001 && u <= 1.001 && t > m) m = t; }
    return m < 0 ? R0 : m; };
  // how far forward the frontmost surface is at height z, lat to the side
  const frontAt = (z, lat) => { let m = -Infinity; for (const [p, q] of slice(z)) { if ((p[0] - lat) * (q[0] - lat) > 0 || p[0] === q[0]) continue; const f = (lat - p[0]) / (q[0] - p[0]), y = p[1] + (q[1] - p[1]) * f; if (y > m) m = y; } return m; };
  const nearest = (p) => { let b = null, bd = 1e9; for (const v of pts) { const d = (v.p[0] - p[0]) ** 2 + (v.p[1] - p[1]) ** 2 + (v.p[2] - p[2]) ** 2; if (d < bd) { bd = d; b = v; } } return b; };
  const smoothRing = (arr, passes, keepMax) => { let a = arr.slice(); const n = a.length; for (let k = 0; k < passes; k++) a = a.map((v, i) => 0.25 * a[(i + n - 1) % n] + 0.5 * v + 0.25 * a[(i + 1) % n]); return keepMax ? a.map((v, i) => Math.max(v, arr[i])) : a; };
  const RMAX = R0 + 0.070, cols = [];
  for (let iu = 0; iu < U; iu++) { const a = 2 * Math.PI * iu / U, sa = Math.sin(a);
    const zTop = zc0 + 0.036 - 0.014 * sa, zLim = zc0 - 0.058 - 0.022 * Math.max(0, sa); let zBot = zLim;
    for (let z = zTop - 0.02; z >= zLim; z -= 0.004) if (rSurf(a, z) > RMAX) { zBot = z + 0.006; break; }                  // it rests where the shoulder gets wide
    cols.push({ a, sa, zTop, zBot }); }
  smoothRing(cols.map(c => c.zBot), 3, true).forEach((z, i) => { cols[i].zBot = z; });
  const RS = cols.map(c => { const r = []; for (let k = 0; k <= V; k++) r.push(Math.min(rSurf(c.a, c.zTop + (c.zBot - c.zTop) * k / V), RMAX + 0.012)); return r; });
  for (let k = 0; k <= V; k++) smoothRing(RS.map(r => r[k]), 2, true).forEach((v, i) => { RS[i][k] = v; });
  const zBotFront = cols[U / 4].zBot;
  for (let iu = 0; iu <= U; iu++) { const c = cols[iu % U], a = c.a, ca = Math.cos(a), sa = c.sa, d = [S[0] * ca + F[0] * sa, S[1] * ca + F[1] * sa], rs = RS[iu % U].slice();
    for (let k = 1; k <= V; k++) rs[k] = Math.max(rs[k], rs[k - 1] - 0.012);                                               // no sudden step inward below a ledge
    const thick = TH * (1 + 0.30 * Math.max(0, sa) ** 2), ph = 2.1 * Math.sin(3 * a) + 0.9 * Math.sin(5 * a + 1), sect = [];
    for (let k = 0; k <= V; k++) { const t = k / V, z = c.zTop + (c.zBot - c.zTop) * t; sect.push({ z, r: rs[k] + 0.004 + thick * (0.32 + 0.68 * Math.sin(Math.PI * t) ** 0.7) + 0.0028 * Math.cos(3 * Math.PI * t + ph), rs: rs[k] }); }
    for (let k = V - 1; k >= 1; k--) { const z = c.zTop + (c.zBot - c.zTop) * k / V; sect.push({ z, r: rs[k] + 0.0025, rs: rs[k] }); }
    const zm = (c.zTop + c.zBot) / 2, rm = rs[V >> 1] + 0.004 + thick * 0.3;
    for (let iv = 0; iv <= NV2; iv++) { const g = sect[iv % NV2], inner = [cx + d[0] * g.rs, cy + d[1] * g.rs, g.z], nv = nearest(inner);
      const q = { p: [cx + d[0] * g.r, cy + d[1] * g.r, g.z], ref: [cx + d[0] * rm, cy + d[1] * rm, zm], uv: [iv / NV2 * 10, iu / U * 28], j: nv.j, w: nv.w };
      if (iu === U || iv === NV2) q.same = (iu % U) * (NV2 + 1) + (iv % NV2); P.push(q); } }
  grid(U, NV2, T);
  // the hanging end: nine rows down the chest, five points across, each set on the surface in front of it
  const lat0 = 0.034, W = 0.086, T2 = 0.013, L = 0.27, ROWS = 9, NC = 4, NS2 = 2 * NC, base = P.length;
  const topZ = zBotFront + 0.030, prev = new Array(NC + 1).fill(null);
  for (let r = 0; r <= ROWS; r++) { const z = topZ - L * r / ROWS, lat = lat0 + 0.018 * r / ROWS, w = W * (r === ROWS ? 0.94 : 1), fs = [];
    for (let c = 0; c <= NC; c++) { const dl = -w / 2 + w * c / NC; let f = frontAt(z, lat + dl); if (!Number.isFinite(f)) f = prev[c] ?? R0;
      if (prev[c] !== null) f = Math.max(f, prev[c] - 0.006); prev[c] = f; fs.push({ dl, f }); }                  // it may hang clear of the body, never dive into it
    const sect = []; for (let c = 0; c <= NC; c++) sect.push({ dl: fs[c].dl, f: fs[c].f + 0.004 + T2 * (0.55 + 0.45 * Math.sin(Math.PI * c / NC)), fi: fs[c].f });
    for (let c = NC - 1; c >= 1; c--) sect.push({ dl: fs[c].dl, f: fs[c].f + 0.0025, fi: fs[c].f });
    const fm = fs[NC >> 1].f + 0.004 + T2 * 0.4;
    for (let k = 0; k <= NS2; k++) { const g = sect[k % NS2], inner = [cx + S[0] * (lat + g.dl) + F[0] * g.fi, cy + S[1] * (lat + g.dl) + F[1] * g.fi, z], nv = nearest(inner);
      const q = { p: [cx + S[0] * (lat + g.dl) + F[0] * g.f, cy + S[1] * (lat + g.dl) + F[1] * g.f, z], ref: [cx + S[0] * lat + F[0] * fm, cy + S[1] * lat + F[1] * fm, z], uv: [k / NS2 * 10, r / ROWS * 13], j: nv.j, w: nv.w };
      if (k === NS2) q.same = base + r * (NS2 + 1); P.push(q); } }
  const T3 = []; grid(ROWS, NS2, T3, base);
  const last = base + ROWS * (NS2 + 1), endc = { p: [0, 0, 0], ref: [0, 0, 0], uv: [5, 13.4], j: P[last].j, w: P[last].w };
  for (let k = 0; k < 3; k++) endc.p[k] = (P[last].p[k] + P[last + NC].p[k]) / 2;
  endc.p[2] -= 0.004; endc.ref = [endc.p[0], endc.p[1], endc.p[2] + 0.05]; P.push(endc); for (let k = 0; k < NS2; k++) T3.push([last + k + 1, last + k, P.length - 1]);
  // the two pieces are turned outward separately
  const loop = finish(P.slice(0, base), T), endP = P.slice(base).map(q => ({ ...q, same: q.same === undefined ? undefined : q.same - base })), end = finish(endP, T3.map(t => t.map(i => i - base)));
  const verts = [...loop.verts, ...end.verts], tris = [...loop.tris, ...end.tris.map(t => t.map(i => i + loop.verts.length))];
  report.scarf = addPrim('scarf', verts, tris, hex(COL.scarf, [0.55, 0.50, 0.42]));
}
await io.write(out, doc);
console.log(JSON.stringify({ file: out, added_triangles: report }));
