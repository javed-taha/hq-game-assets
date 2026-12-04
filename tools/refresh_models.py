"""After models or pictures on this branch were changed in place: wrap every model in its PNG again and bring the sizes and checksums
in manifest.json up to date (model_bytes, model_sha256, model_png_bytes, texture_bytes). Then wrap the manifest itself.
Usage: python3 tools/refresh_models.py        (run from the repository root)"""
import json, os, sys, hashlib, subprocess
man = json.load(open('manifest.json')); n = 0
for e in man['characters']:
    png = e['model_png']; glb = png[:-4]
    if os.path.exists(glb):
        before = open(png, 'rb').read() if os.path.exists(png) else b''
        subprocess.run([sys.executable, '-I', 'tools/pack_png.py', glb], check=True, capture_output=True)
        n += open(png, 'rb').read() != before
        e['model_bytes'] = os.path.getsize(glb); e['model_sha256'] = hashlib.sha256(open(glb, 'rb').read()).hexdigest()
    e['model_png_bytes'] = os.path.getsize(png)
    if 'textures' in e:
        e['texture_bytes'] = {k: sum(os.path.getsize(p) for p in e.get(f, {}).values()) for k, f in (('1k', 'textures'), ('2k', 'textures_2k'), ('512', 'textures_512'))}
json.dump(man, open('manifest.json', 'w'), indent=1)
subprocess.run([sys.executable, '-I', 'tools/pack_png.py', 'manifest.json'], check=True, capture_output=True)
print('models whose PNG changed:', n, 'of', len(man['characters']))
