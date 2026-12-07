"""Convert Claude's PNG sheets to L4D2 VTFs and VertexLitGeneric materials."""

from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_claude import SOURCE, WORK


TEXTURES = {
    "face": "face",
    "skirt": "下装",
    "fringe": "前发",
    "hair": "后发",
    "hairpin": "头饰",
    "boots": "鞋子",
    "skin": "身体",
    "jacket": "上衣",
}
MATERIALS = {
    "face": "face",
    "face_overlay": "face",
    "skirt": "skirt",
    "skirt_overlay": "skirt",
    "skirt_trim": "skirt",
    "fringe": "fringe",
    "hair": "hair",
    "hairpin": "hairpin",
    "boots": "boots",
    "skin": "skin",
    "jacket": "jacket",
}
ALPHA_TEST = {"face_overlay", "skirt_overlay", "skirt_trim", "fringe", "hair", "hairpin", "jacket"}
MAT_DIR = "models/claude_rochelle"
STAGING = WORK / "addon"


def read_png(path, size=None):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        image.alpha_mode = "CHANNEL_PACKED"
        if size is not None and tuple(image.size) != size:
            image.scale(*size)
        width, height = image.size
        data = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(data)
        return np.ascontiguousarray(data.reshape(height, width, 4)[::-1])
    finally:
        bpy.data.images.remove(image)


def make_vtf(path, pixels, *, linear):
    from SourceIO.library.utils.pylib.vtf import ImageFormat, MipFilter, TextureFlags, VTFFile

    height, width, _ = pixels.shape
    data = np.rint(255 * np.clip(pixels, 0, 1)).astype(np.uint8).tobytes()
    flags = TextureFlags.NORMAL if linear else TextureFlags.SRGB
    encoded = VTFFile()
    encoded.create_from_data(
        data, width, height, 1, 1, 1, ImageFormat.RGBA8888, ImageFormat.DXT5,
        MipFilter.CATROM, flags, True, True, 0, 4096, 4096,
    )
    encoded.set_version(7, 4)
    encoded.set_flag(flags, 1)
    encoded.save(str(path))
    checked = VTFFile()
    checked.load(str(path))
    if (checked.width, checked.height) != (width, height) or checked.mipmap_count < 2:
        raise ValueError(f"VTF round trip failed for {path}")


def build_materials():
    sys.path.insert(0, str(WORK / "dependencies" / "sourceio"))
    output = STAGING / "materials" / MAT_DIR
    output.mkdir(parents=True, exist_ok=True)
    for texture, stem in TEXTURES.items():
        base = read_png(SOURCE / "textures" / f"{stem}.png")
        height, width, _ = base.shape
        size = tuple(2 ** min(11, round(np.log2(value))) for value in (width, height))
        if (width, height) != size:
            base = read_png(SOURCE / "textures" / f"{stem}.png", size)
        make_vtf(output / f"{texture}.vtf", base, linear=False)
        print(f"{texture}: {size[0]}x{size[1]}, alpha {base[..., 3].min():.3f}–{base[..., 3].max():.3f}")
        normal_path = SOURCE / "PBR" / f"{stem}_normal.png"
        if normal_path.is_file():
            normal = read_png(normal_path, size)
            normal[..., 1] = 1 - normal[..., 1]
            orm = read_png(SOURCE / "PBR" / f"{stem}_orm.png", size)
            roughness, metalness = orm[..., 1], orm[..., 2]
            normal[..., 3] = np.clip(0.65 * (1 - roughness) ** 2 + 0.25 * metalness, 0, 0.78)
            make_vtf(output / f"{texture}_normal.vtf", normal, linear=True)

    for material, texture in MATERIALS.items():
        settings = {"$basetexture": f"{MAT_DIR}/{texture}", "$halflambert": "1"}
        if material in ALPHA_TEST:
            settings.update({"$alphatest": "1", "$alphatestreference": "0.38", "$nocull": "1"})
        if (output / f"{texture}_normal.vtf").exists():
            settings["$bumpmap"] = f"{MAT_DIR}/{texture}_normal"
            if texture != "face":
                settings.update({
                    "$phong": "1",
                    "$phongexponent": "24",
                    "$phongboost": "0.55",
                    "$phongfresnelranges": "[0.08 0.3 0.7]",
                })
        lines = [f'    "{key}" "{value}"' for key, value in settings.items()]
        (output / f"{material}.vmt").write_text(
            '"VertexLitGeneric"\n{\n' + "\n".join(lines) + "\n}\n", encoding="ascii"
        )


if __name__ == "__main__":
    build_materials()
