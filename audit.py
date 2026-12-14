"""Inspect base mesh geometry in a disposable Blender background session."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh


def sample(split):
    mesh = bpy.data.meshes.new("Panel")
    vertices = [(x, y, 0) for x in (-1, 0, 0, 1) for y in (-1, 1)]
    faces = [(0, 2, 3, 1), (4, 6, 7, 5)] if split else [(0, 2, 3, 1), (2, 6, 7, 3)]
    mesh.from_pydata(vertices if split else vertices[:4] + vertices[6:],
                     [], faces if split else [faces[0], (2, 4, 5, 3)])
    mesh.update()
    return bpy.data.objects.new("Split" if split else "Joined", mesh)


def audit(obj, axis, plane, tolerance):
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        mesh.transform(obj.matrix_world)
        mesh.normal_update()
        seam = [v for v in mesh.verts if abs(v.co[axis] - plane) < tolerance]
        ids = set(seam)
        duplicates = bmesh.ops.find_doubles(mesh, verts=seam, dist=0.0001)
        angles = sorted(math.degrees(e.calc_face_angle()) for e in mesh.edges
                        if e.is_manifold)
        smooth = [a for a in angles if a < 20]
        return {
            "faces": len(mesh.faces),
            "seam_vertices": len(seam),
            "coincident_vertices": len(duplicates["targetmap"]),
            "open_seam_edges": sum(e.is_boundary and all(v in ids for v in e.verts)
                                   for e in mesh.edges),
            "smooth_p95_degrees": round(smooth[int(.95*(len(smooth)-1))], 3)
                                  if smooth else None,
        }
    finally:
        mesh.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="demo, .fbx or .blend")
    parser.add_argument("--axis", choices=list("xyz"), default="x")
    parser.add_argument("--plane", type=float, default=0)
    parser.add_argument("--tolerance", type=float, default=0.002)
    parser.add_argument("--output", default="report.json")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background or args.tolerance <= 0:
        parser.error("Use background mode and a positive tolerance")
    output = Path(args.output).resolve()
    if output.suffix.lower() != ".json":
        parser.error("Expected a JSON output path")
    path = Path(args.source).resolve()
    if args.source == "demo":
        objects = [sample(False), sample(True)]
    elif path.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
        objects = bpy.context.scene.objects
    elif path.suffix.lower() == ".fbx":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(path))
        objects = bpy.context.scene.objects
    else:
        parser.error("Expected demo, .blend or .fbx")
    result = {obj.name: audit(obj, "xyz".index(args.axis), args.plane, args.tolerance)
              for obj in objects if obj.type == "MESH"}
    if args.source == "demo":
        assert result["Split"]["coincident_vertices"] == 2
        assert result["Split"]["open_seam_edges"] == 2
        assert result["Joined"]["open_seam_edges"] == 0
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(result)


if __name__ == "__main__":
    main()
