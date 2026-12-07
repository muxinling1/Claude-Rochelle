"""Import the supplied PMX and record its rest pose and material assignments."""

import json
import logging
from pathlib import Path
import sys

import bpy


PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / "work"
SOURCE = WORK / "source" / "Claude"
ADDON = WORK / "dependencies" / "mmd-release"


def enable_mmd():
    sys.path.insert(0, str(ADDON))
    bpy.ops.preferences.addon_enable(module="mmd_tools")
    logging.getLogger().setLevel(logging.WARNING)


def import_claude():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    enable_mmd()
    result = bpy.ops.mmd_tools.import_model(
        filepath=str(SOURCE / "Claude.pmx"),
        scale=0.08,
        types={"MESH", "ARMATURE"},
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"Claude PMX import returned {result}")
    rig = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    rig.data.pose_position = "REST"
    mesh = next(obj for obj in rig.children if obj.type == "MESH")
    bpy.context.view_layer.update()
    return rig, mesh


def main():
    rig, mesh = import_claude()
    bones = {
        bone.name: {
            "japanese": rig.pose.bones[bone.name].mmd_bone.name_j,
            "parent": bone.parent.name if bone.parent else None,
            "head": tuple(rig.matrix_world @ bone.head_local),
            "tail": tuple(rig.matrix_world @ bone.tail_local),
        }
        for bone in rig.data.bones
    }
    materials = {
        material.name: [
            Path(node.image.filepath).name
            for node in material.node_tree.nodes
            if node.type == "TEX_IMAGE" and node.image
        ]
        for material in mesh.data.materials
    }
    report = {"vertices": len(mesh.data.vertices), "bones": bones, "materials": materials}
    (WORK / "pmx-inventory.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "claude-import.blend"))
    print(f"PMX import: {report['vertices']:,} vertices, {len(bones)} bones, {len(materials)} materials")


if __name__ == "__main__":
    main()
