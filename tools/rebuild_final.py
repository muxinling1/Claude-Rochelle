"""Verify or rebuild the approved Claude release using only archived inputs."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vpk import entries, pack_v1


PROJECT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT / "release"
ARCHIVE = PROJECT / "final"
MODELS = (
    ("body", "claude_proportion.qc", "survivors/survivor_producer", (".mdl", ".dx90.vtx", ".vvd", ".phy")),
    ("arms", "v_arms_producer_new.qc", "weapons/arms/v_arms_producer_new", (".mdl", ".dx90.vtx", ".vvd")),
)
MODEL_FILES = {f"models/{model}{suffix}" for _, _, model, suffixes in MODELS for suffix in suffixes}


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify_files(files):
    for name, checksum in files.items():
        path = PROJECT / name
        if not path.is_file() or sha256(path) != checksum:
            raise ValueError(f"Archive checksum mismatch: {path}")


def verify_vpk(path, manifest, *, approved=False):
    actual = {}
    headers = {}
    for name, crc, preload, archive, offset, size in entries(path):
        with archive.open("rb") as stream:
            stream.seek(offset)
            payload = preload + stream.read(size)
        if name in actual or len(payload) != len(preload) + size or zlib.crc32(payload) != crc:
            raise ValueError(f"Invalid VPK entry: {name}")
        actual[name] = f"{crc:08x}"
        if name in MODEL_FILES:
            headers[name] = payload[:20]

    expected = manifest["vpk_entry_crc32"]
    if set(actual) != set(expected):
        raise ValueError(f"Unexpected VPK entries: {sorted(actual.keys() ^ expected.keys())}")
    for name, crc in actual.items():
        if (approved or name not in MODEL_FILES) and crc != expected[name]:
            raise ValueError(f"Unexpected VPK CRC: {name}")

    checksum_offsets = {".mdl": 8, ".dx90.vtx": 16, ".vvd": 8, ".phy": 12}
    for _, _, model, suffixes in MODELS:
        base = "models/" + model
        signature, version, checksum = struct.unpack_from("<4sII", headers[base + ".mdl"])
        if (signature, version) != (b"IDST", 49):
            raise ValueError(f"Invalid Source model: {base}")
        for suffix in suffixes:
            value, = struct.unpack_from("<I", headers[base + suffix], checksum_offsets[suffix])
            if value != checksum:
                raise ValueError(f"Model companion checksum mismatch: {base}{suffix}")
    return len(actual)


def rebuild(manifest, game, output):
    if output.exists():
        raise FileExistsError(output)
    from compile_body import remove_compiler_provenance, valve_compile

    with TemporaryDirectory(prefix="ClaudeFinal-") as directory:
        temporary = Path(directory)
        staging = temporary / "package"
        shutil.copytree(ARCHIVE / "source/package", staging)
        shutil.copytree(CONFIG / "addon", staging, dirs_exist_ok=True)
        for group, qc, model, companions in MODELS:
            source = temporary / group
            shutil.copytree(ARCHIVE / "source" / group, source)
            shutil.copytree(CONFIG / "compiler" / group, source, dirs_exist_ok=True)
            try:
                valve_compile(source / qc, game, model=model, companions=companions,
                              source_dir=source, staging_dir=staging)
            except subprocess.CalledProcessError as error:
                log = source / "compile.log"
                if log.exists():
                    error.add_note(log.read_text(encoding="utf-8"))
                raise
            remove_compiler_provenance(staging / "models" / f"{model}.mdl")

        paths = [path.relative_to(staging).as_posix() for path in staging.rglob("*") if path.is_file()]
        staged_vpk = temporary / "rebuilt.vpk"
        pack_v1(staging, paths, staged_vpk)
        count = verify_vpk(staged_vpk, manifest)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as destination, staged_vpk.open("rb") as source:
            shutil.copyfileobj(source, destination)
    print(f"Rebuilt {count} entries: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, help="Left 4 Dead 2 directory with Authoring Tools")
    parser.add_argument("--output", type=Path, help="New VPK path for the optional rebuild")
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(arguments)
    if (args.game is None) != (args.output is None):
        parser.error("Specify --game and --output together.")

    manifest = json.loads((CONFIG / "manifest.json").read_text(encoding="utf-8"))
    verify_files(manifest["build_inputs_sha256"])
    if args.output is None:
        verify_files(manifest["deliverables_sha256"])
        path = PROJECT / manifest["approved_vpk"]
        count = verify_vpk(path, manifest, approved=True)
        print(f"Verified approved VPK, Blender project and archived inputs ({count} VPK entries).")
    else:
        rebuild(manifest, args.game.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
