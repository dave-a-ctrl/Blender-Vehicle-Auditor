"""Inspect base mesh geometry in Blender."""
bl_info = {"name": "Vehicle Auditor", "author": "Valentin Gaulin",
           "version": (1, 2, 0), "blender": (5, 1, 0), "category": "Mesh",
           "location": "3D View > Sidebar > Vehicle"}

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from bpy_extras.io_utils import ExportHelper


def sample(split):
    mesh = bpy.data.meshes.new("Panel")
    vertices = [(x, y, 0) for x in (-1, 0, 0, 1) for y in (-1, 1)]
    faces = [(0, 2, 3, 1), (4, 6, 7, 5)] if split else [(0, 2, 3, 1), (2, 6, 7, 3)]
    mesh.from_pydata(vertices if split else vertices[:4] + vertices[6:],
                     [], faces if split else [faces[0], (2, 4, 5, 3)])
    mesh.update()
    return bpy.data.objects.new("Split" if split else "Joined", mesh)


def center_plane(objects, axis):
    """Midpoint of the combined base meshes along one world axis."""
    low, high = math.inf, -math.inf
    for obj in objects:
        matrix = obj.matrix_world
        for vertex in obj.data.vertices:
            value = (matrix @ vertex.co)[axis]
            low = min(low, value)
            high = max(high, value)
    if not math.isfinite(low + high):
        raise ValueError("No valid mesh vertices for automatic centering")
    return (low + high) / 2


def audit(obj, axis, plane, tolerance, flagged=None):
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        mesh.transform(obj.matrix_world)
        mesh.normal_update()
        seam = [v for v in mesh.verts if abs(v.co[axis] - plane) < tolerance]
        ids = set(seam)
        pairs = bmesh.ops.find_doubles(mesh, verts=seam, dist=0.0001)["targetmap"] if seam else {}
        boundary = [e for e in mesh.edges if e.is_boundary and all(v in ids for v in e.verts)]
        if flagged is not None:
            mesh.verts.index_update()
            flagged.update(v.index for e in boundary for v in e.verts)
            flagged.update(v.index for v in pairs)
            flagged.update(v.index for v in pairs.values())
        angles = sorted(math.degrees(e.calc_face_angle()) for e in mesh.edges
                        if e.is_manifold)
        smooth = [a for a in angles if a < 20]
        return {
            "faces": len(mesh.faces),
            "seam_vertices": len(seam),
            "coincident_vertices": len(pairs),
            "open_seam_edges": len(boundary),
            "smooth_p95_degrees": round(smooth[int(.95*(len(smooth)-1))], 3)
                                  if smooth else None,
        }
    finally:
        mesh.free()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="demo, .fbx or .blend")
    parser.add_argument("--axis", choices=list("xyz"), default="x")
    parser.add_argument("--plane", type=float, help="Override the shared world-space midpoint")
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
    meshes = [obj for obj in objects if obj.type == "MESH"]
    axis = "xyz".index(args.axis)
    plane = args.plane if args.plane is not None else center_plane(meshes, axis)
    print(f"Inspection plane {args.axis.upper()} = {plane:.6f}")
    result = {obj.name: audit(obj, axis, plane, args.tolerance) for obj in meshes}
    if args.source == "demo" and axis == 0 and plane == 0 and args.tolerance <= 1:
        assert result["Split"]["coincident_vertices"] == 2
        assert result["Split"]["open_seam_edges"] == 2
        assert result["Joined"]["open_seam_edges"] == 0
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(result)


def reference_meshes(context):
    active = context.active_object
    return [active] + [o for o in context.selected_objects if o.type == 'MESH' and o != active]


def settings(context):
    wm = context.window_manager
    reference = [] if wm.vehicle_manual else sorted(o.name for o in reference_meshes(context))
    return [context.active_object.name, wm.vehicle_axis, wm.vehicle_tol,
            wm.vehicle_plane if wm.vehicle_manual else None, reference]


class VEHICLE_OT_audit(bpy.types.Operator):
    bl_idname = "vehicle.audit"
    bl_label = "Inspect active mesh"
    bl_options = {'REGISTER', 'UNDO'}
    highlight: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj and obj.type == "MESH" and obj.mode == "OBJECT"

    def execute(self, context):
        wm = context.window_manager
        obj = context.active_object
        axis = "XYZ".index(wm.vehicle_axis)
        wm.vehicle_snapshot = ""
        try:
            plane = (wm.vehicle_plane if wm.vehicle_manual
                     else center_plane(reference_meshes(context), axis))
        except ValueError as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        flagged = set()
        result = audit(obj, axis, plane, wm.vehicle_tol, flagged)
        result["flagged_vertices"] = len(flagged)
        wm.vehicle_snapshot = json.dumps([settings(context), plane, result])
        if self.highlight:
            if not flagged:
                self.report({'INFO'}, "No seam candidates")
                return {'FINISHED'}
            if not obj.data.is_editable or not obj.is_editable:
                self.report({'ERROR'}, "Select an editable mesh")
                return {'CANCELLED'}
            for other in context.selected_objects:
                if other != obj:
                    other.select_set(False)
            obj.select_set(True)
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='VERT')
            bpy.ops.mesh.select_all(action='DESELECT')
            edit = bmesh.from_edit_mesh(obj.data)
            edit.verts.ensure_lookup_table()
            visible = 0
            for index in flagged:
                vertex = edit.verts[index]
                if not vertex.hide:
                    vertex.select_set(True)
                    visible += 1
            bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
            self.report({'INFO'}, f"Selected {visible} of {len(flagged)} candidates")
        return {'FINISHED'}


class VEHICLE_OT_export(bpy.types.Operator, ExportHelper):
    bl_idname = "vehicle.export_audit"
    bl_label = "Export last check"
    filename_ext = ".json"
    filter_glob: bpy.props.StringProperty(default="*.json", options={'HIDDEN'})

    def execute(self, context):
        snapshot = context.window_manager.vehicle_snapshot
        if not snapshot or Path(self.filepath).suffix.lower() != ".json":
            self.report({'ERROR'}, "Inspect a mesh first and choose a JSON file")
            return {'CANCELLED'}
        previous, plane, data = json.loads(snapshot)
        name, axis, tolerance, manual, reference = previous
        report = dict(mesh=name, axis=axis, plane=plane, tolerance=tolerance,
                      automatic=manual is None, reference_meshes=reference, results=data)
        try:
            Path(self.filepath).write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        except OSError as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


class VEHICLE_PT_audit(bpy.types.Panel):
    bl_label = "Vehicle Auditor"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Vehicle"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        if wm.vehicle_snapshot:
            last = json.loads(wm.vehicle_snapshot)[0][0]
            layout.operator("vehicle.export_audit", text="Export JSON / " + last, icon='EXPORT')
        if context.mode == 'EDIT_MESH':
            layout.label(text="Frame selected with Numpad .")
            layout.label(text="Tab to inspect again")
            return
        layout.label(text="World symmetry axis")
        layout.prop(wm, "vehicle_axis", expand=True)
        if not wm.vehicle_manual:
            layout.label(text="Auto center · selected meshes")
        else:
            layout.label(text=f"Manual plane · {wm.vehicle_plane:.6f}")
        layout.prop(wm, "vehicle_advanced", text="Advanced", emboss=False,
                    icon='TRIA_DOWN' if wm.vehicle_advanced else 'TRIA_RIGHT')
        if wm.vehicle_advanced:
            advanced = layout.box()
            advanced.prop(wm, "vehicle_manual")
            if wm.vehicle_manual:
                advanced.prop(wm, "vehicle_plane")
            advanced.prop(wm, "vehicle_tol")
        layout.operator("vehicle.audit", icon='VIEWZOOM').highlight = False
        layout.operator("vehicle.audit", text="Inspect and select", icon='VERTEXSEL').highlight = True
        if not VEHICLE_OT_audit.poll(context):
            layout.label(text="Select a mesh in Object Mode")
            return
        if not wm.vehicle_snapshot:
            return
        previous, plane, data = json.loads(wm.vehicle_snapshot)
        if settings(context) != previous:
            return
        box = layout.box()
        box.label(text="Last check / " + context.active_object.name, icon='MESH_DATA')
        box.label(text=f"Plane {wm.vehicle_axis} = {plane:.6f}")
        for key, label in (("faces", "Faces"), ("seam_vertices", "Seam vertices"),
                           ("flagged_vertices", "Flagged vertices"),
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
    wm.vehicle_advanced = bpy.props.BoolProperty(name="Advanced")
    wm.vehicle_manual = bpy.props.BoolProperty(name="Manual plane", default=False)
    wm.vehicle_plane = bpy.props.FloatProperty(name="Plane", precision=6)
    wm.vehicle_tol = bpy.props.FloatProperty(name="Tolerance", default=.002, min=.000001, precision=6)
    wm.vehicle_snapshot = bpy.props.StringProperty(options={'SKIP_SAVE'})
    bpy.utils.register_class(VEHICLE_OT_audit)
    bpy.utils.register_class(VEHICLE_OT_export)
    bpy.utils.register_class(VEHICLE_PT_audit)


def unregister():
    bpy.utils.unregister_class(VEHICLE_PT_audit)
    bpy.utils.unregister_class(VEHICLE_OT_export)
    bpy.utils.unregister_class(VEHICLE_OT_audit)
    for field in ("vehicle_axis", "vehicle_plane", "vehicle_tol", "vehicle_snapshot",
                  "vehicle_advanced", "vehicle_manual"):
        delattr(bpy.types.WindowManager, field)


if __name__ == "__main__":
    if bpy.app.background:
        main()
    else:
        register()
