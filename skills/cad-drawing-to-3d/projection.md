# Projection and view selection

Use this gate for drawing interpretation, creation, and review. Keep the geometry preflight and dimensioning audit in force.

## Establish the convention before assigning views
- Resolve first-angle versus third-angle from a legible projection symbol, explicit drawing note, verified CAD template property, or the user's confirmed standard. View labels and unambiguous feature correspondence are corroborating evidence. Language, country, page size and the fact that a classroom exercise uses first-angle are not evidence for an unrelated production drawing.
- Use the same front orientation and model coordinate basis throughout the sheet set. In first-angle placement the top view is below the front and the right-side view is on its left. In third-angle placement the top view is above the front and the right-side view is on its right. Do not confuse where the view is placed with which end of the part it represents.
- If the symbol, labels, view placement, or template disagree, report the conflict and stop before reconstruction or final release. If an unlabeled scan could support two non-equivalent interpretations, request the missing view orientation or standard. Never silently mirror a part to make the views look consistent.

## Use only the views that remove ambiguity
- Start with the view that best explains the functional geometry and its datum. Add the fewest independent views that make the part unambiguous. A standard three-view layout is a candidate, not a blanket requirement. Do not omit an independently needed view solely to fit a page.
- Use a section for an internal feature that cannot be clearly located and dimensioned from the ordinary views; verify section ID and cut direction. Use an auxiliary view for true size of an inclined feature when orthographic views foreshorten it. Use a detail view for readability, not as a substitute for missing geometry. State any deviation or unsupported view rather than certifying the drawing.
- Use a legible scale allowed by the actual sheet standard and template. Read numeric model dimensions rather than length on paper or pixels. Confirm annotation readability after changing scale and never change model dimensions to make a view fit.

## Cross-check orientation with independent evidence
- On drawing-to-3D, compare at least two independent views or one view plus unambiguous dimension/section evidence before modeling an asymmetric feature. Verify the near end, side and depth of a non-symmetric feature using the same datum. After building, project the new model back into the source convention where the connector supports it and compare features, handedness, and key dimensions. A matching outline alone does not establish handedness or hidden geometry.
- On 3D-to-drawing, check the front orientation, projection mark, actual generated view relationships, and the position of one asymmetric feature before final export. If the connector cannot verify a required view relationship, mark it NOT VERIFIED. Do not use coordinate changes or dimension overrides as an attempted repair on an unknown basis.

## Original acceptance examples (not copied from teaching documents)
1. Model a stepped block with one off-center blind hole close to the right end. Generate first- and third-angle layouts. The top and right views must swap sides relative to the front as defined above; the measured hole coordinate on the model must not change. Deliberately attach the wrong projection symbol and expect a failure.
2. Supply two views and a section that locate the blind hole; then remove the section and its depth callout. When blind and through variants are both possible, the agent should ask instead of assuming. A verified drawing should identify the feature without using a hidden line as the controlling attachment when a clear visible or sectional view is available.
3. Provide a simple geometry with sufficient callouts and a non-symmetric sloping face in a second case. Keep the first drawing as small as clarity permits; in the second, use an auxiliary view only when true-size information is required. Keep the dimensioning audit active in both cases.
