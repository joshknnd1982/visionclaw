---
name: Save what was found as a file
description: Writes what the ability before it found into a new file, as a table that a spreadsheet opens (CSV).
type: files
risk: FILES_NEW
params:
- file | newfile | what to call the file, with its ending
stage: Out-File -LiteralPath {file} -Encoding utf8 -Width 32000 -NoClobber
sink: yes
---

Nothing is written over a file that is there.
