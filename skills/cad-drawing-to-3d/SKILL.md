---
name: cad-drawing-to-3d
description: Reconstruct an editable parametric CAD part from a dimensioned technical drawing using a registered CAD MCP. Use for PDF, DWG, DXF, or image inputs when geometry is sufficiently defined.
---

# Technical drawing to editable 3D

Mandatory gate: Run [3D preflight](preflight.md) before using any supplied 3D reference and on the newly built 3D model after rebuild, before saving or handing it off. Do not save in step 4 before this gate clears.

Use [verification workflow](design-verification.md) for source-backed parameters, intermediate envelope and feature checks, final measured comparison, and fit verification when there are mating parts.

Follow the [dimension and constraint audit](dimensioning.md) when interpreting the source and before creating driving dimensions. Check the new model’s solver state before final verification or saving.

Use [projection and view selection](projection.md) before mapping views to model axes, and verify handedness again on the new model.

1. Identify the supplied drawing and revision. Read the actual sheets and all relevant notes; distinguish readable source facts from OCR, image estimates, or assumptions. Determine units, projection convention, views, sections, dimensions, and tolerances. Never derive a production dimension from pixel scale or treat a tolerance as the nominal value.
2. Build a concise list of dimensional evidence and missing or conflicting requirements. Resolve shape-defining gaps with the user before creating the affected geometry, for example thickness, hole depth, thread or counterbore, or a missing section. If the user expressly requests an approximate concept, identify assumptions and mark outputs as provisional.
3. Discover the actual MCP capability and tool schemas. Do not invent tool names, silently substitute CAD apps, or use arbitrary shell, macro, or scripting calls. If the necessary operation is unavailable, report the blocker and retain the reconstruction plan; do not claim a CAD output.
4. Build in a new part, never in the source drawing or a production model. Start from a stable origin and fully define base geometry where possible, then add features in a logical order. Keep holes, pockets, patterns, radii, and chamfers editable where supported. After step 5 passes, save only as a new file in the requested workspace; never overwrite. If no output destination is authorized, leave the new model unsaved and report that.
5. Rebuild only the newly created model and verify reported dimensions, hole count and placement, and orientation against the source. Inspect relevant views or sections if supported. Note any unsupported features and only claim the checks performed. Report units, assumptions, delivered file format, and whether the result is exact to documented requirements or provisional. Do not label unchecked geometry as production-ready.
