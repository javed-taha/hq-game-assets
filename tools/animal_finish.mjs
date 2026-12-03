// Tidy an animal file written by Blender and report what is inside. Usage: node animal_finish.mjs <in.glb> <out.glb>
import { NodeIO, PropertyType, Logger } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { prune, dedup, resample } from '@gltf-transform/functions';
const [inp, out] = process.argv.slice(2);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(inp); doc.setLogger(new Logger(Logger.Verbosity.SILENT));
const root = doc.getRoot();
for (const m of root.listMaterials()) { for (const e of m.listExtensions()) m.setExtension(e.extensionName, null); m.setBaseColorFactor([1, 1, 1, 1]).setMetallicFactor(0).setRoughnessFactor(0.9); }
await doc.transform(resample(), prune({ keepAttributes: true }), dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] }));
await io.write(out, doc);
const r = (await io.read(out)).getRoot();
let tris = 0, calls = 0; const sem = new Set();
for (const mesh of r.listMeshes()) for (const p of mesh.listPrimitives()) { calls++; tris += p.getIndices().getCount() / 3; for (const s of p.listSemantics()) sem.add(s); }
const anims = r.listAnimations().map(a => { let d = 0; for (const s of a.listSamplers()) { const t = s.getInput().getArray(); d = Math.max(d, t[t.length - 1]); } return { name: a.getName(), seconds: +d.toFixed(3), channels: a.listChannels().length }; });
console.log(JSON.stringify({ triangles: tris, draw_calls: calls, attributes: [...sem], materials: r.listMaterials().map(m => m.getName()), joints: r.listSkins().map(s => s.listJoints().length), animations: anims, nodes: r.listNodes().length }));
