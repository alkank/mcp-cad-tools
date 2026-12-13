---
name: cad-model-review
description: Inspect a SolidWorks part or assembly through a registered CAD MCP in read-only mode. Use to report document units, dimensions, geometry, and existing diagnostics without saving, exporting, rebuilding, or modifying the model.
---

# CAD model review

Mandatory gate: Run [3D preflight](preflight.md) before dimension or feature review. If the source was already open and the original open result cannot be read, say so. Do not reopen an active document for this skill.

Use [verification workflow](design-verification.md) to compare requested nominal versus measured dimensions and inspect approved orthographic/section previews. Use the assembly section for fit reviews, without changing the model or exporting files.

Before calling the model ready, use the inspection portions of [dimension and constraint audit](dimensioning.md) when the connectors expose sketch states or drawing callouts. Report existing problems without repair.

When checking views or a drawing’s correspondence with a 3D part, apply [projection and view selection](projection.md) without modifying the source.

Review a user-designated part or assembly without altering the CAD session or files. Reply in the user's language. Never treat this review as manufacturing approval.

1. Discover the registered MCP tools and read their actual schemas. Select only operations explicitly documented as non-mutating. Do not guess tool names or call a generic command, macro, script, COM dispatcher, or UI automation. If there is no suitable read-only connector, report that the review could not run and list the missing capability.
2. Query the active document without activating a different one or opening files. Confirm the document name, type, active configuration, and available product/version metadata. If there is no active document, its identity does not match the requested model, or several configurations could change the result, stop and ask the user to open or select the intended target. Do not include full local paths or screenshots in the report unless requested.
3. Read units and coordinate context before reporting a measurement. Show the active configuration alongside configuration-dependent results. Convert units only if the tool explicitly identifies the source unit; otherwise mark the measurement unverified. Distinguish measured geometry from nominal dimensions and a bounding box from an overall drawing dimension.
4. Use the current connector capabilities to report requested properties only: bounding box, mass and material, feature or assembly structure, and existing rebuild or geometry diagnostics. Read wall thickness, draft, or interference only when requested and a dedicated non-mutating check exists. If a check is unsupported, lacks inputs, or fails, mark it as not checked with a short reason. Never substitute a guess, a screenshot estimate, or a tool call that regenerates the model.
5. Never rebuild, change configuration, open/save/export, write properties, or edit the document during this skill. If a requested check needs any such operation, explain why it cannot be verified in this mode and stop that check.

Return a compact report:
- Document, configuration, CAD version if reported, and units.
- Verified results, with the scope of each measurement.
- Warnings actually returned by CAD, and checks not performed or unsupported.
- Read-only confirmation, and a separate note if the connection was not live.
