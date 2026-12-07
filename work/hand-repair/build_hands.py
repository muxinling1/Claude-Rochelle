"""Keep Claude's finger lengths when applying Rochelle's weapon animations."""

import json
from pathlib import Path
import shutil
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_hands import (
    ANIMATIONS, HERE, PROJECT, REFERENCE, REFERENCE_POSES, RESTORE, authored_translations,
    local_pose, read_smd_bones, source_pose,
)

BASE = PROJECT / "work" / "proportion-repair"
sys.path.insert(0, str(BASE))
import compile_body
import package_prototype

SOURCE = HERE / "compile"
GAME = Path(r"D:\steam\steamapps\common\Left 4 Dead 2")
STAGING = HERE / "addon"


def adjust_reference(path, positions):
    lines = path.read_text(encoding="ascii").splitlines()
    edits = set()
    for row in range(lines.index("time 1") + 1, len(lines) - 1):
        index, *fields = lines[row].split()
        i = int(index)
        if i in positions:
            translation = " ".join(f"{v:.7f}" for v in positions[i])
            lines[row] = f"{index} {translation} " + " ".join(fields[3:])
            edits.add(i)
    if edits != positions.keys():
        raise ValueError("Finger reference must cover all 30 ValveBiped finger joints")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def verify_weapon_poses(native, custom, corrected):
    results = {}
    for weapon, name in REFERENCE_POSES.items():
        path = ANIMATIONS / f"{name}.smd"
        frames = [i for i, line in enumerate(path.read_text().splitlines()) if line.strip().startswith("time ")]
        largest_old, largest_new = 0, 0
        for frame in sorted({0, len(frames) // 2, len(frames) - 1}):
            pose = source_pose(path, frame)
            for i, reference in corrected.items():
                baseline = custom[i].local.translation
                local = local_pose(pose, native, i).translation
                old_offset = local - native[i].local.translation
                new_offset = local - reference
                largest_old = max(largest_old, abs((baseline + old_offset).length / baseline.length - 1))
                largest_new = max(largest_new, abs((baseline + new_offset).length / baseline.length - 1))
        if largest_new > 0.02:
            raise ValueError(f"{weapon} sampled finger lengths diverge by {largest_new:.1%}")
        results[weapon] = {
            "sampled_frames": len({0, len(frames) // 2, len(frames) - 1}),
            "old_max_length_error_percent": round(largest_old * 100, 3),
            "new_max_length_error_percent": round(largest_new * 100, 3),
        }
    return results


def verify_assets():
    model = Path("models/survivors/survivor_producer")
    data = (STAGING / model.with_suffix(".mdl")).read_bytes()
    signature, version, checksum = struct.unpack_from("<4sII", data)
    if (signature, version) != (b"IDST", 49):
        raise ValueError("Unexpected compiled MDL format")
    for suffix, offset in ((".vvd", 8), (".dx90.vtx", 16), (".phy", 12)):
        previous = (RESTORE / "addon" / model.with_suffix(suffix)).read_bytes()
        target = STAGING / model.with_suffix(suffix)
        new = target.read_bytes()
        if suffix == ".phy":
            # Keep the approved physics geometry and update its model checksum.
            new = previous[:offset] + struct.pack("<I", checksum) + previous[offset + 4:]
            target.write_bytes(new)
        if (new[:offset], new[offset + 4:]) != (previous[:offset], previous[offset + 4:]):
            raise ValueError(f"Unexpected geometry change in {suffix}")


def main():
    SOURCE.mkdir(exist_ok=True)
    for entry in (RESTORE / "compile").iterdir():
        if entry.is_dir():
            shutil.copytree(entry, SOURCE / entry.name, dirs_exist_ok=True)
        elif entry.suffix in (".smd", ".qc", ".vrd"):
            shutil.copyfile(entry, SOURCE / entry.name)
    native = read_smd_bones(REFERENCE / "producer_model_merged.smd")
    custom = read_smd_bones(SOURCE / "claude_face.smd")
    positions = authored_translations(native)
    if len(positions) != 30:
        raise ValueError(f"Expected 30 phalanges, found {len(positions)}")
    results = verify_weapon_poses(native, custom, positions)
    adjust_reference(SOURCE / "claude_proportion.smd", positions)
    compile_body.COMPILE = SOURCE
    compile_body.STAGING = STAGING
    compile_body.valve_compile(SOURCE / "claude_proportion.qc", GAME)
    verify_assets()
    package_prototype.HERE = HERE
    package_prototype.main()
    (HERE / "finger-length-checks.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
