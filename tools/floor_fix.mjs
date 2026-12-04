// Keep every animal above the floor at every instant of every clip, not only on the frames it was made on.
// The clips were built and checked on whole frames (30 a second). A game plays them at any frame rate and blends between frames,
// and in a fast bound the legs swing so far in one frame that the blend between two good frames passes through the floor
// (the hare's run by 12 cm). This plays every clip the way a game does, in steps of 1/240 s, finds where any part of the body
// goes below y = 0, and lifts the whole body there: the root bone's height gets a smooth rise that covers the dip
// (written as keys every 1/120 s). Nothing else in the file changes.
// Usage: node floor_fix.mjs <in.glb> <out.glb>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const [inp, out] = process.argv.slice(2);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(inp); const root = doc.getRoot();
const skin = root.listSkins()[0], joints = skin.listJoints(), ibm = skin.getInverseBindMatrices(), buf = root.listBuffers()[0];
const prim = root.listMeshes()[0].listPrimitives()[0], P = prim.getAttribute('POSITION'), J = prim.getAttribute('JOINTS_0'), W = prim.getAttribute('WEIGHTS_0'), NV = P.getCount();
const pos = [], jn = [], wt = []; for (let i = 0; i < NV; i++) { pos.push(P.getElement(i, [])); jn.push(J.getElement(i, [])); wt.push(W.getElement(i, [])); }
const IB = joints.map((_, i) => ibm.getElement(i, []));
// 4x4 matrices, column-major as in glTF
const mul = (a, b) => { const o = new Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
const trs = (t, q, s) => { const [x, y, z, w] = q, x2 = x + x, y2 = y + y, z2 = z + z, xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = w * x2, wy = w * y2, wz = w * z2;
  return [(1 - (yy + zz)) * s[0], (xy + wz) * s[0], (xz - wy) * s[0], 0, (xy - wz) * s[1], (1 - (xx + zz)) * s[1], (yz + wx) * s[1], 0, (xz + wy) * s[2], (yz - wx) * s[2], (1 - (xx + yy)) * s[2], 0, t[0], t[1], t[2], 1]; };
const lerp = (a, b, f) => a.map((v, i) => v + (b[i] - v) * f);
const slerp = (a, b, f) => { let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]; let bb = b; if (d < 0) { d = -d; bb = b.map(v => -v); }
  if (d > 0.9995) { const o = lerp(a, bb, f), l = Math.hypot(...o); return o.map(v => v / l); } const th = Math.acos(d), s = Math.sin(th), wa = Math.sin((1 - f) * th) / s, wb = Math.sin(f * th) / s; return a.map((v, i) => v * wa + bb[i] * wb); };
const order = []; const visit = (n) => { order.push(n); n.listChildren().forEach(visit); }; root.listScenes()[0].listChildren().forEach(visit);
const idx = new Map(order.map((n, i) => [n, i])), parent = order.map(n => { const p = n.getParentNode(); return p ? idx.get(p) : -1; });
const jIdx = joints.map(j => idx.get(j));
function sampler(ch) { const s = ch.getSampler(), tin = Array.from(s.getInput().getArray()), o = s.getOutput(), step = s.getInterpolation() === 'STEP', rot = ch.getTargetPath() === 'rotation';
  return (t) => { if (t <= tin[0]) return o.getElement(0, []); const n = tin.length; if (t >= tin[n - 1]) return o.getElement(n - 1, []);
    let k = 0; while (tin[k + 1] < t) k++; const a = o.getElement(k, []), b = o.getElement(k + 1, []); if (step) return a; const f = (t - tin[k]) / (tin[k + 1] - tin[k]); return rot ? slerp(a, b, f) : lerp(a, b, f); }; }
function lowestAt(tracks, t, lift) {
  const world = new Array(order.length);
  for (let i = 0; i < order.length; i++) { const n = order[i], tr = tracks.get(n) || {};
    let T = tr.translation ? tr.translation(t) : n.getTranslation(); if (lift && n === joints[0]) T = [T[0], T[1] + lift, T[2]];
    const m = trs(T, tr.rotation ? tr.rotation(t) : n.getRotation(), tr.scale ? tr.scale(t) : n.getScale()); world[i] = parent[i] < 0 ? m : mul(world[parent[i]], m); }
  const jm = joints.map((_, k) => mul(world[jIdx[k]], IB[k])); let low = Infinity;
  for (let v = 0; v < NV; v++) { const p = pos[v]; let y = 0;
    for (let k = 0; k < 4; k++) { const w = wt[v][k]; if (!w) continue; const m = jm[jn[v][k]]; y += w * (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]); }
    if (y < low) low = y; }
  return low; }
if (joints[0].getName() !== 'root' || joints[0].getParentNode().getRotation().some((v, i) => Math.abs(v - [0, 0, 0, 1][i]) > 1e-6)) throw new Error('expected a root bone under an unturned rig');
const report = {};
for (const anim of root.listAnimations()) {
  const tracks = new Map(); let dur = 0, rootCh = null;
  for (const ch of anim.listChannels()) { const n = ch.getTargetNode(); if (!tracks.has(n)) tracks.set(n, {}); tracks.get(n)[ch.getTargetPath()] = sampler(ch); const tin = ch.getSampler().getInput().getArray(); dur = Math.max(dur, tin[tin.length - 1]); if (n === joints[0] && ch.getTargetPath() === 'translation') rootCh = ch; }
  const N = Math.max(2, Math.round(dur * 240)), need = []; let before = Infinity;
  for (let i = 0; i <= N; i++) { const low = lowestAt(tracks, dur * i / N, 0); before = Math.min(before, low); need.push(Math.max(0, 0.0008 - low)); }
  if (Math.max(...need) < 0.0009) { report[anim.getName()] = { lowest_cm: +(before * 100).toFixed(2), lifted_cm: 0 }; continue; }
  // a smooth rise that covers every dip: widen by a frame each side, soften, and never fall below what is needed (the clip loops)
  const R = 8, at = (a, i) => a[((i % N) + N) % N]; let L = need.map((_, i) => { let m = 0; for (let k = -R; k <= R; k++) m = Math.max(m, at(need, i + k)); return m; });
  for (let pass = 0; pass < 2; pass++) L = L.map((_, i) => { let s = 0, w = 0; for (let k = -R; k <= R; k++) { const ww = R + 1 - Math.abs(k); s += ww * at(L, i + k); w += ww; } return s / w; });
  L = L.map((v, i) => Math.max(v, need[Math.min(i, N)])); L[N] = L[0] = Math.max(L[0], L[N] ?? 0);
  // new root height keys every 1/120 s
  const M = Math.max(2, Math.round(dur * 120)), times = [], vals = [], rootT = tracks.get(joints[0]).translation;
  for (let i = 0; i <= M; i++) { const t = dur * i / M, v = rootT(t), li = Math.round(i * N / M); times.push(t); vals.push(v[0], v[1] + L[Math.min(li, N)], v[2]); }
  const s = rootCh.getSampler(); s.setInterpolation('LINEAR').setInput(doc.createAccessor().setType('SCALAR').setArray(new Float32Array(times)).setBuffer(buf)).setOutput(doc.createAccessor().setType('VEC3').setArray(new Float32Array(vals)).setBuffer(buf));
  tracks.get(joints[0]).translation = sampler(rootCh); let after = Infinity; for (let i = 0; i <= N * 2; i++) after = Math.min(after, lowestAt(tracks, dur * i / (N * 2), 0));
  if (after < 0) { // the blend between the new keys can still dip a hair: add the remainder everywhere
    const extra = -after + 0.0005; for (let i = 1; i < vals.length; i += 3) vals[i] += extra; s.getOutput().setArray(new Float32Array(vals)); tracks.get(joints[0]).translation = sampler(rootCh);
    after = Infinity; for (let i = 0; i <= N * 2; i++) after = Math.min(after, lowestAt(tracks, dur * i / (N * 2), 0)); }
  report[anim.getName()] = { lowest_cm: +(before * 100).toFixed(2), lifted_cm: +(Math.max(...L) * 100).toFixed(2), lowest_after_cm: +(after * 100).toFixed(2), keys: times.length };
}
await io.write(out, doc); console.log(JSON.stringify({ file: out.split('/').pop(), clips: report }));
