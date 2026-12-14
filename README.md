# Blender Vehicle Auditor

[![Mesh audit](https://github.com/dave-a-ctrl/Blender-Vehicle-Auditor/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/dave-a-ctrl/Blender-Vehicle-Auditor/actions/workflows/checks.yml)

[Portfolio](https://github.com/dave-a-ctrl/dave-a-ctrl)

A reflection can break at the centerline of a hood even when the silhouette looks continuous. This Blender add-on and command-line tool checks whether the two halves share vertices and measures changes in face angle.

![Corvette C7 in Blender 5.1 with the Vehicle Auditor panel showing 1,120 flagged vertices](media/corvette-audit.png)

*Corvette C7 in Solid view with temporary viewport colors. The orange outline marks the active object. [See the selected vertices in Edit Mode](#corvette-c7-check).*

## Inspect a hood in Blender 5.1

![Blender sidebar showing 13 coincident vertices and 24 open seam edges on a synthetic hood](media/auditor.png)

1. Download [audit.py](audit.py) using **Download raw file**. In Preferences → Add-ons, choose **Install from Disk** and enable Vehicle Auditor.
2. Select a mesh in Object Mode. In the 3D viewport press **N** and open **Vehicle**.
3. Choose the world axis across the car (usually X) and click **Inspect active mesh**. The result shows the plane used. Run again after moving or editing geometry.

**Auto center** takes the midpoint between the minimum and maximum vertex coordinates on that axis. In this example the hood sits at X = 2.5. For a multi-part car, select the vehicle meshes and make the part to inspect active last. They share a center, and only the active mesh is audited.

A single mirror, an open door or unrelated scenery can shift that midpoint. For a known centerline, open **Advanced → Manual plane**, enter the world coordinate and inspect again. **Advanced** also contains the tolerance. The tool assumes a world-aligned vehicle.

The two halves of this hood meet at 13 positions. Each side has 12 exposed edges along the join, so the panel flags 24. Inspect those edges before deciding whether to merge them.

## Select seam candidates and export a report

**Inspect and select** runs a fresh check and enters Edit Mode when candidates exist. Blender highlights both ends of open seam edges and both sides of coincident pairs. Press Numpad **.** to frame the selection. Hidden vertices stay hidden. The action isolates the active object for editing, replacing the previous selection. Use Undo to restore it.

**Export JSON** saves the last check, including the mesh name, reference meshes, world plane, tolerance and counts. Check the name on the button and rerun after edits. The report can contain private object names.

### Corvette C7 check

![Blender Edit Mode close-up with orange vertices selected along the center of the Corvette front emblem](media/corvette-selection.png)

The orange vertices mark a cluster at the center of the front emblem. This is one place to check whether adjacent parts should stay separate before merging any vertices. The selection count at the top left covers the whole car.

In Blender 5.1 I ran the add-on on a single base mesh with **2,193,994 faces**, using world Y and a tolerance of 0.002 scene units. The automatic center was within 0.000001 units of zero. Of 6,250 vertices near the plane, Blender selected **1,120 unique candidates**. The report counted 641 redundant vertices and 37 open edges. Selection includes the matching vertices, and an edge and a pair can share a vertex.

These are review candidates. Trim boundaries and disconnected parts can be intentional. The test checked the selection against the exported count and left the original file untouched. The production mesh stays private.

## Run without the interface

~~~sh
blender -b --factory-startup --python-exit-code 1 -P audit.py -- demo
blender -b --factory-startup --python-exit-code 1 -P audit.py -- car.fbx --axis y --plane 0 --output car.json
~~~

Use Blender 5.1 on your PATH. The demo builds two panels in memory and writes report.json in your current directory. Compare it with the [expected report](examples/report.json). The input file is never saved.

| Synthetic panel | Vertices on plane | Coincident vertices | Open seam edges |
|---|---:|---:|---:|
| Joined | 2 | 0 | 0 |
| Split | 4 | 2 | 2 |

The split panel looks identical from above. Its two center edges have only one adjacent face each. Check the seam in wireframe before welding. Real panel gaps can be intentional.

Run the center and override checks with `blender -b --factory-startup --python-exit-code 1 -P test_center.py`.

## My contribution

I chose the hood centerline as a test for broken reflections. I compared two identical silhouettes with different vertex connectivity and kept the audit read-only so an artist can decide which seams are intentional.

## Scope

- Accepts FBX or BLEND. Uses world coordinates and base meshes before modifiers. Each object is inspected independently.
- The CLI calculates one center across all scene meshes. Use --plane 0 to force the world origin. Set --tolerance in scene units (default 0.002). The duplicate search radius is 0.0001.
- The p95 statistic covers manifold edges below 20 degrees across each mesh. A null value means there are no qualifying edges.

Adapted from my vehicle preparation scripts with AI assistance. All example geometry is generated locally.

## Usage rights

The [MIT license](LICENSE) covers my Python code, tests and original code examples. Documentation, artwork, images and video are excluded from the code license. All rights reserved where applicable. Third-party components retain their own licenses.
