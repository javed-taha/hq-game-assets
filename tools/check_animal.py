"""Re-open an exported animal, play one clip to a given time and render it: proves the file carries skin, colour and motion."""
import sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *
glb, clip, frame, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
reset(); bpy.context.scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=glb)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
mesh = [o for o in bpy.data.objects if o.type == "MESH"][0]
acts = {a.name.split(".")[0]: a for a in bpy.data.actions}
print("actions", sorted(acts), "colour attributes", [c.name for c in mesh.data.color_attributes])
if arm.animation_data is None: arm.animation_data_create()
for tr in arm.animation_data.nla_tracks: tr.mute = True
a = acts[clip]; arm.animation_data.action = a
try: arm.animation_data.action_slot = a.slots[0]
except Exception as e: print("slot", e)
bpy.context.scene.frame_set(frame)
for m in mesh.data.materials:
    nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
    if b and not b.inputs["Base Color"].is_linked:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = mesh.data.color_attributes[0].name; nt.links.new(at.outputs["Color"], b.inputs["Base Color"])
H = max((mesh.matrix_world @ v.co).z for v in mesh.data.vertices)
render(out, (0.85, 0.25, 0.7), size=(640, 420), samples=16, target=(0, H * 0.5, 0), dist=max(H * 4.5, 0.9))
