// Prints one line of JSON per file: what a model or an animation clip contains.
// Usage: node info.mjs <file.glb> [<file.glb> ...]      (needs @gltf-transform/core and /extensions)
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
for (const f of process.argv.slice(2)) {
  const root = (await io.read(f)).getRoot(), out = { file: f };
  const meshes = root.listMeshes();
  if (meshes.length) {
    out.materials = []; out.triangles = 0;
    for (const m of meshes) for (const p of m.listPrimitives()) {
      out.materials.push(p.getMaterial().getName());
      out.triangles += (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3;
    }
    out.bones = root.listSkins().reduce((s, k) => Math.max(s, k.listJoints().length), 0);
  }
  const anim = root.listAnimations()[0];
  if (anim) {
    let seconds = 0, travel = null;
    for (const ch of anim.listChannels()) {
      const s = ch.getSampler(), inp = s.getInput(); if (inp) seconds = Math.max(seconds, inp.getMax([])[0]);
      const node = ch.getTargetNode();
      if (node && node.getName() === 'Bip01' && ch.getTargetPath() === 'translation') {
        // How far the root bone travels over the clip, in metres: the parents' scale turns the file's units into metres.
        let scale = 1; for (let p = node.getParentNode(); p; p = p.getParentNode()) scale *= p.getScale()[0];
        const o = s.getOutput(), n = o.getCount(), a = o.getElement(0, []), b = o.getElement(n - 1, []);
        travel = { x: (b[0] - a[0]) * scale, y: (b[1] - a[1]) * scale, z: (b[2] - a[2]) * scale };
      }
    }
    out.seconds = +seconds.toFixed(2);
    if (travel) out.travel = Object.fromEntries(Object.entries(travel).map(([k, v]) => [k, +v.toFixed(3)]));
  }
  console.log(JSON.stringify(out));
}
