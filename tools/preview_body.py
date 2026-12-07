"""Render the fitted body in Blender for visual checks before the playtest."""

from pathlib import Path
from math import radians
import re
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_claude import PROJECT, SOURCE, WORK
from build_materials import MATERIALS, TEXTURES
from fit_claude import MMD_MATERIALS


def prepare_materials(mesh):
    for code, material in zip(MMD_MATERIALS, mesh.data.materials, strict=True):
        texture_stem = TEXTURES[MATERIALS[code]]
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        surface = nodes.new("ShaderNodeBsdfPrincipled")
        surface.inputs["Roughness"].default_value = 0.75
        surface.inputs["Specular IOR Level"].default_value = 0.22
        base = nodes.new("ShaderNodeTexImage")
        base.image = bpy.data.images.load(
            str(SOURCE / "textures" / f"{texture_stem}.png"), check_existing=True
        )
        links = material.node_tree.links
        links.new(base.outputs["Color"], surface.inputs["Base Color"])
        links.new(surface.outputs["BSDF"], output.inputs["Surface"])


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(label, position, power, size, target):
    data = bpy.data.lights.new(label, "AREA")
    data.energy = power
    data.shape = "DISK"
    data.size = size
    light = bpy.data.objects.new(label, data)
    bpy.context.collection.objects.link(light)
    light.location = position
    aim(light, target)


def source_pose(path, frame):
    source = path.read_text(encoding="ascii")
    nodes, _, posed = source.partition("\nend\nskeleton\n")
    nodes = nodes.split("\nnodes\n", 1)[1].splitlines()
    markers = tuple(re.finditer(r"(?m)^\s*time (\d+)\s*$", posed))
    wanted = next(i for i, marker in enumerate(markers) if int(marker[1]) == frame)
    end = markers[wanted + 1].start() if wanted + 1 < len(markers) else posed.index("\nend")
    data = {
        int(row[0]): list(map(float, row[1:]))
        for line in posed[markers[wanted].end() : end].strip().splitlines()
        if (row := line.split())
    }
    absolute, pose = {}, {}
    for node in nodes:
        index, name, parent = re.fullmatch(r'\s*(\d+) "(.*?)" (-?\d+)\s*', node).groups()
        index, parent = int(index), int(parent)
        xyz, angles = data[index][:3], data[index][3:]
        local = Matrix.Translation(xyz) @ Euler(angles, "XYZ").to_matrix().to_4x4()
        absolute[index] = absolute[parent] @ local if parent >= 0 else local
        pose[name] = absolute[index]
    return pose


def render():
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "claude-rochelle-body.blend"))
    mesh = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    rig = mesh.parent
    prepare_materials(mesh)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Neutral review world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.29, 0.32, 0.40, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.38
    area_light("Key", (42, -75, 91), 145000, 76, (0, 0, 43))
    area_light("Fill", (-55, -32, 55), 68000, 55, (0, 0, 36))
    area_light("Edge", (5, 51, 81), 125000, 52, (0, 0, 38))
    camera_data = bpy.data.cameras.new("Review camera")
    camera_data.type = "ORTHO"
    camera_data.clip_end = 1000
    camera = bpy.data.objects.new("Review camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 720, 1000
    camera_data.ortho_scale = 75
    output = PROJECT / "preview"
    output.mkdir(exist_ok=True)
    for name, position in (("blender-front", (0, -135, 44)), ("blender-three-quarter", (65, -130, 47))):
        camera.location = position
        aim(camera, (0, 0, 32.5))
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    animations = WORK / "reference-animations" / "anim_producer_anims"
    if not animations.is_dir():
        return
    correction = Matrix.Rotation(radians(-90), 4, "Z")
    for label, filename, frame in (
        ("standing-rifle", "Idle_Standing_Rifle.smd", 2),
        ("run-rifle", "a_CalmRunZero_Rifle.smd", 5),
        ("crouch-rifle", "Idle_Crouching_Rifle.smd", 2),
        ("incap-pistol", "Idle_Incap_Pistol.smd", 2),
    ):
        pose = source_pose(animations / filename, frame)
        for bone in rig.pose.bones:
            if bone.name in pose:
                bone.matrix = pose[bone.name] @ correction
                bpy.context.view_layer.update()
        evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        vertices = [evaluated.matrix_world @ point.co for point in evaluated.data.vertices]
        bounds = [(min(pos[i] for pos in vertices), max(pos[i] for pos in vertices)) for i in range(3)]
        center = Vector([(low + high) * 0.5 for low, high in bounds])
        height = bounds[2][1] - bounds[2][0]
        camera.location = center + Vector((75, -135, 28 if label != "incap-pistol" else 80))
        aim(camera, center)
        camera_data.ortho_scale = max(height * 1.17, 70 if label == "incap-pistol" else 40)
        scene.render.filepath = str(output / f"blender-{label}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render()
