"""Add test-only skinning attachments so Source evaluates the finger bones server-side."""

from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_hands import GAME, HERE, RESTORE, SOURCE, compile_body, package_prototype


def main():
    for label, reference in (("before", RESTORE / "compile"), ("after", SOURCE)):
        work = HERE / f"probe-{label}"
        build = work / "compile"
        shutil.copytree(reference, build, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.log"))
        qc = build / "claude_proportion.qc"
        additions = [
            f'$attachment "qa_{side}_little_{part}" "ValveBiped.Bip01_{side}_Finger{finger}" 0 0 0'
            for side in "LR" for part, finger in (("base", "4"), ("mid", "41"))
        ]
        with qc.open("a", encoding="ascii") as stream:
            stream.write("\n" + "\n".join(additions) + "\n")
        compile_body.COMPILE = build
        compile_body.STAGING = work / "addon"
        compile_body.valve_compile(qc, GAME)
        package_prototype.HERE = work
        package_prototype.main()


if __name__ == "__main__":
    main()
