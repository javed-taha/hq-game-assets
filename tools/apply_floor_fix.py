"""Run tools/floor_fix.mjs over every animal, wrap the corrected files and bring manifest.json up to date.
Usage: python3 tools/apply_floor_fix.py <folder with the built animals, e.g. work/dist/animals> <folder with node_modules for @gltf-transform>
(run from the repository root)"""
import json, os, sys, subprocess, hashlib, shutil, tempfile
DIST, NM = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); ROOT = os.getcwd()
man = json.load(open('manifest.json')); script = os.path.join(NM, '_floor_fix.mjs'); shutil.copy('tools/floor_fix.mjs', script)
for e in man['animals']:
    a = e['id']
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, a + '.glb')
        r = subprocess.run(['node', script, f'{DIST}/{a}/{a}.glb', out], cwd=NM, capture_output=True, text=True)
        if r.returncode: sys.exit(f'{a}: {r.stderr[-600:]}')
        rep = json.loads(r.stdout.strip().splitlines()[-1])['clips']
        subprocess.run([sys.executable, '-I', f'{ROOT}/tools/pack_png.py', out], check=True, capture_output=True)
        shutil.move(out + '.png', e['file_png'])
        e['bytes'] = os.path.getsize(out); e['sha256'] = hashlib.sha256(open(out, 'rb').read()).hexdigest(); e['file_png_bytes'] = os.path.getsize(e['file_png'])
    for c in e['clips']:
        k = rep[c['name']]; low = k.get('lowest_after_cm', k['lowest_cm']) / 100
        assert low >= 0, (a, c['name'], low)
        c['lowest_point_m'] = round(low, 4); c['lifted_m'] = round(k['lifted_cm'] / 100, 4)
    print(a, [(c['name'], c['lowest_point_m'], c['lifted_m']) for c in e['clips']])
os.remove(script)
man['version'] = 2
man['notes'] = man['notes'].replace(
    "Every clip was made with the feet placed on the ground and then checked frame by frame: lowest_point_m is the lowest any part of the body reaches in that clip, and it is never below 0. ",
    "Every clip was made with the feet placed on the ground and then played back the way a game plays it, in steps of 1/240 s with blending between frames: lowest_point_m is the lowest any part of the body reaches at any instant of that clip, and it is never below 0 (version 1 was only checked on whole frames, and the fast runs dipped below the floor between frames; version 2 lifts the body there: lifted_m says by how much at most). ")
assert 'version 2 lifts the body' in man['notes']
json.dump(man, open('manifest.json', 'w'), indent=1)
subprocess.run([sys.executable, '-I', 'tools/pack_png.py', 'manifest.json'], check=True, capture_output=True)
print('manifest version', man['version'])
