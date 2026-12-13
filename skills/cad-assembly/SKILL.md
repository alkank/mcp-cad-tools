---
name: cad-assembly
description: Build or review a mechanical CAD assembly from supplied parts. Use for component insertion, mates, remaining motion, interference, exploded views, assembly drawings, and bill-of-materials checks.
---

# CAD assembly and verification

## 1. Choose the workflow and confirm the inputs
Determine whether the user wants read-only review, a new assembly, or a new drawing from an existing assembly. Don't infer write permission from an inspection request. Confirm the base component, intended function, active configuration or revision, assembly units, and which connections should move. Inventory each component by instance, revision/configuration and quantity. Identify missing, suppressed, unresolved or substituted references before proceeding. Load only the named, authorized files; never guess which similar file or configuration is correct.

Discover actual CAD MCP tools and schemas. Run the [3D preflight](preflight.md) on input parts and any existing assembly, and again on the new assembly before release. Inspect full geometry where supported and explicitly flag lightweight, suppressed or unresolved components and any excluded scope. If required diagnostics are missing or fail, do not present the assembly as verified. Don't rebuild or heal an original just to inspect it.

## 2. Build from a stable reference
Create a new assembly, or edit a separately authorized copy. Keep supplied part files unchanged. Place the reference component on the intended origin or datum and fix only what the design calls fixed. Confirm the base orientation before inserting more parts. Insert instances in a logical order and verify part identity, orientation and count at each stage. For a standard component use the approved part/library and confirm its designation, size and quantity; never substitute a lookalike fastener or assume a material, thread, or fit.

## 3. Define only the real assembly relationships
For each pair record the intended function, selected mating surfaces/axes or datums, orientation, offset or limit if specified, and the degrees of freedom that should remain. A shaft can be concentric with a bore but may still need rotation and/or axial travel; align or constrain the intended latter motions only. Prefer stable geometric references, add one logical mate group at a time, and read back mate status and intended freedom after each group. See [dimension and constraint audit](dimensioning.md). Don't make everything fixed or stack coincident, concentric, and distance mates to hide a conflict. Stop on redundant, inconsistent or unsolved mates. On a new assembly, undo only the last offending change when safely supported; retain the explanation. A generic tool success is not proof that the CAD solver accepted the mate.

## 4. Check interference and motion separately
Run interference and fit checks in the intended configuration; report the actual tested component pairs, interference volumes if exposed, and exclusions. Separate intended contact or documented fits from unexplained positive-volume overlap; do not dismiss an overlap as intentional without evidence. Where specified, check functional clearances. For mechanisms, test the stated endpoints and intermediate positions, or a continuous sweep if supported. Discrete poses do not establish all-path clearance. Don't infer load capacity, dynamic behavior, or contact forces from an interference check. Missing solver, motion or interference capabilities must be reported as NOT VERIFIED. Do not release a final output with required checks unresolved.

## 5. Deliver assembly views and drawings only as requested
For exploded views, use a separate display state/configuration when supported and keep solved mates and the assembled configuration intact. A visual explosion does not prove a valid assembly/disassembly sequence. For an assembly drawing, link views to the correct model configuration and apply [projection and view selection](projection.md). Add balloons and a BOM if requested: verify item IDs, quantities, configuration, and part numbers against the assembly and make sure balloons map to rows. Do not put every manufacturing dimension on the assembly sheet; distinguish installation, envelope and interface dimensions from dimensions belonging on individual part drawings. Reconcile BOM exclusions explicitly. Save only newly authorized paths and state which native files, derived sheets or previews were actually produced. Never overwrite originals or issue manufacturing approval.

Use the [original acceptance cases](acceptance-tests.md) when testing this skill.
