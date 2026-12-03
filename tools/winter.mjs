// Adds winter clothing to a converted character: a padded jacket, gloves, a knitted hat and a scarf.
// Version 2: the hat is a ribbed toque with a folded cuff that sits on the skull, and the scarf is a flat wrap with one hanging end.
// A part that the input model already has is taken out and built again, so this can be run over an earlier winter model.
// Nothing is modelled by hand. The jacket and gloves are the character's own surface, copied, pushed outward a little and
// given the same bone weights, so they follow every motion clip exactly. The hat and scarf are simple shapes fixed to the head and neck bones.
// New parts are extra primitives named <prefix>_jacket, _gloves, _hat, _scarf: hide them to get the character as before.
// Usage: node winter.mjs <in.glb> <out.glb> [parts=jacket,gloves,hat,scarf]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const [inp, out, partsArg] = process.argv.slice(2); const want = new Set((partsArg || 'jacket,gloves,hat,scarf').split(','));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(inp); const root = doc.getRoot();
const skin = root.listSkins()[0], joints = skin.listJoints(), names = joints.map(j => j.getName()), ibm = skin.getInverseBindMatrices();
const mesh = root.listMeshes()[0], buf = root.listBuffers()[0];
const prim = (suffix) => mesh.listPrimitives().find(p => p.getMaterial().getName().endsWith('_' + suffix));
const prefix = mesh.listPrimitives()[0].getMaterial().getName().split('_')[0];
const hadJacket = !!prim('jacket');
for (const s of want) { const p = prim(s); if (p) { const m = p.getMaterial(); const acc = [...p.listAttributes(), p.getIndices()]; mesh.removePrimitive(p); p.dispose(); acc.forEach(a => { if (a && a.listParents().length <= 1) a.dispose(); }); if (m) m.dispose(); } }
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

if (want.has('jacket')) {
  // torso and arms down to the wrists, ending at the hip line; quilted bands run round the body and round each sleeve
  const HEM = pelvis[2] - 0.075;
  const keep = (vx) => weight(vx, TORSO) + weight(vx, ARMS) >= 0.5 && weight(vx, HANDS) < 0.35 && vx.p[2] >= HEM;
  const push = (vx) => 0.022 + 0.012 * Math.min(1, Math.max(0, (vx.p[2] - HEM) / 0.10));                 // 3.4 cm of padding, slimmer at the hem so it does not flare
  const uvOf = (vx) => { const s = armSide(vx); const along = s ? dot(sub(vx.p, shoulder[s]), armDir[s]) : vx.p[2]; return [0.5, along / BAND]; };
  const s = shell(body, keep, push, uvOf); report.jacket = addPrim('jacket', s.verts, s.tris, [0.11, 0.16, 0.27]);
}
if (want.has('gloves')) {
  const s = shell(body, (vx) => weight(vx, HANDS) >= 0.5, () => 0.004, () => [0.5, 0.5]); report.gloves = addPrim('gloves', s.verts, s.tris, [0.06, 0.06, 0.07]);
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
  return { verts: P.map(q => ({ p: q.p, n: q.n, uv: q.uv, j: [names.indexOf(q.bone), 0, 0, 0], w: [1, 0, 0, 0] })), tris: T };
}
const grid = (rows, cols, T, base = 0) => { for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const a = base + r * (cols + 1) + c, b = a + 1, c2 = a + cols + 1, d2 = c2 + 1; T.push([a, b, c2], [b, d2, c2]); } };

if (want.has('hat')) {
  // a knitted toque: a folded, ribbed cuff round the head just above the brow, lower at the back and over the tops of the ears,
  // and a ribbed crown with a little slack at the back. It is sized from the skull, not from the hair, so it sits on the head.
  const brow = eyeZ + 0.032, skull = head.v.filter(v => v.p[2] >= eyeZ + 0.030).map(v => v.p);
  const sv = skull.map(p => dot(sub(p, headB), S)), fv = skull.map(p => dot(sub(p, headB), F)), zv = skull.map(p => p[2]);
  const mid = (a) => (Math.min(...a) + Math.max(...a)) / 2, half = (a) => (Math.max(...a) - Math.min(...a)) / 2;
  let cf = mid(fv); const cfBone = 0.012; if (Math.abs(cf - cfBone) > 0.03 || half(fv) < 0.075) cf = cfBone;        // a head mesh without its back: trust the bone
  const cs = Math.abs(mid(sv)) > 0.01 ? 0 : mid(sv);
  const rs = clamp(half(sv) + 0.014, 0.088, 0.108), rf = clamp(half(fv) + 0.014, 0.104, 0.128), top = clamp(Math.max(...zv) + 0.022, brow + 0.118, brow + 0.160);
  const c = [headB[0] + S[0] * cs + F[0] * cf, headB[1] + S[1] * cs + F[1] * cf];
  const U = 48, CUFF = 0.056, VC = 8, P = [], T = [];
  const at = (iu, o, zrel, scale, back) => { const a = 2 * Math.PI * iu / U, ca = Math.cos(a), sa = Math.sin(a);       // sa = +1 straight ahead
    const brim = brow - (0.045 * (1 - sa) / 2 + 0.014 * ca * ca), s = (rs + o) * ca * scale, f = (rf + o) * sa * scale - back;
    return { p: [c[0] + S[0] * s + F[0] * f, c[1] + S[1] * s + F[1] * f, zrel(brim)], ref: [c[0], c[1], brow + 0.03] }; };
  const rib = (iu, amp) => (iu % 2 ? amp : -amp);
  const rowsDef = [
    (iu) => at(iu, -0.004, (b) => b + 0.004, 1, 0),
    (iu) => at(iu, 0.011 + rib(iu, 0.002), (b) => b, 1, 0),
    (iu) => at(iu, 0.0125 + rib(iu, 0.002), (b) => b + CUFF / 2, 1, 0),
    (iu) => at(iu, 0.011 + rib(iu, 0.002), (b) => b + CUFF, 1, 0),
    (iu) => at(iu, 0.003, (b) => b + CUFF + 0.003, 1, 0),
  ];
  for (let k = 1; k <= VC; k++) { const ph = (Math.PI / 2) * k / VC, sc = Math.cos(ph) ** 0.8, up = Math.sin(ph);
    rowsDef.push((iu) => at(iu, 0.003 + rib(iu, 0.0008) * sc, (b) => { const z0 = b + CUFF + 0.003; return z0 + (top - z0) * up; }, sc, 0.012 * up * up)); }
  rowsDef.forEach((row, r) => { for (let iu = 0; iu <= U; iu++) { const q = row(iu % U); q.uv = [iu / U * 6, r / (rowsDef.length - 1) * 3]; q.bone = 'Bip01 Head'; if (iu === U) q.same = r * (U + 1); P.push(q); } });
  grid(rowsDef.length - 1, U, T);
  const s = finish(P, T); report.hat = addPrim('hat', s.verts, s.tris, [0.30, 0.09, 0.10]);
  report.hat_fit = { rs: +rs.toFixed(3), rf: +rf.toFixed(3), cf: +cf.toFixed(3), top: +(top - brow).toFixed(3), skull: skull.length };
}
if (want.has('scarf')) {
  // a scarf wound once round the neck: a flat band standing on the collar, a little lower in front, with soft folds,
  // and one end hanging down the chest. The band follows the neck bone; the hanging end follows the upper spine.
  const neck = bonePos('Bip01 Neck'), zc0 = neck[2] + 0.030, ring = [...body.v, ...head.v].filter(v => Math.abs(v.p[2] - zc0) < 0.02).map(v => v.p);
  const cx = ring.reduce((s, p) => s + p[0], 0) / ring.length, cy = ring.reduce((s, p) => s + p[1], 0) / ring.length;
  const R0 = Math.min(0.082, Math.max(...ring.map(p => Math.hypot(p[0] - cx, p[1] - cy))) + 0.006), H = 0.078, TH = 0.026, U = 32, V = 12, P = [], T = [];
  for (let iu = 0; iu <= U; iu++) for (let iv = 0; iv <= V; iv++) { const a = 2 * Math.PI * (iu % U) / U, ca = Math.cos(a), sa = Math.sin(a), b = 2 * Math.PI * (iv % V) / V;
    const zc = zc0 - 0.012 * sa, zo = (H / 2) * se(Math.sin(b), 0.6); let ro = (TH / 2) * se(Math.cos(b), 0.6);
    if (zo < 0) ro += 0.008 * (-zo / (H / 2));                                                        // wider where it rests on the collar
    if (Math.cos(b) > 0) ro += 0.0022 * Math.cos(3 * Math.PI * zo / (H / 2)) * Math.cos(b);            // folds
    const Rc = R0 + TH / 2, d = [S[0] * ca + F[0] * sa, S[1] * ca + F[1] * sa];
    const q = { p: [cx + d[0] * (Rc + ro), cy + d[1] * (Rc + ro), zc + zo], ref: [cx + d[0] * Rc, cy + d[1] * Rc, zc], uv: [iu / U * 10, iv / V], bone: 'Bip01 Neck' };
    if (iu === U || iv === V) q.same = (iu % U) * (V + 1) + (iv % V); P.push(q); }
  grid(U, V, T);
  // the hanging end
  const spine = names.includes('Bip01 Spine2') ? 'Bip01 Spine2' : 'Bip01 Spine1', torso = body.v.filter(vx => weight(vx, TORSO) >= 0.5).map(v => v.p);
  const off = hadJacket || want.has('jacket') ? 0.040 : 0.012, lat0 = 0.038, W = 0.084, T2 = 0.014, L = 0.25, ROWS = 7, base = P.length;
  const frontAt = (z, lat) => { let m = -Infinity; for (const p of torso) { if (Math.abs(p[2] - z) < 0.025 && Math.abs(dot(sub(p, [cx, cy, 0]), S) - lat) < 0.045) m = Math.max(m, dot(sub(p, [cx, cy, 0]), F)); } return m; };
  const topZ = zc0 - 0.012 - H / 2 + 0.03, fTop = R0 + TH + 0.004; let prev = fTop;
  for (let r = 0; r <= ROWS; r++) { const z = topZ - L * r / ROWS, lat = lat0 + 0.018 * r / ROWS, fa = frontAt(z, lat);
    let fw = Math.max(Number.isFinite(fa) ? fa + off : prev, r <= 1 ? fTop : -Infinity); fw = clamp(fw, prev - 0.03, prev + 0.03); prev = fw;
    const w = W * (r === ROWS ? 0.96 : 1), ring4 = [[-w / 2, T2 / 2], [w / 2, T2 / 2], [w / 2, -T2 / 2], [-w / 2, -T2 / 2], [-w / 2, T2 / 2]];
    ring4.forEach(([dl, df], k) => { const q = { p: [cx + S[0] * (lat + dl) + F[0] * (fw + df), cy + S[1] * (lat + dl) + F[1] * (fw + df), z], ref: [cx + S[0] * lat + F[0] * fw, cy + S[1] * lat + F[1] * fw, z], uv: [k / 4 * 2, r / ROWS * 4], bone: spine }; if (k === 4) q.same = base + r * 5; P.push(q); }); }
  const T3 = []; grid(ROWS, 4, T3, base);
  const endc = { p: [0, 0, 0], ref: [0, 0, 0], uv: [0.5, 4.2], bone: spine }, last = base + ROWS * 5; for (let k = 0; k < 3; k++) endc.p[k] = (P[last].p[k] + P[last + 2].p[k]) / 2;
  endc.p[2] -= 0.004; endc.ref = [endc.p[0], endc.p[1], endc.p[2] + 0.05]; P.push(endc); for (let k = 0; k < 4; k++) T3.push([last + k + 1, last + k, P.length - 1]);
  // the two pieces are turned outward separately
  const loop = finish(P.slice(0, base), T), endP = P.slice(base).map(q => ({ ...q, same: q.same === undefined ? undefined : q.same - base })), end = finish(endP, T3.map(t => t.map(i => i - base)));
  const verts = [...loop.verts, ...end.verts], tris = [...loop.tris, ...end.tris.map(t => t.map(i => i + loop.verts.length))];
  report.scarf = addPrim('scarf', verts, tris, [0.55, 0.50, 0.42]);
}
await io.write(out, doc);
console.log(JSON.stringify({ file: out, added_triangles: report }));
