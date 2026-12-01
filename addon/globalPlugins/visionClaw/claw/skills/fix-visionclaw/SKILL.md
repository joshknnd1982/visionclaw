---
name: Find and fix VisionClaw's own bugs
description: For reading VisionClaw's own log and correcting its own code, only when the user asks or says that what VisionClaw just did was wrong: what went wrong in plain words, and what a correction changes.
when: your log, your own code, your bug, your bugs, fix yourself, diagnose yourself, last request fail, your errors, you put the focus, the focus landed, the focus went, you were supposed to, you did it wrong
uses: own_errors, fix_self, own_fixes
log: errors, add-ons
lands: moved
type: repair
guards: ask every change
---

Say what went wrong in plain words first: what VisionClaw was doing, what failed, and whether it stopped what the user asked for. Then where in VisionClaw it happened. Never ask the user to read code. Say that the cause given is a model's and may be wrong. Say that a correction is used only after the user says yes, that VisionClaw's own files stay as they are, and that undo that puts it back. Never say it is fixed: ask the user to try the same request again.
