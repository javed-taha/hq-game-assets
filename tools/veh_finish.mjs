// Last step for a vehicle file written by Blender: weld, tidy, store compactly, and report what is inside.
// Usage: node veh_finish.mjs <in.glb> <out.glb>
import { NodeIO, PropertyType, Logger } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, prune, dedup, quantize } from '@gltf-transform/functions';
const [inp, out] = process.argv.slice(2);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc = await io.read(inp);
const root = doc.getRoot();
doc.setLogger(new Logger(Logger.Verbosity.SILENT));
// materials carry a name only: the game builds each one by name from the list. Keep them apart (no merging by look).
for (const m of root.listMaterials()) {
  for (const e of m.listExtensions()) m.setExtension(e.extensionName, null);
  m.setBaseColorTexture(null).setNormalTexture(null).setEmissiveTexture(null).setOcclusionTexture(null).setMetallicRoughnessTexture(null).setAlphaMode('OPAQUE');
}
for (const t of root.listTextures()) t.dispose();
const DD = { propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] };
await doc.transform(weld({}), prune({ keepAttributes: true }), dedup(DD),
  quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, cleanup: false }), prune({ keepAttributes: true }), dedup(DD));
await io.write(out, doc);
const r = (await io.read(out)).getRoot();
let tris = 0, calls = 0; const mats = new Set();
for (const mesh of r.listMeshes()) for (const p of mesh.listPrimitives()) {
  calls++; tris += (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3;
  if (p.getMaterial()) mats.add(p.getMaterial().getName());
}
const uvsets = new Set(); for (const mesh of r.listMeshes()) for (const p of mesh.listPrimitives()) for (const s of p.listSemantics()) uvsets.add(s);
const nodes = {}; for (const n of r.listNodes()) nodes[n.getName()] = { t: n.getTranslation().map(v => +v.toFixed(4)), r: n.getRotation().map(v => +v.toFixed(5)), parent: n.getParentNode() ? n.getParentNode().getName() : null, mesh: !!n.getMesh() };
console.log(JSON.stringify({ triangles: tris, draw_calls: calls, materials: [...mats], attributes: [...uvsets], extensions: r.listExtensionsUsed().map(e => e.extensionName), nodes }));
