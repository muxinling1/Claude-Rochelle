"""Render matching neutral views of the source PMX and the new bind pose."""

from pathlib import Path
import sys

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))

from import_claude import WORK
from preview_body import aim, area_light, prepare_materials


def render(label, model, resize):
    bpy.ops.wm.open_mainfile(filepath=str(model))
    scene = bpy.context.scene
    mesh = next(obj for obj in scene.objects if obj.type == "MESH")
    mesh.modifiers.clear()
    world = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.matrix_world = Matrix.Scale(resize, 4) @ world
    prepare_materials(mesh)
    scene.world = bpy.data.worlds.new("Neutral background")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.27, 0.30, 0.37, 1)
    background.inputs["Strength"].default_value = 0.45
    area_light("Key", (39, -72, 90), 143000, 72, (0, 0, 44))
    area_light("Fill", (-55, -32, 55), 76000, 55, (0, 0, 42))
    camera_data = bpy.data.cameras.new("Neutral camera")
    camera = bpy.data.objects.new("Neutral camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera_data.type = "ORTHO"
    camera_data.clip_end = 500
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    output = HERE / "preview"
    output.mkdir(exist_ok=True)
    views = (
        ("full", (0, -125, 40), (0, 0, 33), 76, (680, 880)),
        ("face", (0, -95, 59), (0, -2, 59.9), 13.2, (620, 620)),
        ("hand", (49, -65, 49), (19.9, -0.5, 41), 13.5, (620, 620)),
        ("legs", (36, -110, 8), (0, 0, 9), 24, (620, 620)),
    )
    for name, location, target, scale, size in views:
        camera.location = location
        aim(camera, target)
        camera_data.ortho_scale = scale
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = str(output / f"{label}-{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render("source", WORK / "claude-import.blend", 39.37)
    render("rebound", HERE / "claude-preserved-rest.blend", 1.0)
