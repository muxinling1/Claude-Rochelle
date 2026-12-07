"""Keep both layers of Claude's left ruffle attached to the forearm."""

from collections import defaultdict
import json
from pathlib import Path
import shutil
import struct
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_cuff import HAND, HERE, JACKET, PROJECT, VALVE, components, read_smd_bones, read_triangles
sys.path.insert(0, str(HAND))
from build_hands import GAME, compile_body, package_prototype
from inspect_hands import ANIMATIONS, REFERENCE, REFERENCE_POSES, local_pose, source_pose
sys.path.insert(0, str(PROJECT / "work" / "neck-adjustment"))
from build_neck import tilt_neck
from inspect_hands import authored_translations

COMPILE = HERE / "compile"
ADDON = HERE / "addon"


def links(fields):
    return {int(fields[i]): float(fields[i + 1]) for i in range(10, len(fields), 2)}


def locate_layers(triangles, bones):
    index = {bone.name: i for i, bone in enumerate(bones)}
    forearm = index[VALVE + "L_Forearm"]
    hand = index[VALVE + "L_Hand"]
    thumb = {index[VALVE + "L_Finger0"], index[VALVE + "L_Finger01"]}
    wrist = bones[hand].world.translation
    axis = (wrist - bones[forearm].world.translation).normalized()
    islands = components(triangles)
    corners = defaultdict(dict)
    for _, triangle in triangles:
        for fields in triangle:
            point = tuple(map(float, fields[1:4]))
            corners[islands[point]][point] = fields

    layers = []
    for island in corners.values():
        projections = [axis.dot(Vector(point) - wrist) for point in island]
        radius = min((Vector(point) - wrist).length for point in island)
        if min(projections) >= -2 and max(projections) <= 2.5 and radius < 2:
            if any(set(links(fields)) & thumb for fields in island.values()):
                layers.append(island)
    if sorted(map(len, layers)) != [402, 409]:
        raise ValueError("The expected two left cuff layers were not identified")
    return {point for layer in layers for point in layer}, forearm


def check_deformation(bones, vertices, forearm):
    native = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    fingers = authored_translations(native)
    neck = tilt_neck(bones)
    results = {}
    for label, sequence in REFERENCE_POSES.items():
        pose = source_pose(ANIMATIONS / f"{sequence}.smd", 0)
        matrices = []
        for i, bone in enumerate(bones):
            local = local_pose(pose, native, i)
            if bone.name in pose:
                local.translation += neck.get(i, bone.local.translation) - fingers.get(i, native[i].local.translation)
            else:
                local = bone.local.copy()
            matrices.append(local if bone.parent < 0 else matrices[bone.parent] @ local)
        transforms = [world @ bone.world.inverted() for bone, world in zip(bones, matrices, strict=True)]
        old_ratios, new_ratios = [], []
        for tri in vertices:
            points = [Vector(tuple(map(float, fields[1:4]))) for fields in tri]
            before = [
                sum(((transforms[id] @ point) * weight for id, weight in links(fields).items()), Vector())
                for point, fields in zip(points, tri, strict=True)
            ]
            after = [transforms[forearm] @ point for point in points]
            for a, b in ((0, 1), (1, 2), (2, 0)):
                original = (points[a] - points[b]).length
                if original >= 0.025:
                    old_ratios.append(abs((before[a] - before[b]).length / original - 1))
                    new_ratios.append(abs((after[a] - after[b]).length / original - 1))
        if max(new_ratios) > 0.001:
            raise ValueError(f"The revised cuff is not rigid in {label}")
        results[label] = {
            "previous_max_edge_error_pct": round(max(old_ratios) * 100, 2),
            "revised_max_edge_error_pct": round(max(new_ratios) * 100, 3),
        }
    return results


def main():
    shutil.copytree(HAND / "compile", COMPILE, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("*.log"))
    bones = read_smd_bones(JACKET)
    header, triangles = read_triangles(JACKET)
    points, forearm = locate_layers(triangles, bones)
    revised_triangles = []
    rows = []
    for material, corners in triangles:
        rows.append(material)
        targets = [tuple(map(float, fields[1:4])) in points for fields in corners]
        if any(targets):
            if not all(targets):
                raise ValueError("The cuff selection split a triangle")
            revised_triangles.append(corners)
        for fields, selected in zip(corners, targets, strict=True):
            original = fields[1:9]
            if selected:
                fields = [str(forearm), *original, "1", str(forearm), "1.000000"]
            if fields[1:9] != original:
                raise ValueError("The cuff adjustment changed vertex geometry")
            rows.append(" ".join(fields))
    report = check_deformation(bones, revised_triangles, forearm)
    (COMPILE / JACKET.name).write_text(header + "\n".join([*rows, "end", ""]), encoding="ascii")
    compile_body.COMPILE = COMPILE
    compile_body.STAGING = ADDON
    compile_body.valve_compile(COMPILE / "claude_proportion.qc", GAME)
    model = ADDON / "models" / "survivors" / "survivor_producer"
    checksum, = struct.unpack_from("<I", model.with_suffix(".mdl").read_bytes(), 8)
    physics = bytearray((HAND / "addon" / model.relative_to(ADDON).with_suffix(".phy")).read_bytes())
    struct.pack_into("<I", physics, 12, checksum)
    model.with_suffix(".phy").write_bytes(physics)
    package_prototype.HERE = HERE
    package_prototype.main()
    (HERE / "cuff-checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Reweighted {len(points)} vertices across {len(revised_triangles)} left-cuff triangles")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
