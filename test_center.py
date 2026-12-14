"""Run with Blender in a disposable background session."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit


def inspect():
    assert bpy.ops.vehicle.audit() == {'FINISHED'}
    _, plane, report = json.loads(bpy.context.window_manager.vehicle_snapshot)
    return plane, report["open_seam_edges"]


def run():
    ctx = bpy.context
    wm = ctx.window_manager
    bpy.ops.object.select_all(action='DESELECT')
    hood = audit.sample(True)
    ctx.collection.objects.link(hood)
    hood.select_set(True)
    ctx.view_layer.objects.active = hood
    hood.location = (2.5, -4, 1)
    hood.scale.x = -2
    ctx.view_layer.update()
    assert not wm.vehicle_manual
    assert inspect() == (2.5, 2)
    assert audit.center_plane([hood], 1) == -4
    assert audit.center_plane([hood], 2) == 1

    # Extend the selection to model an asymmetric vehicle.
    side = audit.sample(False)
    ctx.collection.objects.link(side)
    side.location.x = 9.5
    side.select_set(True)
    ctx.view_layer.update()
    assert inspect() == (5.5, 0)
    wm.vehicle_manual = True
    wm.vehicle_plane = 0
    assert inspect() == (0, 0)
    wm.vehicle_plane = 2.5
    assert inspect() == (2.5, 2)
    wm.vehicle_manual = False
    side.select_set(False)
    assert inspect() == (2.5, 2)
    print("Center checks passed")


if __name__ == "__main__":
    audit.register()
    try:
        run()
    finally:
        audit.unregister()
