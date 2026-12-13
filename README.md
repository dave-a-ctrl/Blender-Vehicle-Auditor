# Blender Vehicle Auditor

![Two joined faces compared with two faces split at the centerline](media/demo.gif)

[Video · 6 seconds](media/demo.mp4) · [Still image](media/cover.png) · [Portfolio](https://github.com/dave-a-ctrl/dave-a-ctrl)

A reflection can break at the centerline of a hood even when the silhouette looks continuous. This background script checks whether the two halves share vertices and measures changes in face angle.

~~~sh
blender -b --factory-startup --python-exit-code 1 -P audit.py -- demo
blender -b --factory-startup --python-exit-code 1 -P audit.py -- car.fbx --axis y --plane 0 --output car.json
~~~

Use Blender 5.1 on your PATH. The demo builds two panels in memory and writes [report.json](report.json). The input file is never saved.

| Synthetic panel | Vertices on plane | Coincident vertices | Open seam edges |
|---|---:|---:|---:|
| Joined | 2 | 0 | 0 |
| Split | 4 | 2 | 2 |

The split panel looks identical from above. Its two center edges have only one adjacent face each. Check the seam in wireframe before welding. Real panel gaps can be intentional.

## Scope

- Accepts FBX or BLEND. Uses world coordinates and base meshes before modifiers. Each object is inspected independently.
- The default symmetry plane is X = 0. Set --tolerance in scene units (default 0.002). The duplicate search radius is 0.0001.
- The p95 statistic covers manifold edges below 20 degrees across each mesh. A null value means there are no qualifying edges.

Adapted from my vehicle preparation scripts with AI assistance. All example geometry is generated locally.
