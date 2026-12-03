"""Second half of the car conversion: pictures, PNG-wrapped models and the list entry.

Usage (from the top of the repository):  python3 tools/vehicle_pictures.py <folder written by tools/vehicle.mjs>
Writes vehicles/car_concept/* and vehicles/vehicles.json.
"""
import sys, os, json, hashlib, shutil, subprocess
from PIL import Image

src = sys.argv[1]; out = "vehicles/car_concept"; os.makedirs(out, exist_ok=True)
facts = json.load(open(os.path.join(src, "facts.json")))
HERE = os.path.dirname(os.path.abspath(__file__))

# Baked shading (ambient occlusion) for the second UV set, and the dashboard's gauges.
Image.open(os.path.join(src, "src_ao.png")).convert("L").resize((1024, 1024), Image.LANCZOS).convert("RGB").save(f"{out}/ao.webp", "WEBP", quality=84, method=6)
Image.open(os.path.join(src, "src_dashboard.png")).convert("RGB").save(f"{out}/dashboard_emissive.webp", "WEBP", quality=92, method=6)

# Palette strips: one 8x8 square per plain-coloured material. Colour is stored sRGB-encoded; the second strip holds
# roughness in green and metalness in blue (red is 255), the layout three.js expects for roughnessMap and metalnessMap.
srgb = lambda c: round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))
pal = facts["palette"]; S = 8
col = Image.new("RGB", (len(pal) * S, S)); orm = Image.new("RGB", (len(pal) * S, S))
for p in pal:
    col.paste(tuple(srgb(c) for c in p["color_linear"]), (p["index"] * S, 0, p["index"] * S + S, S))
    orm.paste((255, round(255 * p["roughness"]), round(255 * p["metalness"])), (p["index"] * S, 0, p["index"] * S + S, S))
col.save(f"{out}/palette_color.png"); orm.save(f"{out}/palette_orm.png")

lods = []
for l in facts["lods"]:
    glb = os.path.join(src, l["file"]); wrapped = f"{out}/{l['file']}.png"
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True); shutil.move(glb + ".png", wrapped)
    lods.append({"level": l["level"], "use": l["use"], "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped),
                 "bytes": os.path.getsize(glb), "sha256": hashlib.sha256(open(glb, "rb").read()).hexdigest(),
                 "triangles": l["triangles"], "draw_calls": l["draw_calls"], "nodes": l["nodes"], "materials": l["materials"]})

pv = facts["pivots"]; b = facts["bounds"]; wheels = {k: pv[k]["position"] for k in ("wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr")}
car = {
    "id": "car_concept", "kind": "car", "name": "Concept sports car with a central driving seat",
    "source": "Khronos glTF Sample Assets, Car Concept",
    "source_url": "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept",
    "licence": "CC-BY-4.0",
    "credit": ("Car Concept by Eric Chadwick, (c) 2024 Darmstadt Graphics Group GmbH, CC BY 4.0, started from a public-domain "
               "model by Unity Fan. Changes: all logos removed, simplified to three levels of detail, parts regrouped, "
               "plain-coloured materials merged into one palette material, glass and lamp materials simplified."),
    "units": "metres, Y up, the car faces +Z, tyres rest on y = 0, the origin is on the ground between the axles' midlines",
    "size_m": {"length": round(b["max"][2] - b["min"][2], 3), "width_with_mirrors": round(b["max"][0] - b["min"][0], 3), "height": round(b["max"][1], 3),
               "front_z": b["max"][2], "rear_z": b["min"][2]},
    "wheelbase_m": round(wheels["wheel_fl"][2] - wheels["wheel_rl"][2], 3), "wheel_radius_m": 0.384, "tyre_width_m": 0.3,
    "wheel_centres": wheels,
    "lods": lods,
    "nodes": {
        "body": "does not move",
        "door_l": {"pivot": pv["door_l"]["position"], "moves": "hinged at its front edge: set rotation.y; NEGATIVE angles swing it open (outwards, towards +X); about -1.0 rad is wide open", "level": "0 only"},
        "door_r": {"pivot": pv["door_r"]["position"], "moves": "hinged at its front edge: set rotation.y; POSITIVE angles swing it open (towards -X); about +1.0 rad is wide open", "level": "0 only"},
        "steering": {"pivot": pv["steering"]["position"], "rotation_xyzw": pv["steering"]["rotation_xyzw"], "moves": "leave this node alone: it only tilts the wheel onto its column", "level": "0 only"},
        "steering_spin": {"moves": "set rotation.z; positive turns the wheel anticlockwise as the driver sees it (steering left)", "level": "0 only"},
        "wheel_fl / wheel_fr / wheel_rl / wheel_rr": {"moves": "a pivot at the wheel's centre. Steer the two front ones with rotation.y (positive = left). Move the node up and down for suspension travel.", "level": "0 and 1"},
        "wheel_*_spin": {"moves": "rolls: add distance / wheel_radius_m to rotation.x when the car moves forward (+Z)", "level": "0 only; at level 1 the wheel is one mesh under wheel_*, and rolling it is not needed at that distance"},
        "wheel_*_caliper": {"moves": "brake caliper: steers with the wheel but must not roll", "level": "0 only"},
        "*_mesh": "every named node above carries its mesh on a child called <name>_mesh, which holds the storage scaling. Never move the _mesh nodes.",
    },
    "people": {
        "note": "Positions in the car's own space. The driver sits in the middle; two passengers sit beside and slightly behind. The seats are very low: the cushion is about 0.15 m above the ground, so legs must stretch forward, not hang down as on a chair.",
        "driver": {"seat_surface": [0.0, 0.15, 0.58], "backrest_touches": [0.0, 0.6, 0.36], "faces": "+Z", "head_about": [0.0, 0.92, 0.3]},
        "passenger_l": {"seat_surface": [0.55, 0.17, 0.02], "faces": "+Z"}, "passenger_r": {"seat_surface": [-0.55, 0.17, 0.02], "faces": "+Z"},
        "steering_wheel": {"centre": facts["steering"]["centre"], "axis_towards_driver": facts["steering"]["axis"], "rim_radius": facts["steering"]["rim_radius"],
                           "hands": "left hand at 9 o'clock, right hand at 3 o'clock on the rim"},
        "pedals": {"accelerator": [-0.075, 0.22, 1.5], "brake": [0.076, 0.25, 1.52]},
        "door_handles": {"l": [0.83, 1.03, -0.48], "r": [-0.83, 1.03, -0.48]},
        "stand_to_get_in": {"l": [1.75, 0.0, 0.25], "r": [-1.75, 0.0, 0.25]},
    },
    "physics_hints": {
        "note": "Starting values for a raycast-vehicle model; tune by feel.",
        "mass_kg": 1400, "chassis_box_half_extents": [0.98, 0.34, 2.12], "chassis_box_centre": [0.0, 0.56, 0.24],
        "collision_boxes_when_parked": [{"half_extents": [1.1, 0.42, 2.18], "centre": [0.0, 0.5, 0.24]}, {"half_extents": [0.8, 0.2, 1.0], "centre": [0.0, 0.95, -0.1]}],
        "suspension_rest_length": 0.18, "suspension_travel": 0.12,
    },
    "materials": {
        "note": ("Models carry no pictures. Build each material by name. ao.webp is baked shading for the SECOND UV set (aoMap, "
                 "channel 1) and suits every material. Do not flip pictures vertically (flipY = false), as for the characters. "
                 "palette_color.png (sRGB) and palette_orm.png (roughness in green, metalness in blue) are strips of 8-pixel "
                 "squares; faces of the palette material point at the middle of their square with the FIRST UV set. Load both "
                 "strips with nearest filtering and no mipmaps. Colours below are linear RGB."),
        "palette": {"map": f"{out}/palette_color.png", "roughness_metalness_map": f"{out}/palette_orm.png", "roughness": 1, "metalness": 1, "ao_map": f"{out}/ao.webp"},
        "paint1": {"what": "main body colour", "color": [0.67, 0.0, 0.0], "metalness": 0.7, "roughness": 0.28, "clearcoat": 1.0, "clearcoat_roughness": 0.06, "ao_map": f"{out}/ao.webp",
                   "note": "clearcoat needs MeshPhysicalMaterial; use it on the higher quality levels and plain MeshStandardMaterial with roughness 0.2 otherwise"},
        "paint2": {"what": "roof and accent panels", "color": [0.04, 0.04, 0.04], "metalness": 0.7, "roughness": 0.3, "clearcoat": 1.0, "clearcoat_roughness": 0.06, "ao_map": f"{out}/ao.webp"},
        "glass": {"color": [0.05, 0.07, 0.08], "opacity": 0.4, "transparent": True, "roughness": 0.05, "metalness": 0.0, "note": "draw after the opaque parts; depthWrite false"},
        "headlight": {"color": [0.02, 0.02, 0.02], "emissive": [0.54, 0.74, 1.0], "emissive_intensity_on": 8, "emissive_intensity_off": 0.15},
        "brakelight": {"color": [0.02, 0.0, 0.0], "emissive": [0.7, 0.0, 0.0], "emissive_intensity_on": 4, "emissive_intensity_off": 0.5, "note": "off = tail lamps at night level; on = braking"},
        "signallight": {"color": [0.02, 0.01, 0.0], "emissive": [0.8, 0.35, 0.0], "emissive_intensity_on": 3, "emissive_intensity_off": 0.0},
        "dashboard": {"color": [0.0, 0.0, 0.0], "emissive": [1.0, 0.26, 0.0], "emissive_map": f"{out}/dashboard_emissive.webp", "emissive_intensity_on": 3, "note": "uses the FIRST UV set"},
    },
    "paint_presets": [
        {"id": "carmine", "paint1": [0.67, 0.0, 0.0], "paint2": [0.04, 0.04, 0.04]},
        {"id": "pearl", "paint1": [0.5, 0.5, 0.5], "paint2": [0.4, 0.4, 0.4]},
        {"id": "graphite", "paint1": [0.15, 0.15, 0.15], "paint2": [0.1, 0.1, 0.1]},
        {"id": "white", "paint1": [0.82, 0.82, 0.8], "paint2": [0.03, 0.03, 0.03]},
        {"id": "silver", "paint1": [0.42, 0.44, 0.47], "paint2": [0.05, 0.05, 0.055]},
        {"id": "blue", "paint1": [0.01, 0.06, 0.3], "paint2": [0.03, 0.03, 0.035]},
        {"id": "green", "paint1": [0.01, 0.12, 0.05], "paint2": [0.03, 0.03, 0.03]},
        {"id": "yellow", "paint1": [0.75, 0.45, 0.01], "paint2": [0.03, 0.03, 0.03]},
        {"id": "black", "paint1": [0.012, 0.012, 0.014], "paint2": [0.06, 0.06, 0.065]},
    ],
    "palette": pal,
}
json.dump({"note": ("Vehicles. Each has levels of detail as PNG-wrapped glTF files (unwrap as for models; the files use "
                    "KHR_mesh_quantization, which three.js's GLTFLoader reads without any decoder). Show level 0 for the car "
                    "being driven and cars within a few metres, level 1 at middle distance, level 2 far away."),
           "vehicles": [car]}, open("vehicles/vehicles.json", "w"), indent=1)
print("car_concept:", ", ".join(f"lod{l['level']} {l['triangles']} tris {l['file_png_bytes']} B" for l in lods), "| pictures:",
      {f: os.path.getsize(f"{out}/{f}") for f in ("ao.webp", "dashboard_emissive.webp", "palette_color.png", "palette_orm.png")})
