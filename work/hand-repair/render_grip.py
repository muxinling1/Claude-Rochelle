"""Render the same weapon animation frame with both finger reference poses."""

from math import radians
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_hands import (
    ANIMATIONS, HERE, PROJECT, REFERENCE, REFERENCE_POSES, RESTORE, authored_translations,
    local_pose, read_smd_bones, source_pose,
)
sys.path.insert(0, str(RESTORE))
from build_neck import tilt_neck
from preview_body import aim, area_light, prepare_materials


def main():
    model = PROJECT / "work" / "proportion-repair" / "claude-preserved-rest.blend"
    bpy.ops.wm.open_mainfile(filepath=str(model))
    scene = bpy.context.scene
    mesh = next(obj for obj in scene.objects if obj.type == "MESH")
    rig = mesh.parent
    prepare_materials(mesh)
    native = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    custom = read_smd_bones(RESTORE / "compile" / "claude_face.smd")
    correction = tilt_neck(custom)
    fingers = authored_translations(native)
    bone_axes = Matrix.Rotation(radians(-90), 4, "Z")
    indexes = {bone.name: i for i, bone in enumerate(native)}
    wrist = indexes["ValveBiped.Bip01_R_Hand"]
    middle = indexes["ValveBiped.Bip01_R_Finger2"]

    scene.world = bpy.data.worlds.new("Finger comparison")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.35, 0.43, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.52
    camera_data = bpy.data.cameras.new("Identical grip view")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 12.8
    camera = bpy.data.objects.new("Identical grip view", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 850, 580
    scene.render.image_settings.file_format = "PNG"
    output = HERE / "preview"
    output.mkdir(exist_ok=True)
    for weapon in ("rifle",):
        pose = source_pose(ANIMATIONS / f"{REFERENCE_POSES[weapon]}.smd", 0)
        for label in ("before", "after"):
            matrices = []
            for i, bone in enumerate(custom):
                current = local_pose(pose, native, i)
                if bone.name in pose:
                    root = fingers.get(i, native[i].local.translation) if label == "after" else native[i].local.translation
                    current.translation += correction.get(i, bone.local.translation) - root
                else:
                    current = bone.local.copy()
                absolute = current if bone.parent < 0 else matrices[bone.parent] @ current
                matrices.append(absolute)
                rig.pose.bones[bone.name].matrix = absolute @ bone_axes
                bpy.context.view_layer.update()
            if label == "before":
                center = matrices[wrist].translation.lerp(matrices[middle].translation, 0.56)
                for other in scene.objects:
                    if other.type == "LIGHT":
                        bpy.data.objects.remove(other, do_unlink=True)
                forward = matrices[wrist].to_3x3() @ Vector((0, 0, -1))
                camera.location = center + 48 * forward + Vector((11, -6, 5))
                aim(camera, center)
                area_light("Palm key", camera.location + Vector((7, 8, 14)), 28000, 40, center)
                area_light("Palm fill", camera.location + Vector((-10, 2, -8)), 10000, 26, center)
            scene.render.filepath = str(output / f"{label}-{weapon}-animation.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
