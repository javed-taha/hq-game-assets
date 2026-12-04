// Hair strips (cards) are drawn from both sides, and a renderer lights the back of a triangle with its normal turned round.
// In the source models many hair triangles are wound the other way from their neighbours, so from outside they count as "backs"
// and go dark: saw-tooth dark wedges in the hair. This turns every hair triangle so that its front faces away from the head,
// and every hair normal so that it points away from the head. Nothing else changes (same vertices, same pictures).
// Usage: node hair_facing.mjs <in.glb> <out.glb>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const [inp, out] = process.argv.slice(2);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(inp); const root = doc.getRoot();
const skin = root.listSkins()[0], names = skin.listJoints().map(j => j.getName()), ibm = skin.getInverseBindMatrices(), mesh = root.listMeshes()[0];
function invert(m){const [a00,a01,a02,a03,a10,a11,a12,a13,a20,a21,a22,a23,a30,a31,a32,a33]=m;const b00=a00*a11-a01*a10,b01=a00*a12-a02*a10,b02=a00*a13-a03*a10,b03=a01*a12-a02*a11,b04=a01*a13-a03*a11,b05=a02*a13-a03*a12,b06=a20*a31-a21*a30,b07=a20*a32-a22*a30,b08=a20*a33-a23*a30,b09=a21*a32-a22*a31,b10=a21*a33-a23*a31,b11=a22*a33-a23*a32;let det=1/(b00*b11-b01*b10+b02*b09+b03*b08-b04*b07+b05*b06);return[0,0,0,0,0,0,0,0,0,0,0,0,(a11*b07-a10*b09-a12*b06)*det,(a00*b09-a01*b07+a02*b06)*det,(a31*b01-a30*b03-a32*b00)*det];}
const bonePos = (n) => { const i = names.indexOf(n); const v = invert(ibm.getElement(i, [])); return [v[12], v[13], v[14]]; };
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const eyeL = bonePos('Bip01 LEye'), eyeR = names.includes('Bip01 REye') ? bonePos('Bip01 REye') : [-eyeL[0], eyeL[1], eyeL[2]], eyeZ = (eyeL[2] + eyeR[2]) / 2, headB = bonePos('Bip01 Head');
const fl = Math.hypot((eyeL[0] + eyeR[0]) / 2 - headB[0], (eyeL[1] + eyeR[1]) / 2 - headB[1]) || 1, F = [((eyeL[0] + eyeR[0]) / 2 - headB[0]) / fl, ((eyeL[1] + eyeR[1]) / 2 - headB[1]) / fl, 0];
const C = [headB[0] + F[0] * 0.012, headB[1] + F[1] * 0.012, eyeZ + 0.035];
const outward = (q) => sub(q, [C[0], C[1], Math.min(q[2], C[2])]);        // away from the skull; below the head, away from the neck's axis
const nearEye = (q) => Math.hypot(q[0] - eyeL[0], q[1] - eyeL[1], q[2] - eyeL[2]) < 0.035 || Math.hypot(q[0] - eyeR[0], q[1] - eyeR[1], q[2] - eyeR[2]) < 0.035;
let turned = 0, tris = 0, nflip = 0;
for (const p of mesh.listPrimitives()) { if (!p.getMaterial().getName().endsWith('_opacity')) continue;
  const P = p.getAttribute('POSITION'), N = p.getAttribute('NORMAL'), I = p.getIndices(), idx = Array.from(I.getArray());
  for (let i = 0; i < idx.length; i += 3) { const a = P.getElement(idx[i], []), b = P.getElement(idx[i + 1], []), c = P.getElement(idx[i + 2], []); tris++;
    const cen = [(a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3]; if (nearEye(cen)) continue;                      // lashes are left alone
    if (dot(cross(sub(b, a), sub(c, a)), outward(cen)) < 0) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; turned++; } }
  I.setArray(new (I.getArray().constructor)(idx));
  for (let i = 0; i < P.getCount(); i++) { const q = P.getElement(i, []); if (nearEye(q)) continue; const n = N.getElement(i, []); if (dot(n, outward(q)) < 0) { N.setElement(i, [-n[0], -n[1], -n[2]]); nflip++; } } }
await io.write(out, doc); console.log(JSON.stringify({ file: out, hair_triangles: tris, turned, normals_turned: nflip }));
