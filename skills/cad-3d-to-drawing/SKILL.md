---
name: cad-3d-to-drawing
description: Create a new associative technical drawing from a CAD part or assembly using a registered CAD MCP, with verified views, dimensions, and optional PDF or DXF export.
---

# Editable 3D to technical drawing

Mandatory gate: Run [3D preflight](preflight.md) on the source and active configuration before creating the drawing. If corruption, invalid geometry, or unexplained interference is detected, do not create the drawing.

Use [verification workflow](design-verification.md) to compare drawing callouts to source-model measurements and check the whole sheet in addition to the CAD geometry preflight.

Apply the [dimension and constraint audit](dimensioning.md) before adding callouts and again before delivery. A governing dimension should not be repeated across views as a second controlling dimension.

Use [projection and view selection](projection.md) before laying out views and before final drawing export.

1. Confirm the exact source model and configuration, units, and revision if available. Use a read-only inspection of the model. Discover the actual connector capabilities and tools; do not invent names or bypass an unsupported operation with shell commands or macros.
2. Use the user's drawing template, sheet size, projection standard, and required deliverables. If the template already establishes first-angle or third-angle projection, check and follow it. If the projection or required manufacturing standard is unclear, ask or label a proposed draft; never silently switch standards. Do not invent tolerances, GD&T, finish, material, or revision data that are not in the source or requirements.
3. Create a new model-linked drawing without editing the 3D source. Select a front view that explains the part, then add useful orthographic, section, detail, and optional isometric views. Keep scale legible, avoid duplicate dimensions, and use dimensions and hole callouts tied to geometry where supported. For assemblies, add BOM and balloons only if requested and the connector supports them. Use manual draft labels when a reference is not associative and tell the user.
4. Check that view references point to the intended model configuration. Verify dimensions and counts against the model; check sheet bounds, overlaps, projection symbol and title block. If a check needs an unavailable tool, list it as unverified instead of claiming a pass.
5. Save to a new path only when a destination is authorized. Deliver the native drawing where supported (SLDDRW for SolidWorks) and export PDF or DXF only when requested. State whether the native file is linked, which exports actually exist, any checks not performed, and whether the drawing remains a draft. Never overwrite the source model or an existing drawing.
