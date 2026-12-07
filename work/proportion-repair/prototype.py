"""Preserve the original Claude mesh while testing the L4D2 proportion sequence."""

from collections import defaultdict
from math import degrees
from pathlib import Path
import json
import re
import shutil
import sys

import bpy
from mathutils import Matrix

REPAIR = Path(__file__).resolve().parent
PROJECT = REPAIR.parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

import compile_body
import fit_claude as fit
from import_claude import WORK, enable_mmd


SCALE = 39.37
V = fit.VALVE
STAGING = REPAIR / "addon"
SOURCE = REPAIR / "compile"
GAME = Path(r"D:\steam\steamapps\common\Left 4 Dead 2")


def preserve_rig(native, source):
    mapping, segments = fit.names_and_segments()
    mapping.pop("下半身")
    index = {item.name: i for i, item in enumerate(native)}
    mmd = {V + target: name for name, target in mapping.items()}
    origins = {name: source[label] for name, label in mmd.items()}
    for axis, side in (("左", "L"), ("右", "R")):
        origins[V + side + "_Toe0"] = source[axis + "足先EX"]
        origins[V + side + "_Knee"] = source[axis + "ひざ"]
        origins[V + side + "_Wrist"] = source[axis + "手首"]
        origins[V + side + "_Elbow"] = source[axis + "ひじ"]
    origins[V + "Spine1"] = source["上半身"].lerp(source["上半身2"], 0.48)
    origins[V + "Spine4"] = source["上半身2"].lerp(source["首"], 0.58)
    targets = {V + mapping[a]: V + mapping[b] for a, b in segments.items()}
    targets.update({V + a: V + b for a, b in (
        ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Spine4"),
        ("Spine4", "Neck1"), ("Neck1", "Head1"),
    )})
    rotations = {}
    for name, end in targets.items():
        a = native[index[name]].world.translation
        b = native[index[end]].world.translation
        if min((b - a).length, (origins[end] - origins[name]).length) > 0.01:
            rotations[name] = (b - a).rotation_difference(origins[end] - origins[name]).to_matrix()

    for side in "LR":
        keys = [V + side + "_" + label for label in ("Hand", "Finger2", "Finger1", "Finger4")]
        palm = fit.palm_frame(*(origins[key] for key in keys))
        original_palm = fit.palm_frame(*(native[index[key]].world.translation for key in keys))
        rotations[keys[0]] = palm @ original_palm.transposed()

    bones = []
    for entry in native:
        parent = bones[entry.parent].world if entry.parent >= 0 else Matrix.Identity(4)
        if entry.name in mmd or entry.name in origins:
            rotation = rotations.get(entry.name)
            if rotation is None and "_Finger" in entry.name:
                parent_name = bones[entry.parent].name
                rotation = rotations.get(parent_name)
            if rotation is None:
                rotation = Matrix.Identity(3)
            rotations[entry.name] = rotation
            world = (rotation @ entry.world.to_3x3()).to_4x4()
            world.translation = origins[entry.name]
        else:
            world = parent @ entry.local
        bones.append(fit.Bone(entry.name, entry.parent, parent.inverted() @ world, world))
    return bones, mapping


def assign_skin(rig, mesh, bones, mapping, coordinates):
    index = {bone.name: i for i, bone in enumerate(bones)}
    skirt = re.compile(r"^(qun(?:[_ -]|shi)|QUNhua|yaoshi)", re.I)
    mapping = {**mapping, "下半身": "Pelvis"}
    groups = []
    for group in mesh.vertex_groups:
        bone = rig.pose.bones.get(group.name)
        mapped = None
        while bone:
            name = bone.mmd_bone.name_j.removesuffix("D")
            if skirt.match(name):
                mapped = ("skirt", index[V + "Pelvis"])
            elif name.startswith(("後髪", "houfa__root", "cefa_")):
                mapped = ("long_hair", index[V + "Head1"])
            elif name.endswith("足先EX"):
                mapped = ("skin", index[V + ("L" if name[0] == "左" else "R") + "_Toe0"])
            elif name in mapping:
                mapped = ("skin", index[V + mapping[name]])
            if mapped is not None:
                break
            bone = bone.parent
        groups.append(mapped)
    face = {
        vert for polygon in mesh.data.polygons if polygon.material_index in (0, 1)
        for vert in polygon.vertices
    }
    head = index[V + "Head1"]
    upper_back = index[V + "Spine4"]
    hair_root_height = bones[head].world.translation.z - 4
    pelvis = index[V + "Pelvis"]
    thighs = (index[V + "L_Thigh"], index[V + "R_Thigh"])
    links = []
    for vertex, point in zip(mesh.data.vertices, coordinates, strict=True):
        if vertex.index in face:
            links.append([(head, 1.0)])
            continue
        weights = defaultdict(float)
        for group in vertex.groups:
            chosen = groups[group.group]
            if chosen is None or group.weight < 1e-6:
                continue
            kind, target = chosen
            if kind == "skirt":
                flow = max(0.0, min(0.6, (41 - point.z) * 0.07))
                left = max(0.0, min(1.0, 0.5 + point.x / 13))
                weights[thighs[0]] += group.weight * flow * left
                weights[thighs[1]] += group.weight * flow * (1 - left)
                weights[pelvis] += group.weight * (1 - flow)
            elif kind == "long_hair":
                follow_back = max(0.0, min(0.72, (hair_root_height - point.z) * 0.045))
                weights[target] += group.weight * (1 - follow_back)
                weights[upper_back] += group.weight * follow_back
            else:
                weights[target] += group.weight
        valid = [(joint, value) for joint, value in weights.items() if value > 1e-6]
        strongest = sorted(valid, key=lambda pair: -pair[1])[:3]
        total = sum(value for _, value in strongest)
        if not total:
            raise ValueError(f"No resolved deform groups for vertex {vertex.index}")
        links.append([(joint, value / total) for joint, value in strongest])
    return links, len(face)


def smd_pose(path, native, bones):
    lines = ["version 1", "nodes"]
    lines.extend(f'{i} "{bone.name}" {bone.parent}' for i, bone in enumerate(bones))
    lines.extend(("end", "skeleton"))
    for frame in (0, 1):
        lines.append(f"time {frame}")
        for i, (old, new) in enumerate(zip(native, bones, strict=True)):
            position = (new if frame == 0 else old).local.translation
            angles = new.local.to_euler("XYZ")
            lines.append(f"{i} " + " ".join(f"{v:.7f}" for v in (*position, *angles)))
    path.write_text("\n".join((*lines, "end", "")), encoding="ascii")


def protected_points(mesh):
    protected = (0, 1, 8, 9)
    return {
        index: set(tuple(mesh.data.vertices[vert].co) for polygon in mesh.data.polygons
                   if polygon.material_index == index for vert in polygon.vertices)
        for index in protected
    }


def simplify_clothing(mesh):
    original = protected_points(mesh)
    mesh.modifiers.clear()
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for item in mesh.data.vertices:
        item.select = False
    for item in mesh.data.edges:
        item.select = False
    for face in mesh.data.polygons:
        face.select = face.material_index not in original
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    fabric = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj != mesh)
    bpy.context.view_layer.objects.active = fabric
    modifier = fabric.modifiers.new("Source mesh vertex budget", "DECIMATE")
    modifier.ratio = 0.63
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    fabric.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.join()
    if protected_points(mesh) != original:
        raise ValueError("Clothing optimization touched protected head, skin or boot coordinates")
    mesh.data.calc_loop_triangles()
    print(f"Protected areas match exactly; runtime faces {len(mesh.data.loop_triangles)}")
    links = []
    for vertex in mesh.data.vertices:
        values = sorted(
            ((group.group, group.weight) for group in vertex.groups if group.weight > 1e-6),
            key=lambda item: -item[1],
        )[:3]
        total = sum(weight for _, weight in values)
        links.append([(joint, weight / total) for joint, weight in values])
    return links


def definebones(bones):
    output = []
    for bone in bones:
        parent = bones[bone.parent].name if bone.parent >= 0 else ""
        x, y, z = map(degrees, bone.local.to_euler("XYZ"))
        data = (*bone.local.translation, y, z, x)
        values = " ".join(f"{v:.7f}" for v in data)
        output.append(f'$definebone "{bone.name}" "{parent}" {values} 0 0 0 0 0 0')
    return output


def compile_model(bones, parts):
    original = (fit.REFERENCE / "survivor_producer.qc").read_text(encoding="ascii")
    allowed = {
        "$surfaceprop", "$contents", "$illumposition", "$eyeposition", "$ambientboost",
        "$mostlyopaque", "$attachment", "$cbox", "$bbox", "$skipboneinbbox",
        "$hboxset", "$hbox", "$bonemerge",
    }
    seen = set()
    distinct = []
    for line in original.splitlines():
        if not line or line.split(maxsplit=1)[0] not in allowed:
            continue
        if line.startswith("$attachment"):
            name = line.split('"', 2)[1]
            if name in seen:
                continue
            seen.add(name)
        distinct.append(line)
    gameplay = '$poseparameter "body_pitch"' + original.split('$poseparameter "body_pitch"', 1)[1]
    gameplay = gameplay.replace("\\", "/")
    shutil.copyfile(fit.REFERENCE / "survivor_producer_physics.smd", SOURCE / "survivor_producer_physics.smd")
    shutil.copytree(fit.REFERENCE / "survivor_producer_anims", SOURCE / "survivor_producer_anims", dirs_exist_ok=True)
    declared, known = [], {"producer", "ragdoll"}
    for ref in (WORK / "reference-animations" / "anim_producer.qc", REPAIR / "gesture-reference" / "anim_gestures.qc"):
        for label in re.findall(r'^\$sequence +"([^"]+)"', ref.read_text(encoding="utf-8", errors="replace"), re.M):
            if label.casefold() not in known:
                known.add(label.casefold())
                declared.append(f'$declaresequence "{label}"')
    qc = SOURCE / "claude_proportion.qc"
    qc.write_text("\n".join((
        '$modelname "survivors/survivor_producer.mdl"',
        '$cdmaterials "models/claude_rochelle/"',
        *distinct, *definebones(bones), gameplay, *declared,
        '$sequence Claude_Proportion claude_proportion.smd delta subtract Claude_Proportion 1 numframes 1 autoplay noautoik',
        *(f'$body "{Path(part).stem}" "{part}"' for part in parts),
        "",
    )), encoding="ascii")
    compile_body.COMPILE = SOURCE
    compile_body.STAGING = STAGING
    compile_body.valve_compile(qc, GAME)
    print(f"Compiled proportion prototype with {len(declared)} declared sequences.")


def main():
    fit.COMPILE = SOURCE
    SOURCE.mkdir(exist_ok=True)
    enable_mmd()
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "claude-import.blend"))
    rig = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    mesh = next(obj for obj in rig.children if obj.type == "MESH")
    native = fit.read_smd_bones(fit.REFERENCE / "producer_model_merged.smd")
    source = {
        pose.mmd_bone.name_j: (rig.matrix_world @ pose.bone.head_local) * SCALE
        for pose in rig.pose.bones
    }
    bones, mapping = preserve_rig(native, source)
    transform = mesh.matrix_world.copy()
    coordinates = [(transform @ vertex.co) * SCALE for vertex in mesh.data.vertices]
    links, face_count = assign_skin(rig, mesh, bones, mapping, coordinates)
    for vertex, point in zip(mesh.data.vertices, coordinates, strict=True):
        vertex.co = point
    mesh.data.update()
    smd_pose(SOURCE / "claude_proportion.smd", native, bones)
    fit.rig_mesh(mesh, bones, links)
    error = max((vertex.co - expected).length for vertex, expected in zip(mesh.data.vertices, coordinates, strict=True))
    if error > 1e-5:
        raise ValueError(f"Rest shape differs beyond a uniform scale: {error}")
    report = {
        "vertices": len(mesh.data.vertices), "face_vertices": face_count,
        "triangles": len(mesh.data.loop_triangles), "rest_position_max_error_inch": error,
        "max_bone_influences": max(map(len, links)),
    }
    (REPAIR / "rest-shape.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(REPAIR / "claude-preserved-rest.blend"))
    print(json.dumps(report))
    links = simplify_clothing(mesh)
    parts = fit.write_smd_parts(mesh.data, bones, links)
    compile_model(bones, parts)


if __name__ == "__main__":
    main()
