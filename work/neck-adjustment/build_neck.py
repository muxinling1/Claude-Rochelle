"""Build a neck-only posture tweak using the previous proportion build as input."""

import json
from math import atan2, degrees, radians
from pathlib import Path
import shutil
import struct
import sys

from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BASE = PROJECT / "work" / "proportion-repair"
sys.path[:0] = [str(PROJECT / "tools"), str(BASE)]

import compile_body
import fit_claude
import package_prototype
from preview_body import source_pose


V = fit_claude.VALVE
SOURCE = HERE / "compile"
PARTS = {V + "Neck1": 6.0, V + "Head1": 8.0}
GAME = Path(r"D:\steam\steamapps\common\Left 4 Dead 2")


def tilt_neck(bones):
    result = {}
    for i, bone in enumerate(bones):
        if bone.name not in PARTS:
            continue
        parent = bones[bone.parent].world.to_3x3()
        tilt = Matrix.Rotation(radians(-PARTS[bone.name]), 3, "X")
        result[i] = parent.inverted() @ tilt @ parent @ bone.local.translation
    return result


def adjust_sequence(path, positions):
    lines = path.read_text(encoding="ascii").splitlines()
    start = lines.index("time 0") + 1
    end = lines.index("time 1")
    edited = set()
    for i in range(start, end):
        index, *fields = lines[i].split()
        bone = int(index)
        if bone in positions:
            translation = " ".join(f"{v:.7f}" for v in positions[bone])
            lines[i] = f"{index} {translation} " + " ".join(fields[3:])
            edited.add(bone)
    if edited != positions.keys():
        raise ValueError("Expected to adjust both cervical translations in the proportion frame")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def compare_poses(model, adjusted):
    native = fit_claude.read_smd_bones(fit_claude.REFERENCE / "producer_model_merged.smd")
    indexes = {b.name: i for i, b in enumerate(model)}
    root = PROJECT / "work" / "reference-animations" / "anim_producer_anims"

    def evaluate(pose, correction):
        matrices = []
        for i, (original, fitted) in enumerate(zip(native, model, strict=True)):
            if fitted.name not in pose:
                local = fitted.local.copy()
            else:
                parent = model[fitted.parent].name if fitted.parent >= 0 else None
                if parent is None:
                    local = pose[fitted.name].copy()
                else:
                    local = pose[parent].inverted() @ pose[fitted.name]
                local.translation += correction.get(i, fitted.local.translation) - original.local.translation
            if fitted.parent >= 0:
                local = matrices[fitted.parent] @ local
            matrices.append(local)
        return matrices

    pelvis = indexes[V + "Pelvis"]
    neck = indexes[V + "Neck1"]
    head = indexes[V + "Head1"]
    chest = indexes[V + "Spine4"]
    results = {}
    for label in ("Idle_Standing_Align", "Idle_Standing_Rifle", "Idle_Crouching_Rifle",
                  "a_CalmRunZero_Rifle", "Idle_Incap_Pistol"):
        pose = source_pose(root / f"{label}.smd", 0)
        unchanged = evaluate(pose, {})
        revised = evaluate(pose, adjusted)
        forward = (unchanged[pelvis].to_3x3() @ native[pelvis].world.to_3x3().inverted()
                   @ Vector((0, -1, 0)))
        forward.z = 0
        forward.normalize()
        old_axis = unchanged[head].translation - unchanged[neck].translation
        new_axis = revised[head].translation - revised[neck].translation
        head_shift = revised[head].translation - unchanged[head].translation
        chest_shift = revised[chest].translation - unchanged[chest].translation
        if chest_shift.length > 1e-6 or abs(new_axis.length - old_axis.length) > 1e-4:
            raise ValueError(f"The tweak changed chest location or shortened the neck in {label}")
        if head_shift.dot(forward) >= 0:
            raise ValueError(f"The head moved forward in {label}")
        results[label] = {
            "neck_forward_before_deg": round(degrees(atan2(old_axis.dot(forward), old_axis.z)), 2),
            "neck_forward_after_deg": round(degrees(atan2(new_axis.dot(forward), new_axis.z)), 2),
            "head_rearward_mm": round(-25.4 * head_shift.dot(forward), 2),
        }
    return results


def verify_geometry():
    path = Path("models/survivors/survivor_producer")
    for suffix, offset in ((".vvd", 8), (".dx90.vtx", 16)):
        ref = (BASE / "addon" / path.with_suffix(suffix)).read_bytes()
        candidate = (HERE / "addon" / path.with_suffix(suffix)).read_bytes()
        if ref[:offset] + ref[offset + 4:] != candidate[:offset] + candidate[offset + 4:]:
            raise ValueError(f"{suffix} contains changes beyond the model checksum")
    mdl = (HERE / "addon" / path.with_suffix(".mdl")).read_bytes()
    if struct.unpack_from("<4sI", mdl) != (b"IDST", 49):
        raise ValueError("Unexpected compiled MDL format")
    # The bind skeleton is unchanged. Keep the previous ragdoll hulls byte for byte.
    physics = bytearray((BASE / "addon" / path.with_suffix(".phy")).read_bytes())
    checksum, = struct.unpack_from("<I", mdl, 8)
    struct.pack_into("<I", physics, 12, checksum)
    (HERE / "addon" / path.with_suffix(".phy")).write_bytes(physics)


def main():
    SOURCE.mkdir(exist_ok=True)
    for entry in (BASE / "compile").iterdir():
        if entry.is_dir():
            shutil.copytree(entry, SOURCE / entry.name, dirs_exist_ok=True)
        elif entry.suffix in (".smd", ".qc", ".vrd"):
            shutil.copyfile(entry, SOURCE / entry.name)
    bones = fit_claude.read_smd_bones(SOURCE / "claude_face.smd")
    correction = tilt_neck(bones)
    results = compare_poses(bones, correction)
    adjust_sequence(SOURCE / "claude_proportion.smd", correction)
    compile_body.COMPILE = SOURCE
    compile_body.STAGING = HERE / "addon"
    compile_body.valve_compile(SOURCE / "claude_proportion.qc", GAME)
    verify_geometry()
    package_prototype.HERE = HERE
    package_prototype.main()
    (HERE / "neck-pose-comparison.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
