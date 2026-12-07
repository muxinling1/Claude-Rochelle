"""Fit the Claude PMX mesh to the bind pose of the local Rochelle model."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from math import radians
from pathlib import Path
import json
import re
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_claude import WORK, enable_mmd
from build_materials import MATERIALS


REFERENCE = WORK / "decompiled"
COMPILE = WORK / "compile"
VALVE = "ValveBiped.Bip01_"
MMD_MATERIALS = (
    "face", "face_overlay", "skirt", "skirt_overlay", "skirt_trim", "fringe",
    "hair", "hairpin", "boots", "skin", "jacket",
)


@dataclass
class Bone:
    name: str
    parent: int
    local: Matrix
    world: Matrix


def read_smd_bones(path):
    smd = path.read_text(encoding="ascii")
    nodes, _, skeleton = smd.partition("\nend\nskeleton\n")
    frames = skeleton.split("\nend", 1)[0].strip().splitlines()
    bones = []
    for row, pose in zip(nodes.split("\nnodes\n", 1)[1].splitlines(), frames[1:], strict=True):
        index, name, parent = re.fullmatch(r'\s*(\d+) "(.*?)" (-?\d+)\s*', row).groups()
        pose_index, *values = pose.split()
        if int(index) != len(bones) or pose_index != index:
            raise ValueError(f"Unexpected bone order in {path}")
        translation, rotation = [float(v) for v in values[:3]], [float(v) for v in values[3:]]
        local = Matrix.Translation(translation) @ Euler(rotation, "XYZ").to_matrix().to_4x4()
        parent = int(parent)
        world = local if parent == -1 else bones[parent].world @ local
        bones.append(Bone(name, parent, local, world))
    return bones


def names_and_segments():
    mapping = {
        "腰": "Pelvis", "下半身": "Pelvis", "上半身": "Spine",
        "上半身2": "Spine2", "首": "Neck1", "頭": "Head1",
    }
    segments = {}
    for side, mmd in (("L", "左"), ("R", "右")):
        suffix = (
            ("肩", "Clavicle"), ("腕", "UpperArm"), ("ひじ", "Forearm"), ("手首", "Hand"),
            ("足", "Thigh"), ("ひざ", "Calf"), ("足首", "Foot"), ("つま先", "Toe0"),
        )
        mapping.update({mmd + src: f"{side}_{dst}" for src, dst in suffix})
        for start, end in (("肩", "腕"), ("腕", "ひじ"), ("ひじ", "手首"),
                           ("足", "ひざ"), ("ひざ", "足首"), ("足首", "つま先")):
            segments[mmd + start] = mmd + end
        for finger, label in enumerate(("親指", "人指", "中指", "薬指", "小指")):
            digits = "０１２" if finger == 0 else "１２３"
            for i, digit in enumerate(digits):
                source = mmd + label + digit
                mapping[source] = f"{side}_Finger{finger}" + (str(i) if i else "")
                if i < 2:
                    segments[source] = mmd + label + digits[i + 1]
        segments[mmd + "手首"] = mmd + "中指１"
    return mapping, segments


def palm_frame(wrist, middle, index, pinky):
    along = (middle - wrist).normalized()
    across = pinky - index
    across = (across - along * across.dot(along)).normalized()
    return Matrix((along, across, along.cross(across))).transposed()


class Fit:
    def __init__(self, rig, bones):
        self.bones = bones
        self.index = {bone.name: i for i, bone in enumerate(bones)}
        self.mapping, self.segments = names_and_segments()
        self.source = {
            pb.mmd_bone.name_j: rig.matrix_world @ pb.bone.head_local for pb in rig.pose.bones
        }
        self.skirt_prefix = re.compile(r"^(qun(?:[_ -]|shi)|QUNhua|yaoshi)", re.I)
        self.z_anchors = (
            (0.0, 0.0),
            (self.source["左足首"].z, self.target("左足首").z),
            (self.source["左ひざ"].z, self.target("左ひざ").z),
            (self.source["左足"].z, self.target("左足").z),
            (self.source["左腕"].z, self.target("左腕").z),
            (self.source["頭"].z, self.target("頭").z),
            (self.source["頭"].z + 0.22, self.target("頭").z + 8.6),
        )
        self.original = {name: self.scale(position) for name, position in self.source.items()}
        self.transforms = {}
        self.hand_rotation = {}
        for side in "左右":
            palm = [side + name for name in ("手首", "中指１", "人指１", "小指１")]
            self.hand_rotation[side] = palm_frame(*map(self.target, palm)) @ palm_frame(
                *(self.original[name] for name in palm)
            ).transposed()
        for name in self.mapping:
            self.transforms[name] = self.make_transform(name)

    def target(self, name):
        return self.bones[self.index[VALVE + self.mapping[name]]].world.translation

    def scale(self, point):
        i = max(0, min(len(self.z_anchors) - 2, bisect_right(self.z_anchors, (point.z,)) - 1))
        (low, a), (high, b) = self.z_anchors[i : i + 2]
        z = a + (b - a) * (point.z - low) / (high - low)
        return Vector((39.0 * point.x, 38.0 * point.y + 0.6, z))

    def make_transform(self, name):
        start, end = self.original[name], self.segments.get(name)
        target = self.target(name)
        is_hand = any(key in name for key in ("指", "手首"))
        rotate = self.hand_rotation[name[0]].copy() if is_hand else Matrix.Identity(3)
        if end and "手首" not in name:
            original = rotate @ (self.original[end] - start)
            desired = self.target(end) - target
            if min(original.length, desired.length) > 1e-4:
                axis = original.normalized()
                stretch = Matrix.Identity(3)
                diff = desired.length / original.length - 1
                if "足首" in name:
                    diff *= 0.4
                for row in range(3):
                    for col in range(3):
                        stretch[row][col] += diff * axis[row] * axis[col]
                rotate = original.rotation_difference(desired).to_matrix() @ stretch @ rotate
        if name in {"腰", "下半身", "上半身", "上半身2", "首", "頭"}:
            target = start.lerp(target, 0.36 if name != "頭" else 0.75)
        return rotate, target - rotate @ start

    def mapped_group(self, pose_bone):
        # MMD Tools also stores edge scales and vertex order as vertex groups.
        if pose_bone is None:
            return None
        while pose_bone:
            name = pose_bone.mmd_bone.name_j
            if self.skirt_prefix.match(name):
                return "下半身", True
            if name in self.mapping:
                return name, False
            bare = re.sub(r"D$", "", name)
            if bare.endswith("足先EX"):
                return bare[0] + "つま先", False
            if bare in self.mapping:
                return bare, False
            pose_bone = pose_bone.parent
        return "腰", False

    def vertex(self, source, groups, group_map):
        scaled = self.scale(source)
        position, weights, total = Vector(), defaultdict(float), 0.0
        for group in groups:
            mapping = group_map[group.group]
            if mapping is None or group.weight <= 1e-6:
                continue
            name, skirt = mapping
            rotate, translation = self.transforms[name]
            position += group.weight * (rotate @ scaled + translation)
            total += group.weight
            if skirt:
                follow = max(0.0, min(0.64, (1.057 - source.z) * 2.5))
                left = max(0.0, min(1.0, 0.5 + source.x * 5.0))
                weights[self.index[VALVE + "L_Thigh"]] += group.weight * follow * left
                weights[self.index[VALVE + "R_Thigh"]] += group.weight * follow * (1 - left)
                weights[self.index[VALVE + "Pelvis"]] += group.weight * (1 - follow)
            else:
                weights[self.index[VALVE + self.mapping[name]]] += group.weight
        if total <= 1e-6:
            raise ValueError("A visible vertex is missing PMX bone weights")
        links = sorted(weights.items(), key=lambda pair: pair[1], reverse=True)[:3]
        normalized = sum(weight for _, weight in links)
        return position / total, [(index, weight / normalized) for index, weight in links]


def write_smd_parts(mesh, bones, links):
    nodes, skeleton = [], []
    for i, bone in enumerate(bones):
        nodes.append(f'{i} "{bone.name}" {bone.parent}\n')
        values = (*bone.local.translation, *bone.local.to_euler("XYZ"))
        skeleton.append(f'{i} ' + ' '.join(f"{value:.6f}" for value in values) + '\n')
    header = "version 1\nnodes\n" + "".join(nodes) + "end\nskeleton\ntime 0\n"
    header += "".join(skeleton) + "end\ntriangles\n"
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers.active.uv
    normals = mesh.corner_normals
    paths = []
    for i, name in enumerate(MMD_MATERIALS):
        faces = [tri for tri in mesh.loop_triangles if tri.material_index == i and tri.area > 1e-7]
        if not faces:
            raise ValueError(f"No exportable triangles for {name}")
        path = COMPILE / f"claude_{name}.smd"
        with path.open("w", encoding="ascii", newline="\n") as out:
            out.write(header)
            for triangle in faces:
                out.write(f"{name}\n")
                for vert, corner in zip(triangle.vertices, triangle.loops, strict=True):
                    vertex_weights = links[vert]
                    data = (*mesh.vertices[vert].co, *normals[corner].vector, *uv[corner].vector)
                    fields = " ".join(f"{value:.6f}" for value in data)
                    weights = " ".join(f"{joint} {weight:.6f}" for joint, weight in vertex_weights)
                    out.write(f"{vertex_weights[0][0]} {fields} {len(vertex_weights)} {weights}\n")
            out.write("end\n")
        paths.append(path.name)
    return paths


def rig_mesh(mesh, bones, links):
    mesh.modifiers.clear()
    mesh.parent = None
    for obj in list(bpy.context.scene.objects):
        if obj != mesh:
            bpy.data.objects.remove(obj, do_unlink=True)
    mesh.matrix_world = Matrix.Identity(4)
    armature = bpy.data.armatures.new("Rochelle animation skeleton")
    rig = bpy.data.objects.new("Rochelle animation skeleton", armature)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    edit = []
    rotation = Matrix.Rotation(radians(-90), 4, "Z")
    for bone in bones:
        new = armature.edit_bones.new(bone.name)
        new.head = (0, 0, 0)
        new.tail = (0, 2, 0)
        new.matrix = bone.world @ rotation
        if bone.parent >= 0:
            new.parent = edit[bone.parent]
        edit.append(new)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.vertex_groups.clear()
    groups = [mesh.vertex_groups.new(name=bone.name) for bone in bones]
    for i, weights in enumerate(links):
        for bone, weight in weights:
            groups[bone].add([i], weight, "REPLACE")
    modifier = mesh.modifiers.new("Rochelle skinning", "ARMATURE")
    modifier.object = rig
    mesh.parent = rig
    return rig


def main():
    enable_mmd()
    bpy.ops.wm.open_mainfile(filepath=str(WORK / "claude-import.blend"))
    rig = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    mesh = next(obj for obj in rig.children if obj.type == "MESH")
    if len(mesh.data.materials) != len(MATERIALS):
        raise ValueError("The Claude source materials have changed")
    if mesh.data.shape_keys:
        mesh.shape_key_clear()
    for mod in list(mesh.modifiers):
        mesh.modifiers.remove(mod)
    bpy.context.view_layer.objects.active = mesh
    modifier = mesh.modifiers.new("Reduce runtime triangles", "DECIMATE")
    modifier.ratio = 0.66
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bones = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    fit = Fit(rig, bones)
    group_map = [fit.mapped_group(rig.pose.bones.get(group.name)) for group in mesh.vertex_groups]
    positions, links = zip(*(
        fit.vertex(mesh.matrix_world @ vertex.co, vertex.groups, group_map)
        for vertex in mesh.data.vertices
    ), strict=True)
    minimum = min(point.z for point in positions)
    for vertex, point in zip(mesh.data.vertices, positions, strict=True):
        if minimum < 0 and point.z < 2.0:
            point.z = (point.z - minimum) * 2.0 / (2.0 - minimum)
        vertex.co = point
    mesh.data.update()
    COMPILE.mkdir(exist_ok=True)
    parts = write_smd_parts(mesh.data, bones, links)
    rig_mesh(mesh, bones, links)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "claude-rochelle-body.blend"))
    stats = {
        "vertices": len(mesh.data.vertices),
        "triangles": len(mesh.data.loop_triangles),
        "bones": len(bones),
        "parts": parts,
        "height_source_units": round(max(point.z for point in positions), 2),
    }
    (COMPILE / "body-build.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
