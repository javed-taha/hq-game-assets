import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { prune, dedup, resample } from '@gltf-transform/functions';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const [,, mode, src, dst] = process.argv;
const doc = await io.read(src);
const root = doc.getRoot();
const info = { mode, dst };
if (mode === 'char') {
  info.materials = [];
  for (const m of root.listMaterials()) {
    m.setBaseColorTexture(null); m.setNormalTexture(null); m.setEmissiveTexture(null); m.setOcclusionTexture(null); m.setMetallicRoughnessTexture(null);
    m.setMetallicFactor(0); m.setRoughnessFactor(0.75); m.setBaseColorFactor([1, 1, 1, 1]);
    if (/opacity/i.test(m.getName())) { m.setAlphaMode('BLEND'); m.setDoubleSided(true); }
    info.materials.push(m.getName());
  }
  for (const t of root.listTextures()) t.dispose();
  for (const a of root.listAnimations()) a.dispose();
  // Vertex colours in the source files are not part of the look; left in, a standard loader multiplies them into the picture.
  for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) p.setAttribute('COLOR_0', null);
  // keepAttributes: the pictures are applied by the page, not stored in the model, so the model's
  // texture coordinates look unused to prune() and must be kept on purpose.
  // Materials are left out of dedup(): body and head are identical once their pictures are removed,
  // and merging them would lose the name the page uses to tell which picture goes where.
  await doc.transform(prune({ keepAttributes: true }), dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] }));
  let tris = 0, verts = 0;
  for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) { tris += (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3; verts += p.getAttribute('POSITION').getCount(); }
  info.triangles = tris; info.bones = root.listSkins().reduce((s, k) => Math.max(s, k.listJoints().length), 0);
  const pos = []; for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) { const a = p.getAttribute('POSITION'); const mn = a.getMin([]), mx = a.getMax([]); pos.push([mn, mx]); }
  info.height = Math.max(...pos.map(p => p[1][1])) - Math.min(...pos.map(p => p[0][1]));
  const head = root.listNodes().find(n => /Bip01 Head$/.test(n.getName())); info.hasHeadBone = !!head;
  info.rootNodes = root.listScenes()[0].listChildren().map(n => n.getName());
} else {
  for (const mesh of root.listMeshes()) mesh.dispose();
  for (const s of root.listSkins()) s.dispose();
  for (const m of root.listMaterials()) m.dispose();
  for (const t of root.listTextures()) t.dispose();
  await doc.transform(resample(), prune({ keepLeaves: true }), dedup());
  info.clips = root.listAnimations().map(a => { let d = 0; for (const s of a.listSamplers()) { const i = s.getInput(); if (i) d = Math.max(d, i.getMax([])[0]); } return { name: a.getName(), seconds: +d.toFixed(2), channels: a.listChannels().length }; });
}
await io.write(dst, doc);
console.log(JSON.stringify(info));
