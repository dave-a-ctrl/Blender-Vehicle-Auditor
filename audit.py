"""Inspect base mesh geometry in Blender."""
bl_info = {"name": "Vehicle Auditor", "author": "Valentin Gaulin",
           "version": (1, 0, 0), "blender": (5, 1, 0), "category": "Mesh",
           "location": "3D View > Sidebar > Vehicle"}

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


class VEHICLE_OT_audit(bpy.types.Operator):
    bl_idname = "vehicle.audit"
    bl_label = "Inspect active mesh"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj and obj.type == "MESH" and obj.mode == "OBJECT"

    def execute(self, context):
        wm = context.window_manager
        obj = context.active_object
        result = audit(obj, "XYZ".index(wm.vehicle_axis), wm.vehicle_plane, wm.vehicle_tol)
        wm.vehicle_snapshot = json.dumps([obj.name, wm.vehicle_axis, wm.vehicle_plane,
                                          wm.vehicle_tol, result])
        return {'FINISHED'}


class VEHICLE_PT_audit(bpy.types.Panel):
    bl_label = "Vehicle Auditor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Vehicle"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        layout.label(text="World symmetry axis")
        layout.prop(wm, "vehicle_axis", expand=True)
        layout.prop(wm, "vehicle_plane")
        layout.prop(wm, "vehicle_tol")
        layout.operator("vehicle.audit", icon='VIEWZOOM')
        if not VEHICLE_OT_audit.poll(context):
            layout.label(text="Select a mesh in Object Mode")
            return
        if not wm.vehicle_snapshot:
            return
        name, axis, plane, tol, data = json.loads(wm.vehicle_snapshot)
        if (context.active_object.name, wm.vehicle_axis, wm.vehicle_plane,
                wm.vehicle_tol) != (name, axis, plane, tol):
            return
        box = layout.box()
        box.label(text="Last check / " + name, icon='MESH_DATA')
        for key, label in (("faces", "Faces"), ("seam_vertices", "Seam vertices"),
                           ("coincident_vertices", "Coincident vertices"),
                           ("open_seam_edges", "Open seam edges"),
                           ("smooth_p95_degrees", "Smooth p95 (deg)")):
            row = box.row()
            row.alert = key in ("coincident_vertices", "open_seam_edges") and bool(data[key])
            row.label(text=label)
            row.label(text=str(data[key] if data[key] is not None else "N/A"))
        layout.label(text="Run again after edits", icon='INFO')


def register():
    wm = bpy.types.WindowManager
    wm.vehicle_axis = bpy.props.EnumProperty(items=[(a, a, "") for a in "XYZ"])
    wm.vehicle_plane = bpy.props.FloatProperty(name="Plane", precision=4)
    wm.vehicle_tol = bpy.props.FloatProperty(name="Tolerance", default=.002, min=.000001, precision=6)
    wm.vehicle_snapshot = bpy.props.StringProperty(options={'SKIP_SAVE'})
    bpy.utils.register_class(VEHICLE_OT_audit)
    bpy.utils.register_class(VEHICLE_PT_audit)


def unregister():
    bpy.utils.unregister_class(VEHICLE_PT_audit)
    bpy.utils.unregister_class(VEHICLE_OT_audit)
    for field in ("vehicle_axis", "vehicle_plane", "vehicle_tol", "vehicle_snapshot"):
        delattr(bpy.types.WindowManager, field)


if __name__ == "__main__":
    if bpy.app.background:
        main()
    else:
        register()
