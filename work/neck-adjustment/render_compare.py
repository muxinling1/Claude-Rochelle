"""Render one matching RocheIle motion sample before and after the neck animation tweak."""

from pathlib import Path
from math import radians
import sys

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_neck import BASE, PROJECT, V, fit_claude, source_pose, tilt_neck
from preview_body import aim, area_light, prepare_materials


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BASE / "claude-preserved-rest.blend"))
    scene = bpy.context.scene
    mesh = next(obj for obj in scene.objects if obj.type == "MESH")
    rig = mesh.parent
    prepare_materials(mesh)
    model = fit_claude.read_smd_bones(BASE / "compile" / "claude_face.smd")
    original = fit_claude.read_smd_bones(fit_claude.REFERENCE / "producer_model_merged.smd")
    anim = PROJECT / "work" / "reference-animations" / "anim_producer_anims" / "Idle_Standing_Rifle.smd"
    pose = source_pose(anim, 0)
    rotate_bone_axes = Matrix.Rotation(radians(-90), 4, "Z")

    scene.world = bpy.data.worlds.new("Side comparison")
    scene.world.use_nodes = True
    backdrop = scene.world.node_tree.nodes["Background"]
    backdrop.inputs["Color"].default_value = (0.28, 0.31, 0.39, 1)
    backdrop.inputs["Strength"].default_value = 0.4
    area_light("Key", (50, -50, 85), 128000, 68, (0, 0, 54))
    area_light("Fill", (65, 35, 75), 90000, 62, (0, 0, 51))
    data = bpy.data.cameras.new("Matching profile camera")
    data.type = "ORTHO"
    data.ortho_scale = 25
    camera = bpy.data.objects.new("Matching profile camera", data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 800, 760
    scene.render.image_settings.file_format = "PNG"
    for name, correction in (("before", {}), ("after", tilt_neck(model))):
        world = []
        for index, (bone, source_bone) in enumerate(zip(model, original, strict=True)):
            if bone.name in pose:
                local = pose[bone.name].copy()
                if bone.parent >= 0:
                    local = pose[model[bone.parent].name].inverted() @ local
                local.translation += correction.get(index, bone.local.translation) - source_bone.local.translation
            else:
                local = bone.local.copy()
            world.append(local if bone.parent < 0 else world[bone.parent] @ local)
            rig.pose.bones[bone.name].matrix = world[-1] @ rotate_bone_axes
            bpy.context.view_layer.update()
        chest = rig.pose.bones[V + "Spine4"].matrix.translation
        target = chest.copy()
        target.z += 4.2
        camera.location = target + (Matrix.Translation((90, -21, 0)).translation)
        aim(camera, target)
        scene.render.filepath = str(HERE / "preview" / f"{name}-profile.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
