"""Inspect or extract selected Source VPK entries and check their CRCs."""

import argparse
from collections import defaultdict
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
import struct
from shutil import copyfileobj
import zlib


def entries(index):
    with index.open("rb") as stream:
        signature, version, tree_size = struct.unpack("<III", stream.read(12))
        if signature != 0x55AA1234 or version not in (1, 2):
            raise ValueError(f"Unsupported VPK: {index}")
        header_size = 12 if version == 1 else 28
        stream.seek(header_size)
        tree = stream.read(tree_size)

    cursor = 0

    def read_string():
        nonlocal cursor
        end = tree.index(0, cursor)
        value = tree[cursor:end].decode("utf-8")
        cursor = end + 1
        return value

    while extension := read_string():
        while directory := read_string():
            while stem := read_string():
                crc, preload_count, archive, offset, size, end = struct.unpack_from(
                    "<IHHIIH", tree, cursor
                )
                if end != 0xFFFF:
                    raise ValueError("Invalid VPK file entry")
                cursor += 18
                preload = tree[cursor : cursor + preload_count]
                cursor += preload_count
                filename = stem if extension == " " else f"{stem}.{extension}"
                name = filename if directory == " " else f"{directory}/{filename}"
                if archive == 0x7FFF:
                    data_path = index
                    offset += header_size + tree_size
                else:
                    base = index.stem.removesuffix("_dir")
                    data_path = index.with_name(f"{base}_{archive:03}.vpk")
                yield name, crc, preload, data_path, offset, size


def pack_v1(root, paths, destination):
    folders = defaultdict(lambda: defaultdict(list))
    for rel in sorted(paths):
        path = PurePosixPath(rel)
        directory = " " if path.parent == PurePosixPath(".") else path.parent.as_posix()
        folders[path.suffix[1:] or " "][directory].append(path)

    tree = bytearray()
    sources = []
    offset = 0

    def emit(value):
        tree.extend(value.encode("utf-8") + b"\0")

    for extension, subdirs in sorted(folders.items()):
        emit(extension)
        for directory, items in sorted(subdirs.items()):
            emit(directory)
            for path in items:
                emit(path.stem)
                source = root.joinpath(*path.parts)
                with source.open("rb") as file:
                    crc, size = zlib.crc32(file.read()), file.tell()
                tree.extend(struct.pack("<IHHIIH", crc, 0, 0x7FFF, offset, size, 0xFFFF))
                offset += size
                sources.append(source)
            emit("")
        emit("")
    emit("")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    with temporary.open("wb") as out:
        out.write(struct.pack("<III", 0x55AA1234, 1, len(tree)))
        out.write(tree)
        for source in sources:
            with source.open("rb") as file:
                copyfileobj(file, out)
    temporary.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("patterns", nargs="+")
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()

    matched = 0
    for name, crc, preload, data_path, offset, size in entries(args.index):
        if not any(fnmatchcase(name, pattern) for pattern in args.patterns):
            continue
        matched += 1
        if args.verify or args.extract:
            data = preload
            if size:
                with data_path.open("rb") as stream:
                    stream.seek(offset)
                    data += stream.read(size)
            if len(data) != len(preload) + size or zlib.crc32(data) != crc:
                raise ValueError(f"VPK data failed CRC or size check: {name}")
            if args.extract:
                parts = PurePosixPath(name).parts
                if any(part in ("/", "..") or ":" in part or "\\" in part for part in parts):
                    raise ValueError(f"Unsafe VPK path: {name}")
                output = args.extract.joinpath(*parts)
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(data)
        print(name)
    if not matched:
        parser.exit(1, "No VPK files matched.\n")


if __name__ == "__main__":
    main()
