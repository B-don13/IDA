# Naming preview visibility — staged regression correction

## Evidence and root cause

Windows run [50450883664](https://github.com/B-don13/IDA/actions/runs/50450883664) successfully compiled, installed and qualified the 0.18.0-alpha.1 candidate. Independent examination of its `naming_preview.png` showed a real UI defect: at the default 830 × 660 client size, the title, template inputs, examples, explanations, field table and insert buttons filled the window, leaving the calculated output preview and close button outside the visible client area. Existing tests asserted the existence of example fields, not their geometry or visibility. This is not accepted as complete usability.

## Correction

- Allocate persistent footer space before the expanding field table, including both insert controls, a Close button and the live output path.
- Provide a horizontally scrollable read-only output path rather than clipping or silently truncating an unusually long path. Reset the viewport to the beginning when the value changes.
- Shorten explanatory copy without losing metadata/rediscovery guidance; the field table retains the meanings and actual/example values.
- Add mandatory geometry assertions at the default and minimum 690 × 520 dialog sizes, confirm live output changes with pre-discovery template edits, and confirm the actual discovered-course output preview. Assertions are outside the optional screenshot exception handler.

## Qualification state

Local Python compilation and the 1,700-row inventory regression passed; the expected example path was independently computed. This environment has no accessible graphical display or installed yt-dlp dependency, so the actual layout must pass a native Windows integration run; do not call it verified yet. The alpha.2 installer run [50451939013](https://github.com/B-don13/IDA/actions/runs/50451939013) is allowed to complete uninterrupted. Stage this correction separately from its exact commit so any other results can be reconciled before triggering the next consolidated installer build. No owner retest or final-release promotion until the next candidate is fully qualified.
