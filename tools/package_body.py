"""Build the third-person-only VPK for the first playtest."""

from pathlib import Path
import hashlib

from vpk import entries, pack_v1


PROJECT = Path(__file__).resolve().parents[1]
STAGING = PROJECT / "work" / "addon"
MODEL = "models/survivors/survivor_producer"
MATERIALS = "materials/models/claude_rochelle"


def main():
    (STAGING / "addoninfo.txt").write_text(
        '"AddonInfo"\n{\n'
        '    "addonTitle" "Claude replaces Rochelle (Third-person playtest)"\n'
        '    "addonVersion" "0.1"\n'
        '    "addonSteamAppID" "550"\n'
        '    "addonAuthor" "ZipZipPipe, SheepyLord and contributors"\n'
        '    "addonDescription" "Third-person Claude model for Rochelle. For non-commercial use."\n'
        '    "addonContent_Survivor" "1"\n'
        '}\n', encoding="ascii",
    )
    (STAGING / "credits.txt").write_text(
        (PROJECT / "CREDITS.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    assets = ["addoninfo.txt", "credits.txt"]
    assets.extend(f"{MODEL}{ext}" for ext in (".mdl", ".vvd", ".dx90.vtx", ".phy"))
    assets.extend(path.relative_to(STAGING).as_posix() for path in (STAGING / MATERIALS).glob("*.vmt"))
    assets.extend(path.relative_to(STAGING).as_posix() for path in (STAGING / MATERIALS).glob("*.vtf"))
    if len(assets) != 32:
        raise ValueError(f"Expected 32 playtest files, found {len(assets)}")
    output = PROJECT / "dist" / "Claude_Rochelle_body_playtest.vpk"
    pack_v1(STAGING, assets, output)
    observed = {name for name, *_ in entries(output)}
    if observed != set(assets):
        raise ValueError(f"Unexpected VPK listing: {observed.symmetric_difference(assets)}")
    print(f"{output} ({len(observed)} files)")
    with output.open("rb") as file:
        print("SHA-256", hashlib.file_digest(file, "sha256").hexdigest())


if __name__ == "__main__":
    main()
