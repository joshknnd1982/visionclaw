---
name: Sort the lines of a file
description: Gives the lines of a text file in alphabetical order, each once. The file is not changed.
type: text
when: sort the lines, sorted lines, lines sorted, in alphabetical order, without repeats, unique lines
wants: file
params:
- file | file | the name of the file, with its ending
pocket: sorted_lines
native: sort {file}
powershell: Get-Content -LiteralPath {file} | Sort-Object -Unique
lead: The lines of {file:name}, sorted:
none: {file:name} is empty.
---
