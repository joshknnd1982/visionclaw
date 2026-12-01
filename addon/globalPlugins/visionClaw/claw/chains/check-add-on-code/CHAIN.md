---
name: Check an add-on's code
description: Checks a Python file of yours for syntax errors, then finds the lines that import something, without running any of it.
when: check my add-on code, check my addon code, look over my add-on code, look over my addon code, check the code of my add-on, check the code of my addon, go over my add-on code
inputs: file
type: write-code
risk: read
lands: stay
log: errors, add-ons
links:
- syntax: recipe ps_look; words check the syntax of {file}; title check the file for syntax errors
- imports: recipe ps_look; words find the lines with import in {file}; title find the lines that import something
---
Say first whether the file has a syntax error and at which line, then what it imports. Never read code aloud beyond the one line that is wrong. Say that a file without syntax errors can still fail when NVDA runs it.
