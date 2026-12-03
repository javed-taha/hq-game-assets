"""Open an exported vehicle file the way the game will (materials built by name, palette strip, baked shading) and render it."""
import sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *
glb, ao, pal, out = sys.argv[1:5]
views = sys.argv[5].split(",") if len(sys.argv) > 5 else ["front34"]
reset()
bpy.ops.import_scene.gltf(filepath=glb)
aoimg = bpy.data.images.load(ao); aoimg.colorspace_settings.name = "Non-Color"
palimg = bpy.data.images.load(pal)
PAINT = {"paint1": ((0.02, 0.07, 0.25), 0.3, 0.6), "paint2": ((0.04, 0.04, 0.04), 0.3, 0.6)}
LAMP = {"headlight": (0.75, 0.8, 0.85), "brakelight": (0.35, 0.0, 0.0), "signallight": (0.6, 0.25, 0.0)}
for m in bpy.data.materials:
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    outn = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], outn.inputs[0])
    uv1 = nt.nodes.new("ShaderNodeUVMap"); 
    aon = nt.nodes.new("ShaderNodeTexImage"); aon.image = aoimg
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 0.85
    nt.links.new(aon.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    uv1.name = "uv_ao"; m["_ao_uv"] = 1
    nt.links.new(uv1.outputs[0], aon.inputs[0])
    name = m.name.split(".")[0]
    if name == "palette":
        uv0 = nt.nodes.new("ShaderNodeUVMap"); uv0.name = "uv_pal"
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = palimg; t.interpolation = "Closest"
        nt.links.new(uv0.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], mix.inputs[1])
        b.inputs["Roughness"].default_value = 0.6
    elif name in PAINT:
        c, r, me_ = PAINT[name]; mix.inputs[1].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me_
        b.inputs["Coat Weight"].default_value = 1.0
    elif name == "glass":
        mix.inputs[1].default_value = (0.05, 0.07, 0.08, 1); b.inputs["Alpha"].default_value = 0.4; b.inputs["Roughness"].default_value = 0.05
    elif name in LAMP:
        mix.inputs[1].default_value = (*LAMP[name], 1); b.inputs["Roughness"].default_value = 0.15
# name the UV sets on each mesh
for o in bpy.data.objects:
    if o.type == "MESH":
        names = [l.name for l in o.data.uv_layers]
        for m in o.data.materials:
            if m is None: continue
            for n in m.node_tree.nodes:
                if n.name == "uv_ao" and len(names) > 1: n.uv_map = names[1]
                if n.name == "uv_pal" and names: n.uv_map = names[0]
for v in views:
    render(out.replace(".jpg", f"_{v}.jpg"), v, size=(960, 600), samples=24, target=(0, 0.95, -0.1), dist=10.5)
