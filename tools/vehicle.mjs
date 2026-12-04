// Turn the Khronos "Car Concept" sample model into game-ready files: logos removed, parts regrouped so wheels,
// doors and the steering wheel can move, three levels of detail, and no embedded pictures.
//
// Usage: node vehicle.mjs <CarConcept.glb> <output folder>
// Writes <out>/car_concept_lod0.glb, _lod1.glb, _lod2.glb, <out>/src_ao.png, <out>/src_dashboard.png and <out>/facts.json.
// (tools/vehicle_pictures.py then makes the WebP pictures and the two palette strips.)
//
// What is removed: every Khronos and 3D Commerce logo (the plate picture, the glowing decals, the lettering on the
// tyre walls, the emblem on the steering wheel), the colour-variant machinery, and materials three.js would need
// extra passes for (glass transmission, iridescence). What is kept: shape, the second UV set with its baked
// shading (ambient occlusion), the dashboard's gauge picture.
import { NodeIO, Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weldPrimitive, simplifyPrimitive, compactPrimitive, prune, dedup, quantize } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import fs from 'fs';

const [, , srcFile, outDir] = process.argv;
fs.mkdirSync(outDir, { recursive: true });
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const src = await io.read(srcFile);
const root = src.getRoot();
await MeshoptSimplifier.ready;

// ---------- small matrix helpers (column-major 4x4, as glTF) ----------
const mul = (a, b) => { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const rigidInv = (m) => { // inverse of rotation + translation
  const o = [m[0], m[4], m[8], 0, m[1], m[5], m[9], 0, m[2], m[6], m[10], 0, 0, 0, 0, 1];
  o[12] = -(o[0] * m[12] + o[4] * m[13] + o[8] * m[14]); o[13] = -(o[1] * m[12] + o[5] * m[13] + o[9] * m[14]); o[14] = -(o[2] * m[12] + o[6] * m[13] + o[10] * m[14]); return o; };
const tp = (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]];
const det3 = (m) => m[0] * (m[5] * m[10] - m[9] * m[6]) - m[4] * (m[1] * m[10] - m[9] * m[2]) + m[8] * (m[1] * m[6] - m[5] * m[2]);
const normalMat = (m) => { // inverse transpose of the upper 3x3, row-major 3x3 out
  const a = m[0], b = m[4], c = m[8], d = m[1], e = m[5], f = m[9], g = m[2], h = m[6], i = m[10]; const D = det3(m);
  return [(e * i - f * h) / D, (f * g - d * i) / D, (d * h - e * g) / D, (c * h - b * i) / D, (a * i - c * g) / D, (b * g - a * h) / D, (b * f - c * e) / D, (c * d - a * f) / D, (a * e - b * d) / D]; };
const tn = (n3, v) => { const o = [n3[0] * v[0] + n3[1] * v[1] + n3[2] * v[2], n3[3] * v[0] + n3[4] * v[1] + n3[5] * v[2], n3[6] * v[0] + n3[7] * v[1] + n3[8] * v[2]]; const l = Math.hypot(...o) || 1; return o.map(x => x / l); };
const translation = (p) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, p[0], p[1], p[2], 1];
const norm = (v) => { const l = Math.hypot(...v); return v.map(x => x / l); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const quatFromBasis = (x, y, z) => { // rotation matrix columns -> quaternion [x,y,z,w]
  const m00 = x[0], m10 = x[1], m20 = x[2], m01 = y[0], m11 = y[1], m21 = y[2], m02 = z[0], m12 = z[1], m22 = z[2]; const t = m00 + m11 + m22; let q;
  if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s / 4]; }
  else if (m00 > m11 && m00 > m22) { const s = Math.sqrt(1 + m00 - m11 - m22) * 2; q = [s / 4, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s]; }
  else if (m11 > m22) { const s = Math.sqrt(1 + m11 - m00 - m22) * 2; q = [(m01 + m10) / s, s / 4, (m12 + m21) / s, (m02 - m20) / s]; }
  else { const s = Math.sqrt(1 + m22 - m00 - m11) * 2; q = [(m02 + m20) / s, (m12 + m21) / s, s / 4, (m10 - m01) / s]; }
  return q; };

// ---------- materials: which output material each source material becomes ----------
const CLASS = (n) => /^Paint 1/.test(n) ? 'paint1' : /^Paint 2/.test(n) ? 'paint2' : n === 'Glass' ? 'glass' : n === 'Headlight' ? 'headlight'
  : n === 'Brakelight' ? 'brakelight' : n === 'Signallight' ? 'signallight' : n === 'Dashboard' ? 'dashboard' : 'palette';
// Plain-coloured materials share one "palette" material: a strip of colour squares, and the first UV set of those
// faces points at their square. Colours are linear RGB. Pure black is lifted a little so parts keep their shape.
const PALETTE = [
  { id: 'black_plastic', from: '', color: [0.03, 0.03, 0.033], rough: 0.75, metal: 0 },
  { id: 'mechanical', from: 'Mechanical', color: [0.05, 0.05, 0.055], rough: 0.65, metal: 0.6 },
  { id: 'interior_dark', from: 'Interior 1', color: [0.04, 0.04, 0.043], rough: 0.55, metal: 0 },
  { id: 'floor_mat', from: 'Floormat', color: [0.03, 0.03, 0.032], rough: 0.9, metal: 0 },
  { id: 'hardware', from: 'Hardware', color: [0.27, 0.27, 0.27], rough: 0.45, metal: 1 },
  { id: 'seat_trim', from: 'Interior 3 Carmine', color: [0.16, 0.11, 0.08], rough: 0.5, metal: 0 },
  { id: 'seat_main', from: 'Interior 2', color: [0.06, 0.06, 0.065], rough: 0.6, metal: 0 },
  { id: 'plate', from: 'License', color: [0.8, 0.8, 0.78], rough: 0.6, metal: 0 },
  { id: 'mirror', from: 'Mirror', color: [0.9, 0.9, 0.9], rough: 0.05, metal: 1 },
  { id: 'caliper', from: 'Brake', color: [0.65, 0.0, 0.0], rough: 0.3, metal: 0.6 },
  { id: 'disc', from: 'Disc', color: [0.55, 0.55, 0.56], rough: 0.5, metal: 1 },
  { id: 'tyre_wall', from: 'Tireside', color: [0.02, 0.02, 0.02], rough: 0.85, metal: 0 },
  { id: 'tyre_tread', from: 'Tiretread', color: [0.015, 0.015, 0.015], rough: 0.95, metal: 0 },
  { id: 'rim_bright', from: 'Rim2', color: [0.85, 0.85, 0.86], rough: 0.15, metal: 1 },
  { id: 'rim_dark', from: 'Rim1', color: [0.02, 0.02, 0.022], rough: 0.45, metal: 0.3 },
  { id: 'panel', from: 'Panel Sides', color: [0.045, 0.045, 0.05], rough: 0.5, metal: 0 },
  // used only by the far level of detail, where glass and lamps are plain colours in the same material
  { id: 'far_glass', from: '#glass', color: [0.02, 0.025, 0.03], rough: 0.05, metal: 0 },
  { id: 'far_headlight', from: '#headlight', color: [0.75, 0.8, 0.85], rough: 0.2, metal: 0 },
  { id: 'far_brakelight', from: '#brakelight', color: [0.3, 0.0, 0.0], rough: 0.3, metal: 0 },
  { id: 'far_signallight', from: '#signallight', color: [0.5, 0.22, 0.0], rough: 0.3, metal: 0 },
  { id: 'far_dashboard', from: '#dashboard', color: [0.02, 0.02, 0.02], rough: 0.5, metal: 0 },
];
const palIndex = (n) => { const i = PALETTE.findIndex(p => p.from === n); if (i < 0) throw new Error('no palette entry for material "' + n + '"'); return i; };

// ---------- which moving part each source node belongs to ----------
const nodeByName = (n) => root.listNodes().find(x => x.getName() === n);
const wpos = (n) => { const m = nodeByName(n).getWorldMatrix(); return [m[12], m[13], m[14]]; };
const ancestors = (n) => { const out = []; let c = n; while (c && c.propertyType === 'Node') { out.push(c.getName()); c = c.getParentNode(); } return out; };
const WHEELS = { WheelFrontL: 'wheel_fl', WheelFrontR: 'wheel_fr', WheelRearL: 'wheel_rl', WheelRearR: 'wheel_rr' };
function partOf(node) {
  const names = ancestors(node);
  for (const [k, id] of Object.entries(WHEELS)) if (names.includes(k)) return id + (/BrakePad/.test(node.getName()) ? '.caliper' : '.spin');
  if (names.includes('BodyDoorLColor1')) return 'door_l';
  if (names.includes('BodyDoorRColor1')) return 'door_r';
  if (/^InteriorSteeringWheel/.test(node.getName())) return 'steering';
  return 'body';
}
const isInterior = (node) => ancestors(node).some(n => /^(Interior|Engine|Axles)/.test(n));

// ---------- read every mesh into world space ----------
const soup = []; // { part, cls, interior, pos[], nrm[], uv0[], uv1[], idx[] }
const bucket = (part, cls, interior) => { let b = soup.find(s => s.part === part && s.cls === cls && s.interior === interior); if (!b) soup.push(b = { part, cls, interior, pos: [], nrm: [], uv0: [], uv1: [], idx: [] }); return b; };
let srcTris = 0;
for (const node of root.listNodes()) {
  const mesh = node.getMesh(); if (!mesh || node.getName() === 'InteriorSteeringEmblem') continue;
  const W = node.getWorldMatrix(), N = normalMat(W), flip = det3(W) < 0, part = partOf(node), interior = isInterior(node);
  for (const prim of mesh.listPrimitives()) {
    const mname = prim.getMaterial() ? prim.getMaterial().getName() : ''; const cls = CLASS(mname); const b = bucket(part, cls, interior);
    const P = prim.getAttribute('POSITION'), Nn = prim.getAttribute('NORMAL'), U0 = prim.getAttribute('TEXCOORD_0'), U1 = prim.getAttribute('TEXCOORD_1'), I = prim.getIndices();
    const base = b.pos.length / 3, e = [], pu = cls === 'palette' ? [(palIndex(mname) + 0.5) / PALETTE.length, 0.5] : null;
    for (let i = 0; i < P.getCount(); i++) {
      b.pos.push(...tp(W, P.getElement(i, e))); b.nrm.push(...tn(N, Nn.getElement(i, e)));
      const u0 = pu || (U0 ? U0.getElement(i, e).slice(0, 2) : [0, 0]); b.uv0.push(u0[0], u0[1]);
      const u1 = U1 ? U1.getElement(i, e).slice(0, 2) : [0, 0]; b.uv1.push(u1[0], u1[1]);
    }
    const n = I ? I.getCount() : P.getCount();
    for (let i = 0; i < n; i += 3) { const a = I ? I.getScalar(i) : i, c = I ? I.getScalar(i + 1) : i + 1, d = I ? I.getScalar(i + 2) : i + 2; flip ? b.idx.push(base + a, base + d, base + c) : b.idx.push(base + a, base + c, base + d); }
    srcTris += n / 3;
  }
}

// ---------- pivots ----------
const sw = { centre: [0, 0.666, 0.938], axis: norm([0, 0.340, -0.940]), radius: 0.19 }; // measured from the wheel's rim
const sx = norm(cross([0, 1, 0], sw.axis)), sy = cross(sw.axis, sx);
const PIVOT = { body: { t: [0, 0, 0] }, door_l: { t: wpos('BodyDoorLColor1') }, door_r: { t: wpos('BodyDoorRColor1') }, steering: { t: sw.centre, q: quatFromBasis(sx, sy, sw.axis), basis: [sx, sy, sw.axis] } };
for (const [k, id] of Object.entries(WHEELS)) PIVOT[id] = { t: wpos(k) };

// ---------- straighten the wheels ----------
// The source model stands with its front wheels turned 30 degrees. A wheel must be a body of revolution about the X axis
// of its own pivot, or it wobbles when it rolls. Each wheel's real axle is the X axis of its source node; turn the wheel
// and its brake caliper about the pivot until that axle lies along X (the smallest turn that does it).
const straightened = {};
for (const [k, id] of Object.entries(WHEELS)) {
  const src = root.listNodes().find(n => n.getName() === k), m = src.getWorldMatrix(), c0 = PIVOT[id].t;
  let a = norm([m[0], m[1], m[2]]); if (a[0] < 0) a = a.map(v => -v);
  const v = cross(a, [1, 0, 0]), s2 = v[0] * v[0] + v[1] * v[1] + v[2] * v[2], cs = a[0];
  straightened[id] = { axle_was: a.map(x => +x.toFixed(5)), turned_deg: +(Math.acos(Math.min(1, cs)) * 180 / Math.PI).toFixed(3) };
  if (s2 < 1e-12) continue;
  const K = [[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]], f = (1 - cs) / s2, R = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) { let kk = 0; for (let t = 0; t < 3; t++) kk += K[r][t] * K[t][c]; R[r][c] += K[r][c] + f * kk; }
  const rot = (x, y, z) => [R[0][0] * x + R[0][1] * y + R[0][2] * z, R[1][0] * x + R[1][1] * y + R[1][2] * z, R[2][0] * x + R[2][1] * y + R[2][2] * z];
  for (const b of soup.filter(s => s.part.startsWith(id + '.'))) for (let i = 0; i < b.pos.length; i += 3) {
    const q = rot(b.pos[i] - c0[0], b.pos[i + 1] - c0[1], b.pos[i + 2] - c0[2]); b.pos[i] = q[0] + c0[0]; b.pos[i + 1] = q[1] + c0[1]; b.pos[i + 2] = q[2] + c0[2];
    const nq = rot(b.nrm[i], b.nrm[i + 1], b.nrm[i + 2]); b.nrm[i] = nq[0]; b.nrm[i + 1] = nq[1]; b.nrm[i + 2] = nq[2];
  }
}
console.log('wheels straightened', JSON.stringify(straightened));
const pivotMatrix = (p) => { const m = translation(p.t); if (p.basis) { const [x, y, z] = p.basis; m[0] = x[0]; m[1] = x[1]; m[2] = x[2]; m[4] = y[0]; m[5] = y[1]; m[6] = y[2]; m[8] = z[0]; m[9] = z[1]; m[10] = z[2]; } return m; };

// ---------- build one level of detail ----------
const MATERIAL_DEFAULT = {
  paint1: { color: [0.67, 0.0, 0.0, 1], metal: 0.7, rough: 0.28 }, paint2: { color: [0.04, 0.04, 0.04, 1], metal: 0.7, rough: 0.3 },
  glass: { color: [0.05, 0.07, 0.08, 0.4], metal: 0, rough: 0.05, blend: true },
  headlight: { color: [0.02, 0.02, 0.02, 1], metal: 0, rough: 0.3, emissive: [0.54, 0.74, 1.0] },
  brakelight: { color: [0.02, 0, 0, 1], metal: 0, rough: 0.3, emissive: [0.7, 0, 0] },
  signallight: { color: [0.02, 0.01, 0, 1], metal: 0, rough: 0.3, emissive: [0.8, 0.35, 0] },
  dashboard: { color: [0, 0, 0, 1], metal: 0, rough: 0.5, emissive: [1, 0.26, 0] },
  palette: { color: [1, 1, 1, 1], metal: 0, rough: 1 },
};
const ORDER = ['palette', 'paint1', 'paint2', 'glass', 'headlight', 'brakelight', 'signallight', 'dashboard'];

function build(level, spec) {
  // spec.nodes: [{ name, pivot, parent, take: (bucket) => bool, ratio, error, opaqueGlass }]
  const doc = new Document(); const buffer = doc.createBuffer(); const scene = doc.createScene('car_concept');
  const mats = {}; const mat = (cls) => mats[cls] || (mats[cls] = (() => { const d = MATERIAL_DEFAULT[cls]; const m = doc.createMaterial(cls).setBaseColorFactor(d.color).setMetallicFactor(d.metal).setRoughnessFactor(d.rough); if (d.emissive) m.setEmissiveFactor(d.emissive); if (d.blend && !spec.opaqueGlass) m.setAlphaMode('BLEND'); if (d.blend && spec.opaqueGlass) m.setBaseColorFactor([0.02, 0.025, 0.03, 1]); return m; })());
  const made = {}; let tris = 0; const report = [];
  for (const n of spec.nodes) {
    const node = doc.createNode(n.name); const p = n.pivot ? PIVOT[n.pivot] : null;
    const parent = n.parent ? made[n.parent] : null; (parent ? parent.node : scene).addChild(node);
    // world matrix of this node: a node with a pivot sits at that pivot; a node without one sits exactly on its parent
    const world = p ? pivotMatrix(p) : parent ? parent.world : translation([0, 0, 0]);
    const local = parent ? mul(rigidInv(parent.world), world) : world;
    node.setTranslation([local[12], local[13], local[14]]);
    if (p && p.q && !parent) node.setRotation(p.q);
    made[n.name] = { node, world };
    if (!n.take) continue;
    const inv = rigidInv(world), N3 = [inv[0], inv[4], inv[8], inv[1], inv[5], inv[9], inv[2], inv[6], inv[10]];
    const mesh = doc.createMesh(n.name); let nodeTris = 0;
    const outCls = (c) => spec.flat && c !== 'paint1' && c !== 'paint2' ? 'palette' : c;
    for (const cls of ORDER) {
      const parts = soup.filter(b => outCls(b.cls) === cls && n.take(b)); if (!parts.length) continue;
      const count = parts.reduce((s, b) => s + b.pos.length / 3, 0), icount = parts.reduce((s, b) => s + b.idx.length, 0);
      const pos = new Float32Array(count * 3), nrm = new Float32Array(count * 3), uv0 = new Float32Array(count * 2), uv1 = new Float32Array(count * 2), idx = new Uint32Array(icount);
      let v = 0, ii = 0;
      for (const b of parts) {
        for (let i = 0; i < b.pos.length / 3; i++) { const q = tp(inv, [b.pos[i * 3], b.pos[i * 3 + 1], b.pos[i * 3 + 2]]); pos.set(q, (v + i) * 3); nrm.set(tn(N3, [b.nrm[i * 3], b.nrm[i * 3 + 1], b.nrm[i * 3 + 2]]), (v + i) * 3); }
        if (cls === 'palette' && b.cls !== 'palette') { const u = (palIndex('#' + b.cls) + 0.5) / PALETTE.length; for (let i = 0; i < b.pos.length / 3; i++) { uv0[(v + i) * 2] = u; uv0[(v + i) * 2 + 1] = 0.5; } }
        else uv0.set(b.uv0, v * 2);
        uv1.set(b.uv1, v * 2); for (const k of b.idx) idx[ii++] = v + k; v += b.pos.length / 3;
      }
      const prim = doc.createPrimitive().setMaterial(mat(cls))
        .setAttribute('POSITION', doc.createAccessor().setType('VEC3').setArray(pos).setBuffer(buffer))
        .setAttribute('NORMAL', doc.createAccessor().setType('VEC3').setArray(nrm).setBuffer(buffer))
        .setAttribute('TEXCOORD_1', doc.createAccessor().setType('VEC2').setArray(uv1).setBuffer(buffer))
        .setIndices(doc.createAccessor().setType('SCALAR').setArray(idx).setBuffer(buffer));
      if (cls === 'palette' || cls === 'dashboard') prim.setAttribute('TEXCOORD_0', doc.createAccessor().setType('VEC2').setArray(uv0).setBuffer(buffer));
      weldPrimitive(prim, {});
      // Painted panels are smooth and glossy, so every lost triangle shows as a ripple in the reflections: keep most of them
      // and take the saving from parts where it does not show (wheels, wipers, interior, underside).
      const paint = cls === 'paint1' || cls === 'paint2', ratio = paint && n.paintRatio ? n.paintRatio : n.ratio, error = paint && n.paintRatio ? n.error / 3 : n.error;
      if (ratio < 1 && cls !== 'dashboard') {
        if (spec.level === 0) simplifyPrimitive(prim, { simplifier: MeshoptSimplifier, ratio, error, lockBorder: false });
        else { // harder: also drop small loose pieces (bolts, wiper blades) that cannot be seen from afar
          const I = prim.getIndices(), src = I.getArray(), indices = src instanceof Uint32Array ? src : new Uint32Array(src);
          const target = Math.max(3, Math.floor(indices.length * ratio / 3) * 3);
          const [out] = MeshoptSimplifier.simplify(indices, prim.getAttribute('POSITION').getArray(), 3, target, error, ['Prune']);
          I.setArray(out); if (out.length >= 3) compactPrimitive(prim);
        }
      }
      const t = prim.getIndices().getCount() / 3; if (t < 1) { prim.dispose(); continue; }
      mesh.addPrimitive(prim); nodeTris += t;
    }
    // The mesh hangs on a child node, so that the named node above keeps a clean pivot whatever is done to the mesh.
    if (mesh.listPrimitives().length) node.addChild(doc.createNode(n.name + '_mesh').setMesh(mesh)); else mesh.dispose();
    tris += nodeTris; report.push(`${n.name}:${Math.round(nodeTris)}`);
  }
  return { doc, tris: Math.round(tris), report };
}

const all = () => true;
const wheelNodes = (ratioSpin, ratioCal, error) => Object.values(WHEELS).flatMap(id => [
  { name: id, pivot: id },
  { name: id + '_spin', parent: id, take: (b) => b.part === id + '.spin', ratio: ratioSpin, error },
  { name: id + '_caliper', parent: id, take: (b) => b.part === id + '.caliper', ratio: ratioCal, error }]);
const LODS = [
  { level: 0, use: 'the car being driven, or seen from a few metres', nodes: [
      { name: 'body', pivot: 'body', take: (b) => b.part === 'body', ratio: 0.2, paintRatio: 0.8, error: 0.0015 },
      { name: 'door_l', pivot: 'door_l', take: (b) => b.part === 'door_l', ratio: 0.3, paintRatio: 0.9, error: 0.0015 },
      { name: 'door_r', pivot: 'door_r', take: (b) => b.part === 'door_r', ratio: 0.3, paintRatio: 0.9, error: 0.0015 },
      { name: 'steering', pivot: 'steering' }, { name: 'steering_spin', parent: 'steering', take: (b) => b.part === 'steering', ratio: 0.6, error: 0.001 },
      ...wheelNodes(0.24, 0.2, 0.002)] },
  { level: 1, use: 'parked cars at middle distance (about 12 to 40 metres)', nodes: [
      { name: 'body', pivot: 'body', take: (b) => !b.part.startsWith('wheel'), ratio: 0.05, paintRatio: 0.22, error: 0.008 },
      ...Object.values(WHEELS).map(id => ({ name: id, pivot: id, take: (b) => b.part.startsWith(id), ratio: 0.05, error: 0.012 }))] },
  { level: 2, use: 'far cars (beyond about 40 metres)', flat: true, nodes: [
      { name: 'body', pivot: 'body', take: (b) => !b.interior || b.part.startsWith('wheel'), ratio: 0.012, error: 0.04 }] },
];
const facts = { source_triangles: Math.round(srcTris), lods: [] };
for (const spec of LODS) {
  const { doc, tris, report } = build(spec.level, spec);
  // keepAttributes: without it, prune() throws away UV sets that no embedded picture uses, and these models embed none.
  await doc.transform(prune({ keepAttributes: true }), dedup(), quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, cleanup: false }), prune({ keepAttributes: true }), dedup());
  const file = `${outDir}/car_concept_lod${spec.level}.glb`; const bytes = await io.writeBinary(doc); fs.writeFileSync(file, bytes);
  const r = doc.getRoot();
  facts.lods.push({ level: spec.level, use: spec.use, file: `car_concept_lod${spec.level}.glb`, bytes: bytes.length, triangles: tris,
    nodes: r.listNodes().map(n => n.getName()).filter(n => !n.endsWith('_mesh')), extensions: r.listExtensionsUsed().map(e => e.extensionName), meshes: r.listMeshes().length, draw_calls: r.listMeshes().reduce((s, m) => s + m.listPrimitives().length, 0),
    materials: r.listMaterials().map(m => m.getName()) });
  console.log(`lod${spec.level}: ${tris} triangles, ${(bytes.length / 1e6).toFixed(2)} MB, ${facts.lods.at(-1).draw_calls} draw calls |`, report.join(' '));
}

// ---------- pictures to convert, and the numbers a game needs ----------
const texOf = (matName, slot) => { const m = root.listMaterials().find(x => x.getName() === matName); return m && m[slot](); };
fs.writeFileSync(`${outDir}/src_ao.png`, texOf('Paint 1 Carmine', 'getOcclusionTexture').getImage());
fs.writeFileSync(`${outDir}/src_dashboard.png`, texOf('Dashboard', 'getEmissiveTexture').getImage());
const j = (await io.writeJSON(src)).json;
facts.ao_uv_set = j.materials.find(m => m.name === 'Paint 1 Carmine').occlusionTexture.texCoord ?? 0;
facts.palette = PALETTE.map(({ id, color, rough, metal }, i) => ({ index: i, id, color_linear: color, roughness: rough, metalness: metal, u: +((i + 0.5) / PALETTE.length).toFixed(5) }));
facts.pivots = Object.fromEntries(Object.entries(PIVOT).map(([k, p]) => [k, { position: p.t.map(v => +v.toFixed(4)), ...(p.q ? { rotation_xyzw: p.q.map(v => +v.toFixed(5)) } : {}) }]));
facts.steering = { centre: sw.centre, axis: sw.axis.map(v => +v.toFixed(4)), rim_radius: sw.radius };
facts.wheels_straightened = straightened;
const rng = (key, f) => { let a = [9, 9], b = [-9, -9]; for (const s of soup.filter(f)) for (let i = 0; i < s[key].length; i += 2) for (let k = 0; k < 2; k++) { a[k] = Math.min(a[k], s[key][i + k]); b[k] = Math.max(b[k], s[key][i + k]); } return [a.map(v => +v.toFixed(3)), b.map(v => +v.toFixed(3))]; };
console.log('uv1 range', JSON.stringify(rng('uv1', () => true)), 'dashboard uv0 range', JSON.stringify(rng('uv0', s => s.cls === 'dashboard')));
const bb = { min: [9, 9, 9], max: [-9, -9, -9] }; for (const b of soup) for (let i = 0; i < b.pos.length; i += 3) for (let k = 0; k < 3; k++) { bb.min[k] = Math.min(bb.min[k], b.pos[i + k]); bb.max[k] = Math.max(bb.max[k], b.pos[i + k]); }
facts.bounds = { min: bb.min.map(v => +v.toFixed(3)), max: bb.max.map(v => +v.toFixed(3)) };
facts.part_triangles = {}; for (const b of soup) facts.part_triangles[b.part] = (facts.part_triangles[b.part] || 0) + b.idx.length / 3;
fs.writeFileSync(`${outDir}/facts.json`, JSON.stringify(facts, null, 1));
console.log('source triangles', facts.source_triangles, 'ao uv set', facts.ao_uv_set, 'parts', JSON.stringify(facts.part_triangles));
