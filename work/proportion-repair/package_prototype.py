from pathlib import Path
import shutil
import struct
import sys

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

from vpk import pack_v1


def main():
    stage = HERE / "addon"
    old_addon = PROJECT / "work" / "addon"
    folder = Path("materials/models/claude_rochelle")
    shutil.copytree(old_addon / folder, stage / folder, dirs_exist_ok=True)
    for material in (stage / folder).glob("*.vmt"):
        text = material.read_text(encoding="ascii")
        # The unreduced PMX exceeds the triangle budget for survivor decals.
        material.write_text(text.replace("{\n", '{\n    "$nodecal" "1"\n', 1), encoding="ascii")
    for name in ("addoninfo.txt", "credits.txt"):
        shutil.copyfile(old_addon / name, stage / name)
    addon_info = stage / "addoninfo.txt"
    addon_info.write_text(
        addon_info.read_text(encoding="ascii")
        .replace("Third-person playtest", "Proportion repair preview")
        .replace('"0.1"', '"0.2"'),
        encoding="ascii",
    )
    body = stage / "models" / "survivors" / "survivor_producer.mdl"
    signature, version, checksum = struct.unpack_from("<4sII", body.read_bytes())
    if (signature, version) != (b"IDST", 49):
        raise ValueError("Unexpected L4D2 model format")
    for extension, offset in ((".dx90.vtx", 16), (".vvd", 8), (".phy", 12)):
        if struct.unpack_from("<I", body.with_suffix(extension).read_bytes(), offset)[0] != checksum:
            raise ValueError(f"Companion model checksum mismatch: {extension}")
    lod0_vertices, = struct.unpack_from("<I", body.with_suffix(".vvd").read_bytes(), 16)
    if lod0_vertices > 65535:
        raise ValueError(f"LOD0 has {lod0_vertices} vertices and exceeds the validated index range")
    paths = [str(p.relative_to(stage).as_posix()) for p in stage.rglob("*") if p.is_file()]
    output = HERE / "Claude_Rochelle_proportion_preview.vpk"
    pack_v1(stage, paths, output)
    print(output, len(paths))


if __name__ == "__main__":
    main()
