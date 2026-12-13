# Original assembly acceptance tests

Use synthetic parts and record the CAD version, active configuration, capabilities and actual outcome. No test below has been run in SOLIDWORKS as part of authoring.

1. **Pin and bracket:** Use a simple bracket as the fixed datum and insert a pin whose intended movement is rotation only. Check orientation, radial alignment, and that axial travel is constrained without fixing rotation. Add a redundant distance mate deliberately; expect CAD status to be reported and the new offending change not to survive in a verified assembly.
2. **Contact vs penetration:** Use two rectangular stops that touch in one pose, then deliberately overlap them in another. The report must distinguish contact from a measured positive overlap and name the components. An excluded or unresolved component cannot be silently counted as checked.
3. **Motion through the range:** A sliding guide clears at its two end positions but meets a stop in between. If the tool only tests discrete poses, report the actual poses and that full travel was not verified. With a sweep, flag the intermediate interference. Do not equate clearance with load validation.
4. **Drawing consistency:** Use a simple mount, a bracket and four matching fastener instances. Request assembled and exploded views, followed by a BOM with balloons. The BOM quantities and balloon item IDs must match the intended configuration; changing exploded position must not change the assembly mates or counts.
5. **Missing reference and safe handoff:** Remove one named source component or choose a different revision in a test copy. Expect the missing or mismatched instance to be named and no substitute selected. Confirm all originals remain unchanged.
