---
name: Check a Python file for syntax errors
description: Says whether a Python file of yours can be read as Python at all, and where the first mistake is, without running it.
type: write-code
when: check the syntax, syntax of, syntax error, syntax errors, syntax check, valid python
wants: file
params:
- file | file | the name of the Python file, with its ending
pocket: python_syntax
---

VisionClaw's own tool reads the file with Python's parser and runs nothing of it, so no PowerShell and no installed Python is needed. It finds only what stops Python from reading the file, and only the first such place: a file without syntax errors can still fail when NVDA runs it. It reads files in your own folders. For an add-on VisionClaw made, say what is wrong in plain words and it is corrected and checked again.
