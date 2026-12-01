---
name: Fix VisionClaw itself
description: Only when you ask for it. Reads VisionClaw's own log, says what went wrong, corrects one function of its own code as data after asking you, and says how to undo it.
when: find the bug in your own code and fix it, find your own bug and fix it, bug in your own code and fix it, diagnose and fix yourself, find what went wrong in your own log and fix it
type: repair
risk: change
lands: stay
links:
- errors: recipe own_errors; words what went wrong in your own log; title read VisionClaw's own log and say what went wrong
- fix: recipe fix_self; words fix your own bug; title correct one function of VisionClaw's own code, after asking you; needs errors; says To take the correction out again, say: undo that.
- fixes: recipe own_fixes; words list the corrections of your own code; title list the corrections that are in place; needs fix
---
Say what went wrong in plain words, then what was corrected and that a model wrote the correction and may be wrong. Never read code aloud.
