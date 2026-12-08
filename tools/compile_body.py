"""Compile the fitted third-person mesh against Rochelle's animation interface."""

import argparse
from pathlib import Path
import json
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_materials import MAT_DIR, STAGING
from fit_claude import COMPILE, REFERENCE, WORK


def remove_compiler_provenance(model):
    data = bytearray(model.read_bytes())
    keyvalue_header = 312  # studiohdr_t fields keyvalueindex and keyvaluesize, v49
    start, length = struct.unpack_from("<II", data, keyvalue_header)
    if length and data[start : start + length].startswith(b"mdlkeyvalue\n{\nqc_path {"):
        # The embedded source path is build metadata, and the trailing literal
        # escape emitted by this compiler is rejected by L4D2's KeyValues reader.
        data[start : start + length] = bytes(length)
        struct.pack_into("<II", data, keyvalue_header, 0, 0)
        model.write_bytes(data)


def valve_compile(
    qc, game, *, model="survivors/survivor_producer",
    companions=(".mdl", ".dx90.vtx", ".vvd", ".phy"), source_dir=None, staging_dir=None,
):
    source_dir = COMPILE if source_dir is None else source_dir
    staging_dir = STAGING if staging_dir is None else staging_dir
    compiler = game / "bin" / "studiomdl.exe"
    if not compiler.is_file():
        raise FileNotFoundError(f"Install L4D2 Authoring Tools to use {compiler}")
    with TemporaryDirectory(prefix="ClaudeRochelle-") as directory:
        sandbox = Path(directory)
        source = sandbox / "src"
        source.mkdir()
        for entry in source_dir.iterdir():
            if entry.is_dir():
                shutil.copytree(entry, source / entry.name)
            elif entry.suffix in {".qc", ".smd", ".vrd"}:
                shutil.copyfile(entry, source / entry.name)
        game_content = sandbox / "game"
        game_content.mkdir()
        gameinfo = (
            '"GameInfo" {\n "game" "Claude Rochelle compile"\n "FileSystem" {\n'
            ' "SteamAppId" "550"\n "ToolsAppId" "563"\n "SearchPaths" {\n'
            ' "Game" "|gameinfo_path|."\n'
            f' "Game" "{(game / "left4dead2").as_posix()}"\n'
            ' }\n }\n}\n'
        )
        (game_content / "gameinfo.txt").write_text(gameinfo, encoding="utf-8")
        result = subprocess.run(
            [str(compiler), "-nop4", "-game", str(game_content), qc.name],
            cwd=source,
            capture_output=True,
            text=True,
            errors="replace",
        )
        log = result.stdout + result.stderr
        (source_dir / "compile.log").write_text(log, encoding="utf-8")
        result.check_returncode()
        out = staging_dir / "models"
        (out / model).parent.mkdir(parents=True, exist_ok=True)
        for extension in companions:
            name = f"{model}{extension}"
            shutil.copyfile(game_content / "models" / name, out / name)


def sourceio_compile(qc):
    sys.path.insert(0, str(WORK / "dependencies" / "sourceio"))
    from SourceIO.blender_bindings.source1.model_export.compiler import (
        CompilationError, compile_builtin,
    )

    log_file = COMPILE / "compile.log"
    try:
        log = compile_builtin(qc, STAGING)
    except CompilationError as error:
        log_file.write_text(error.log, encoding="utf-8")
        raise
    log_file.write_text(log, encoding="utf-8")


def compile_qc(game=None):
    original = (REFERENCE / "survivor_producer.qc").read_text(encoding="ascii")
    parts = json.loads((COMPILE / "body-build.json").read_text())["parts"]
    head = [
        '$modelname "survivors/survivor_producer.mdl"',
        *(f'$body "{Path(part).stem}" "{part}"' for part in parts),
        f'$cdmaterials "{MAT_DIR}/"',
    ]
    single_line = {
        "$surfaceprop", "$contents", "$illumposition", "$eyeposition", "$ambientboost",
        "$mostlyopaque", "$attachment", "$cbox", "$bbox", "$skipboneinbbox", "$hboxset",
        "$hbox", "$definebone", "$bonemerge", "$proceduralbones",
    }
    used_attachments = set()
    for line in original.splitlines():
        if not line or line.split()[0] not in single_line:
            continue
        if line.startswith("$attachment"):
            name = line.split('"', 2)[1]
            if name in used_attachments:
                continue
            used_attachments.add(name)
        head.append(line)
    # These inputs supply the pose parameters, IK, animation includes and ragdoll setup.
    _, _, gameplay = original.partition('$poseparameter "body_pitch"')
    if not gameplay:
        raise ValueError("The local reference QC lacks Rochelle's gameplay definitions")
    gameplay = '$poseparameter "body_pitch"' + gameplay.replace("\\", "/")
    for filename in ("survivor_producer_physics.smd", "survivor_producer.vrd"):
        shutil.copyfile(REFERENCE / filename, COMPILE / filename)
    shutil.copytree(
        REFERENCE / "survivor_producer_anims",
        COMPILE / "survivor_producer_anims",
        dirs_exist_ok=True,
    )
    qc = COMPILE / "claude_rochelle.qc"
    qc.write_text("\n".join(head) + "\n" + gameplay, encoding="ascii")

    if game:
        valve_compile(qc, game)
    else:
        sourceio_compile(qc)
    model = STAGING / "models" / "survivors" / "survivor_producer.mdl"
    signature, version, checksum = struct.unpack_from("<4sII", model.read_bytes())
    if signature != b"IDST" or version != 49:
        raise ValueError("The compiler returned a model incompatible with Rochelle's game branch")
    remove_compiler_provenance(model)
    for extension, offset in ((".vvd", 8), (".dx90.vtx", 16), (".phy", 12)):
        companion = model.with_suffix(extension)
        value, = struct.unpack_from("<I", companion.read_bytes(), offset)
        if value != checksum:
            raise ValueError(f"Checksum mismatch in {companion.name}")
    print(f"Compiled studio model v{version}, checksum {checksum:08x}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--valve-game", type=Path, help="L4D2 installation with official Authoring Tools")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    compile_qc(args.valve_game)
