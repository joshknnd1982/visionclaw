---
name: Write an add-on with checks
description: Writes the add-on you describe, piece by piece and checked before you are asked, then looks whether it is among the things VisionClaw has made.
when: add-on and check that it works, add-on and check that it loaded, add-on and test that it works, add-on and make sure it works, write and check an add-on
drop: and check that it works, and check that it loaded, and test that it works, and make sure it works, then check that it works, then check that it loaded
type: write-code
risk: change
lands: stay
log: errors, add-ons
links:
- write: recipe write_addon; words {rest}; title write the add-on, checked piece by piece
- listed: recipe list_made; words list what VisionClaw has made; title look whether it is among what VisionClaw made; needs write; verify found
---
Say what the add-on does in plain words taken from its code, its key if it has one, and whether it is turned on. Never read code aloud.
