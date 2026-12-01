---
name: Checks and searches for add-on code
description: For help with the code of an add-on: a syntax check, a search through code, and the differences between two versions said in words.
when: syntax check, check the syntax, syntax error, syntax errors, search the source code, search the add-on code, search nvda's source code, differences between the two versions
uses: ps_look, list_made
log: errors
lands: stay
type: write-code
---

When helping with add-on code, check before changing: say whether the file's syntax is right, or the line number and what is wrong in plain words. Search results are said with the file's name, the line number and the line. Differences between two versions are said in words: what was added, taken out or changed. Never read code aloud; say what it does in words. Nothing is installed into NVDA and no add-on's code is run by a command: an add-on is turned on only after VisionClaw's own checks and the user's yes.
