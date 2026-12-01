---
name: Search the code of the installed add-ons
description: Finds the lines of the installed add-ons' Python files that hold a text, to see which add-on uses something.
type: write-code
when: code of my installed add-ons, installed add-ons' code, code of the installed add-ons, add-ons' code for, search my add-ons for, add-on code for
params:
- code | files | the Python files of the installed add-ons | here: nvda addon code
- text | string | the text to look for, exactly as the user said it | after: for the text, for
- limit | int 1 to 200 | how many to give at most | default 50; one more
powershell: Select-String -Path {code} -Pattern {text} -SimpleMatch | Select-Object -First {limit}
shows: Path, LineNumber, Line
each: {Path:name}, line {LineNumber}: {Line}; in {Path:dir}
count: line | lines
none: No line of the installed add-ons' Python files has {text}.
---

Looks in the Python files up to five folders below each add-on's own. Capital and small letters count as the same. It reads the add-ons as they are on the disk and changes none: an add-on of someone else's is never changed by VisionClaw. For a copy of NVDA's source or of an add-on in your own folders, ask to search that folder for the text: VisionClaw's own search does it without PowerShell.
