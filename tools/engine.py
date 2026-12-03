"""Fetch the open-source JavaScript libraries a game engine needs (pinned versions) and wrap them for the picture route.

Why: a page that may load pictures from other sites, but not scripts or data, can still get a library this way:
it loads one PNG, reads the pixels (see pack_png.py), has a JSON list of source files, checks each checksum,
and imports them as modules from memory.

For each library this writes
  LICENSES/<library>-<version>-LICENSE.txt  the library's licence, as published in its npm package
  engine/src/<library>-<version>/...        the source files exactly as published on npm   (not committed: see .gitignore)
  engine/<library>-<version>.rows.json      (not committed) ONE file: a JSON list, one entry per source file, in loading order:
       name      short name
       path      path inside the npm package
       version   package version
       chars     length of the source in characters
       sha256    checksum of the source (UTF-8 bytes)
       imports   comma-separated list of what the file imports: "three" for the bare name, otherwise the path
                 (inside the same package) of the file it imports. Every path listed is present in the same list.
       source    the source text, unchanged
  engine/<library>-<version>.rows.json.png  the same file wrapped in a PNG (made by pack_png.py). This is what a page loads.
  engine/engine.json                        index of the above (sizes, checksums, file lists without the sources)

Usage (from the top of the repository):  python3 tools/engine.py
Needs network access to cdn.jsdelivr.net.
"""
import os, re, json, hashlib, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CDN = "https://cdn.jsdelivr.net/npm/"
LIBS = [
    {"id": "three", "package": "three", "version": "0.187.0", "licence": "MIT",
     "homepage": "https://threejs.org", "purpose": "3D drawing engine",
     "licence_file": "LICENSE",
     "files": [  # in loading order
         ("three.core", "build/three.core.js"),
         ("three", "build/three.module.js"),
         ("BufferGeometryUtils", "examples/jsm/utils/BufferGeometryUtils.js"),
         ("SkeletonUtils", "examples/jsm/utils/SkeletonUtils.js"),
         ("GLTFLoader", "examples/jsm/loaders/GLTFLoader.js"),
         ("Sky", "examples/jsm/objects/Sky.js"),
         ("RoundedBoxGeometry", "examples/jsm/geometries/RoundedBoxGeometry.js"),
     ]},
    {"id": "cannon-es", "package": "cannon-es", "version": "0.20.0", "licence": "MIT",
     "homepage": "https://github.com/pmndrs/cannon-es", "purpose": "rigid-body physics (collisions, vehicles)",
     "licence_file": "LICENSE",
     "files": [("cannon-es", "dist/cannon-es.js")]},
]
IMPORT_RE = re.compile(r"""^[ \t]*(?:import|export)\b[^;'"]*?(?:\bfrom\s*)?['"]([^'"]+)['"]""", re.M)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hq-game-assets-builder"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def resolve(base_path, spec):
    parts = []
    for seg in (base_path.split("/")[:-1] + spec.split("/")):
        if seg == "..":
            parts.pop()
        elif seg not in ("", "."):
            parts.append(seg)
    return "/".join(parts)


index = []
os.makedirs("engine", exist_ok=True)
for lib in LIBS:
    tag = f"{lib['id']}-{lib['version']}"
    base = f"{CDN}{lib['package']}@{lib['version']}/"
    src_dir = os.path.join("engine", "src", tag)
    rows, known = [], {p for _, p in lib["files"]}
    for name, path in lib["files"]:
        raw = get(base + path)
        text = raw.decode("utf-8")
        assert text.encode("utf-8") == raw, path
        out = os.path.join(src_dir, path)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(raw)
        rows.append({"name": name, "path": path, "version": lib["version"], "chars": len(text),
                     "sha256": hashlib.sha256(raw).hexdigest(), "imports": "", "source": text})
    for row in rows:
        deps = []
        for spec in sorted(set(IMPORT_RE.findall(row["source"]))):
            if spec == lib["id"]:
                deps.append(spec)
                continue
            target = resolve(row["path"], spec)
            assert target in known, f"{row['path']} imports {spec} -> {target}, which is not in the list"
            deps.append(target)
        row["imports"] = ",".join(deps)
    licence_out = f"LICENSES/{tag}-LICENSE.txt"
    open(licence_out, "wb").write(get(base + lib["licence_file"]))
    rows_file = f"engine/{tag}.rows.json"
    json.dump(rows, open(rows_file, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), rows_file], check=True)
    index.append({
        "id": lib["id"], "version": lib["version"], "licence": lib["licence"], "homepage": lib["homepage"],
        "purpose": lib["purpose"], "source": f"npm package {lib['package']}@{lib['version']}, unchanged",
        "rows_png": rows_file + ".png", "rows_png_bytes": os.path.getsize(rows_file + ".png"),
        "bytes": os.path.getsize(rows_file),
        "sha256": hashlib.sha256(open(rows_file, "rb").read()).hexdigest(),
        "licence_text": licence_out,
        "files": [{k: r[k] for k in ("name", "path", "chars", "sha256", "imports")} for r in rows],
    })
    print(tag, len(rows), "files,", sum(r["chars"] for r in rows), "chars ->", os.path.getsize(rows_file + ".png"), "bytes as PNG")

json.dump({
    "note": ("Open-source JavaScript libraries, unchanged, for pages that may load pictures but not scripts. "
             "rows_png is a PNG-wrapped JSON list (layout as for models: letters HQB1, 4-byte length, then the file); "
             "bytes and sha256 describe that JSON file. Each entry of the list has name, path, version, chars, sha256, "
             "imports and source: sha256 is the checksum of that file's source text as UTF-8; imports lists what it "
             "imports, as the bare package name or as the path of another entry in the same list. Entries are in "
             "loading order: a file comes after everything it imports."),
    "libraries": index}, open("engine/engine.json", "w"), indent=1)
