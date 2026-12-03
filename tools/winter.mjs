// Adds winter clothing to a converted character: a padded jacket, gloves, a knitted hat and a scarf.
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
const eyeZ = bonePos('Bip01 LEye')[2];
if (want.has('hat')) {
  // a knitted hat: half an egg that encloses the top of the skull and the hair above the brow, with a rolled band at its edge
  const brow = eyeZ + 0.040, pts = [...head.v, ...hair.v].filter(v => v.p[2] >= brow).map(v => v.p);
  const mn = [0, 1, 2].map(k => Math.min(...pts.map(p => p[k]))), mx = [0, 1, 2].map(k => Math.max(...pts.map(p => p[k])));
  const c = [(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, brow], r = [Math.min(0.125, (mx[0] - mn[0]) / 2 + 0.008), Math.min(0.14, (mx[1] - mn[1]) / 2 + 0.008), Math.min(0.15, mx[2] - brow + 0.012)];
  const P = [], T = [], U = 20, V = 9;
  for (let iv = 0; iv <= V; iv++) for (let iu = 0; iu <= U; iu++) { const a = 2 * Math.PI * iu / U, t = (Math.PI / 2) * iv / V;
    const bulge = iv <= 1 ? 1.07 : 1;                                                               // the rolled band
    const d = [Math.cos(a) * Math.cos(t), Math.sin(a) * Math.cos(t), Math.sin(t)];
    P.push({ p: [c[0] + d[0] * r[0] * bulge, c[1] + d[1] * r[1] * bulge, c[2] - 0.012 + d[2] * (r[2] + 0.012)], n: nrm([d[0] / r[0], d[1] / r[1], d[2] / r[2]]), uv: [iu / U * 6, iv / V * 3] }); }
  for (let iv = 0; iv < V; iv++) for (let iu = 0; iu < U; iu++) { const a = iv * (U + 1) + iu, b = a + 1, c2 = a + U + 1, d2 = c2 + 1; T.push([a, b, c2], [b, d2, c2]); }
  const s = rigid(P, T, 'Bip01 Head'); report.hat = addPrim('hat', s.verts, s.tris, [0.30, 0.09, 0.10]);
}
if (want.has('scarf')) {
  // a scarf wound once round the neck: a ring sized from the neck itself, fixed to the neck bone
  const neck = bonePos('Bip01 Neck'), zc = neck[2] + 0.035, ring = [...body.v, ...head.v].filter(v => Math.abs(v.p[2] - zc) < 0.02).map(v => v.p);
  const cx = ring.reduce((s, p) => s + p[0], 0) / ring.length, cy = ring.reduce((s, p) => s + p[1], 0) / ring.length;
  const R = Math.min(0.085, Math.max(...ring.map(p => Math.hypot(p[0] - cx, p[1] - cy))) + 0.012), r = 0.032, P = [], T = [], U = 20, V = 8;
  for (let iu = 0; iu <= U; iu++) for (let iv = 0; iv <= V; iv++) { const a = 2 * Math.PI * iu / U, b = 2 * Math.PI * iv / V;
    const d = [Math.cos(a) * Math.cos(b), Math.sin(a) * Math.cos(b), Math.sin(b)];
    P.push({ p: [cx + Math.cos(a) * R + d[0] * r, cy + Math.sin(a) * R + d[1] * r, zc + d[2] * r * 1.25], n: d, uv: [iu / U * 10, iv / V] }); }
  for (let iu = 0; iu < U; iu++) for (let iv = 0; iv < V; iv++) { const a = iu * (V + 1) + iv, b = a + 1, c2 = a + V + 1, d2 = c2 + 1; T.push([a, c2, b], [b, c2, d2]); }
  const s = rigid(P, T, 'Bip01 Neck'); report.scarf = addPrim('scarf', s.verts, s.tris, [0.55, 0.50, 0.42]);
}
await io.write(out, doc);
console.log(JSON.stringify({ file: out, added_triangles: report }));
