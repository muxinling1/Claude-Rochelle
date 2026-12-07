"""Compare the left cuff in the same rifle pose under matched lighting."""

from math import radians
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cuff import (
    ANIMATIONS, COMPILE, HERE, JACKET, PROJECT, REFERENCE, VALVE, authored_translations,
    links, local_pose, read_smd_bones, read_triangles, source_pose, tilt_neck,
)
from preview_body import aim, area_light, prepare_materials


def add_jacket(path, rig, bones, material):
    _, triangles = read_triangles(path)
    vertices = {}
    faces, ordered = [], []
    for _, fields in triangles:
        corners = []
        for row in fields:
            cached = tuple(row)
            if cached not in vertices:
                vertices[cached] = len(ordered)
                ordered.append(row)
            corners.append(vertices[cached])
        faces.append(corners)
    shape = bpy.data.meshes.new(path.parent.name)
    shape.from_pydata([tuple(map(float, row[1:4])) for row in ordered], [], faces)
    shape.update()
    shape.materials.append(material)
    uv = shape.uv_layers.new().uv
    normals = []
    for poly, face in zip(shape.polygons, faces, strict=True):
        poly.use_smooth = True
        for index, vertex in zip(poly.loop_indices, face, strict=True):
            row = ordered[vertex]
            uv[index].vector = tuple(map(float, row[7:9]))
            normals.append(tuple(map(float, row[4:7])))
    shape.normals_split_custom_set(normals)
    jacket = bpy.data.objects.new(shape.name, shape)
    bpy.context.collection.objects.link(jacket)
    jacket.parent = rig
    weights = [jacket.vertex_groups.new(name=bone.name) for bone in bones]
    for vertex, fields in enumerate(ordered):
        for i, weight in links(fields).items():
            if weight > 0:
                weights[i].add([vertex], weight, "REPLACE")
    modifier = jacket.modifiers.new("Rochelle skin weights", "ARMATURE")
    modifier.object = rig
    return jacket


def main():
    model = PROJECT / "work" / "proportion-repair" / "claude-preserved-rest.blend"
    bpy.ops.wm.open_mainfile(filepath=str(model))
    scene = bpy.context.scene
    mesh = next(obj for obj in scene.objects if obj.type == "MESH")
    rig = mesh.parent
    prepare_materials(mesh)
    bones = read_smd_bones(JACKET)
    native = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    jacket_slot = 10
    jacket_material = mesh.data.materials[jacket_slot]
    geometry = bmesh.new()
    geometry.from_mesh(mesh.data)
    bmesh.ops.delete(geometry, geom=[f for f in geometry.faces if f.material_index == jacket_slot],
                     context="FACES")
    geometry.to_mesh(mesh.data)
    geometry.free()
    pose = source_pose(ANIMATIONS / "Idle_Standing_Rifle.smd", 0)
    fingers = authored_translations(native)
    neck = tilt_neck(bones)
    rotation = Matrix.Rotation(radians(-90), 4, "Z")
    world = []
    for idx, bone in enumerate(bones):
        local = local_pose(pose, native, idx)
        if bone.name in pose:
            local.translation += neck.get(idx, bone.local.translation) - fingers.get(idx, native[idx].local.translation)
        else:
            local = bone.local.copy()
        world.append(local if bone.parent < 0 else world[bone.parent] @ local)
        rig.pose.bones[bone.name].matrix = world[-1] @ rotation
        bpy.context.view_layer.update()
    wrist_index = next(i for i, bone in enumerate(bones) if bone.name == VALVE + "L_Hand")
    wrist = world[wrist_index].translation
    camera_data = bpy.data.cameras.new("Cuff comparison")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 11.5
    camera = bpy.data.objects.new("Cuff comparison", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = wrist + Vector((39, -35, 15))
    aim(camera, wrist)
    scene.camera = camera
    scene.world = bpy.data.worlds.new("Cuff background")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.27, 0.32, 0.43, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    area_light("Key", camera.location + Vector((5, -4, 8)), 35000, 42, wrist)
    area_light("Fill", wrist + Vector((3, -18, -13)), 7800, 20, wrist)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = 860, 620
    scene.render.image_settings.file_format = "PNG"
    output = HERE / "preview"
    output.mkdir(exist_ok=True)
    before = add_jacket(JACKET, rig, bones, jacket_material)
    scene.render.filepath = str(output / "before-cuff.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(before, do_unlink=True)
    add_jacket(COMPILE / JACKET.name, rig, bones, jacket_material)
    bpy.context.view_layer.update()
    scene.render.filepath = str(output / "after-cuff.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
