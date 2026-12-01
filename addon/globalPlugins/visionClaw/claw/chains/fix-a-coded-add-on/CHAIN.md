---
name: Fix a coded add-on
description: Reads the errors add-ons caused in NVDA's log, then has the add-on VisionClaw made corrected, one method at a time, and checked again before you are asked.
when: add-on find the error and fix it, add-on find the error, add-on error and fix it, debug my add-on step by step, add-on is broken find out why
type: repair
risk: change
lands: stay
log: errors, add-ons
links:
- errors: recipe nvda_log; words what errors are in NVDA's log; title read the errors in NVDA's log; writes errors_found:lines
- fix: recipe fix_addon; words {rest}; title correct the add-on; reads errors_found
---
Say which error NVDA logged and which add-on it came from, then what was corrected, in plain words taken from the code. Say that a correction by a model can be wrong and how to say what is still wrong.
