import argparse
import sys
from pathlib import Path

import bpy


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--width", type=int, default=800)
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--engine", default="CYCLES")
    parser.add_argument("--camera", default="")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = args.engine
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(output_dir / "blender_render.png")
    if hasattr(scene, "cycles"):
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
    if args.camera and args.camera in bpy.data.objects:
        scene.camera = bpy.data.objects[args.camera]
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
