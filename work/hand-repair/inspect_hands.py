"""Compare finger local translations and curl axes across Rochelle's weapon poses."""

from pathlib import Path
import re
from statistics import median
import sys

from mathutils import Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "tools"))
from fit_claude import REFERENCE, VALVE, read_smd_bones
from preview_body import source_pose


REFERENCE_POSES = {
    "pistol": "a_NamVet_AimMatrix_Pistol_Standing_neutral",
    "rifle": "Idle_Standing_Rifle",
    "shotgun": "a_NamVet_AimMatrix_Shotgun_Standing_neutral",
    "axe": "a_coach_AimMatrix_axe_Standing_neutral",
    "guitar": "Idle_Standing_guitar",
}
RESTORE = PROJECT / "work" / "neck-adjustment"
ANIMATIONS = PROJECT / "work" / "reference-animations" / "anim_producer_anims"
FINGER = re.compile(r"ValveBiped\.Bip01_[LR]_Finger[0-4][12]?$")


def local_pose(pose, bones, i):
    b = bones[i]
    if b.name not in pose:
        return b.local.copy()
    return pose[bones[b.parent].name].inverted() @ pose[b.name] if b.parent >= 0 else pose[b.name].copy()


def angle(q):
    return min(q.angle, 6.283185307 - q.angle) * 57.295779513


def authored_translations(bones):
    frames = [
        source_pose(ANIMATIONS / (name + ".smd"), 0) for name in REFERENCE_POSES.values()
    ]
    rows = {}
    for i, bone in enumerate(bones):
        if FINGER.fullmatch(bone.name):
            samples = [local_pose(pose, bones, i).translation for pose in frames]
            rows[i] = Vector(median(point[axis] for point in samples) for axis in range(3))
    return rows


def main():
    native = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    custom = read_smd_bones(RESTORE / "compile" / "claude_face.smd")
    animated = authored_translations(native)
    for label, name in REFERENCE_POSES.items():
        pose = source_pose(ANIMATIONS / f"{name}.smd", 0)
        print(label)
        items = []
        for i, (ref, own) in enumerate(zip(native, custom, strict=True)):
            if not FINGER.fullmatch(ref.name):
                continue
            local = local_pose(pose, native, i)
            diff = local.translation - ref.local.translation
            length = own.local.translation.length
            ratio = (own.local.translation + diff).length / length
            old_turn = local.to_quaternion().rotation_difference(own.local.to_quaternion())
            source_turn = ref.local.to_quaternion().rotation_difference(local.to_quaternion())
            corrected = (own.local.translation + local.translation - animated[i]).length / length
            items.append((abs(ratio - 1), ref.name.removeprefix(VALVE), round(ratio, 2), round(corrected, 3),
                          round(angle(old_turn)), round(angle(source_turn))))
        print("length errors, rotation vs custom bind and vs Valve bind")
        print(sorted(items, reverse=True)[:8])


if __name__ == "__main__":
    main()
