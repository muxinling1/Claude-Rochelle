"""Compare every optimized SMD part with the geometry read back from the MDL."""

from pathlib import Path
import json

from mathutils.kdtree import KDTree


HERE = Path(__file__).resolve().parent
# 0.1 mm tolerates rounding through StudioMDL and Crowbar without allowing visible warping.
MAX_ROUND_TRIP_INCH = 0.1 / 25.4


def vertices(path):
    triangles = path.read_text(encoding="ascii").split("triangles\n", 1)[1]
    return {
        tuple(map(float, line.split()[1:4]))
        for line in triangles.splitlines() if line.count(" ") > 8
    }


def main():
    output = {}
    for source in sorted((HERE / "compile").glob("claude_*.smd")):
        compiled = HERE / "inspect-optimized" / source.name
        if source.stem == "claude_proportion":
            continue
        before, after = vertices(source), vertices(compiled)
        if len(before) != len(after):
            raise ValueError(f"{source.stem}: vertex count changed during compilation")
        tree = KDTree(len(after))
        for index, position in enumerate(after):
            tree.insert(position, index)
        tree.balance()
        largest = max(tree.find(position)[2] for position in before)
        if largest > MAX_ROUND_TRIP_INCH:
            raise ValueError(f"{source.stem}: unexpected displacement of {largest:.5f} inches")
        output[source.stem] = {"positions": len(before), "max_displacement_mm": largest * 25.4}
    if len(output) != 11:
        raise ValueError(f"Expected 11 model parts, verified {len(output)}")
    (HERE / "compiled-geometry.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"{len(output)} parts under 0.1 mm; maximum deviation {max(i['max_displacement_mm'] for i in output.values()):.4f} mm")


if __name__ == "__main__":
    main()
