"""Rebuild the headwear and scarves of every character on this branch from tools/winter.json, and rewrite the manifest.

For each character it runs tools/winter.mjs over the character's model as it is on this branch (jacket and gloves stay as they are;
any hat, ear muffs and scarf are taken out and built again), wraps the new model in a PNG picture (tools/pack_png.py) and records
sizes, checksums, parts and colours in manifest.json.

Usage: python3 tools/build.py <folder with node_modules for @gltf-transform>      (run from the repository root)
"""
import json, os, sys, subprocess, hashlib, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); NM = os.path.abspath(sys.argv[1])
cfg = json.load(open(f'{ROOT}/tools/winter.json')); COL = cfg['colors']
man = json.load(open(f'{ROOT}/manifest.json')); by_id = {c['id']: c for c in man['characters']}
env = {k: v for k, v in os.environ.items() if k != 'PREVIEW_CUT'}
script = os.path.join(NM, '_winter_build.mjs'); shutil.copy(f'{ROOT}/tools/winter.mjs', script)      # node finds its packages next to the script
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
poke = {}
for cid, c in cfg['characters'].items():
    e = by_id[cid]; glb = f'{ROOT}/characters/{cid}/{cid}.glb'
    parts = [];  cols = {}
    if c.get('hat'): parts.append(c.get('hat_kind', 'toque')); cols['hat'] = COL[c['hat']]
    if c.get('muffs'): parts.append('muffs'); cols['muffs'] = COL[c['muffs']]
    if c.get('scarf'): parts.append('scarf'); cols['scarf'] = COL[c['scarf']]
    wp = e['winter_parts']
    for old in ('hat', 'muffs', 'scarf'): wp.pop(old, None)
    if parts:
        with tempfile.TemporaryDirectory() as td:
            cj = os.path.join(td, 'c.json'); json.dump(cols, open(cj, 'w')); out = os.path.join(td, 'o.glb')
            r = subprocess.run(['node', script, glb, out, ','.join(parts), cj], cwd=NM, env=env, capture_output=True, text=True)
            if r.returncode: sys.exit(f'{cid}: {r.stderr[-800:]}')
            rep = json.loads(r.stdout.strip().splitlines()[-1])['added_triangles']; shutil.copy(out, glb)
        if c.get('hat'):
            kind = rep['hat_kind']; poke[cid] = rep.get('hat_poke_cm', 0); wp['hat'] = {'color_srgb': COL[c['hat']], 'color_name': c['hat'], 'triangles': rep['hat'], 'kind': 'cap' if kind == 'cap' else 'toque', 'pom': kind == 'toque_pom'}
            if kind != 'cap': wp['hat']['picture'] = 'knit'
        if c.get('muffs'): wp['muffs'] = {'color_srgb': COL[c['muffs']], 'color_name': c['muffs'], 'triangles': rep['muffs']}
        if c.get('scarf'): wp['scarf'] = {'color_srgb': COL[c['scarf']], 'color_name': c['scarf'], 'triangles': rep['scarf'], 'picture': 'knit', 'skinned': 'body bones, like the jacket'}
        subprocess.run([sys.executable, '-I', f'{ROOT}/tools/pack_png.py', glb], check=True, capture_output=True)
    e['model_bytes'] = os.path.getsize(glb); e['model_sha256'] = sha(glb); e['model_png_bytes'] = os.path.getsize(glb + '.png')
    print(cid, parts, {k: v['triangles'] for k, v in wp.items()})
os.remove(script)
man['version'] = 4
man['scarf_note'] = ("Version 4 rebuilt every scarf: it now lies on the collar, shoulders and chest of whatever the character wears (each point is set just outside "
                     "the jacket or body surface under it) and it carries that surface's own bone weights, up to four bones a point, instead of being fixed to the neck and spine bones. "
                     "Draw it as a skinned part on the character's skeleton, exactly like the jacket. Hats, ear muffs, jackets and gloves are unchanged in shape.")
man['knit'] = {'color': {'path': 'winter/knit_color.webp', 'bytes': os.path.getsize(f'{ROOT}/winter/knit_color.webp'), 'sha256': sha(f'{ROOT}/winter/knit_color.webp')},
               'normal': {'path': 'winter/knit_normal.webp', 'bytes': os.path.getsize(f'{ROOT}/winter/knit_normal.webp'), 'sha256': sha(f'{ROOT}/winter/knit_normal.webp')},
               'use': "For every winter part whose entry says picture 'knit' (toques and scarves): colour picture multiplied by the part's colour, and the normal picture, both repeating in both directions, not flipped. The part's texture coordinates are already scaled: one unit is one rib across (about 2 cm) and 2 cm along. A rough, matte material (roughness about 0.95); a little cloth sheen if it is cheap. Caps and ear muffs take no picture: plain matte in their colour."}
json.dump(man, open(f'{ROOT}/manifest.json', 'w'), indent=1)
subprocess.run([sys.executable, '-I', f'{ROOT}/tools/pack_png.py', f'{ROOT}/manifest.json'], check=True, capture_output=True)
print('manifest version', man['version'], 'characters', len(man['characters']))
print('head geometry that had to be covered by the hat, cm (above 2 means it still pokes through: choose ear muffs):', {k: v for k, v in poke.items() if v > 0.3})
