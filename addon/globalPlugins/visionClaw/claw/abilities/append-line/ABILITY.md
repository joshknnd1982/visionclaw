---
name: Add a line to the end of a text file
description: Adds one line to the end of a text file of yours. A copy of the file is kept first.
type: text
when: add the line, add a line, append, to the end of
wants: file
explicit: yes
risk: FILES_CHANGE
params:
- text | string | the line to add | after: add the line, the line, append the line, append
- file | file | the name of the file, with its ending
powershell: {text} | Out-File -LiteralPath {file} -Encoding utf8 -Width 32000 -Append
---

VisionClaw keeps a copy of the file before it is changed, so it can be put back.
