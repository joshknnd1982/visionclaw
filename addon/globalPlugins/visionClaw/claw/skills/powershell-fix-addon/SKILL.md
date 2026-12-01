---
name: Find the error in an add-on and fix it
description: For an add-on VisionClaw wrote that fails: what NVDA logged for it, whether its code is sound, one method corrected and checked again, then the question.
when: debug my add-on, debug the add-on, debug this add-on, debug my addon, debug the addon, wrong with my add-on's code, add-on's code is broken
uses: nvda_log, ps_look, list_made
log: errors
lands: moved
type: repair
---

To fix an add-on that was written, first find the error: what NVDA logged for it, and whether its syntax is right. Say the error in plain words, which add-on it is from and what the add-on was doing. Then have one method corrected and checked again, and ask before it is turned on. Say that a correction by a model can be wrong, and ask the user to try the add-on again and to say in words what is still wrong. Never ask the user to read code. The checks prevent accidents and are no sandbox.
