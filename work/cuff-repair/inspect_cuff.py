"""Identify the left sleeve cuff and its current skin weights."""

from collections import Counter
from pathlib import Path
import sys

from mathutils import Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "tools"))
from fit_claude import VALVE, read_smd_bones

HAND = PROJECT / "work" / "hand-repair"
JACKET = HAND / "compile" / "claude_jacket.smd"


def read_triangles(path):
    head, separator, body = path.read_text(encoding="ascii").partition("triangles\n")
    if not separator:
        raise ValueError(f"No triangles in {path}")
    lines = body.splitlines()
    if lines[-1] != "end" or (len(lines) - 1) % 4:
        raise ValueError(f"Unexpected triangles block in {path}")
    return head + separator, [
        (lines[row], [lines[row + i].split() for i in (1, 2, 3)])
        for row in range(0, len(lines) - 1, 4)
    ]


def components(triangles):
    # SMD uses separate corner rows. Stitch them by position to find sewn mesh islands.
    neighbors = {}
    for _, vertices in triangles:
        points = [tuple(map(float, fields[1:4])) for fields in vertices]
        for point in points:
            neighbors.setdefault(point, set()).update(points)
    objects = {}
    while neighbors:
        seed = next(iter(neighbors))
        queued = [seed]
        while queued:
            point = queued.pop()
            if point not in neighbors:
                continue
            objects[point] = seed
            queued.extend(neighbors.pop(point))
    return objects


def main():
    bones = read_smd_bones(JACKET)
    lookup = {bone.name: bone for bone in bones}
    palm = lookup[VALVE + "L_Hand"].world.translation
    elbow = lookup[VALVE + "L_Forearm"].world.translation
    direction = (palm - elbow).normalized()
    _, triangles = read_triangles(JACKET)
    islands = components(triangles)
    groups = {}
    for _, corners in triangles:
        for fields in corners:
            point = tuple(map(float, fields[1:4]))
            groups.setdefault(islands[point], {})[point] = fields
    for island in sorted(groups.values(), key=len, reverse=True):
        coords = [Vector(point) for point in island]
        nearest = min((p - palm).length for p in coords)
        if nearest > 5:
            continue
        axis = [(p - palm).dot(direction) for p in coords]
        weights = Counter()
        for v in island.values():
            for n in range(10, len(v), 2):
                weights[bones[int(v[n])].name.removeprefix(VALVE)] += float(v[n + 1])
        print(len(coords), round(nearest, 2), (round(min(axis), 2), round(max(axis), 2)),
              [(n, round(w / len(coords), 3)) for n, w in weights.most_common(5)])


if __name__ == "__main__":
    main()
