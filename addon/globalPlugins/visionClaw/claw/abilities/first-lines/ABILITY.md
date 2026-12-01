---
name: Read the first lines of a file
description: Gives the first lines of a text file, word for word.
type: text
when: first lines, first line, top of the file, beginning of the file, start of the file, head of, head
wants: file
params:
- file | file | the name of the file, with its ending
- count | int 1 to 500 | how many | default 10
pocket: head
native: head --lines={count} {file}
powershell: Get-Content -LiteralPath {file} -TotalCount {count}
lead: The first lines of {file:name}:
none: {file:name} is empty.
---

PowerShell reads a file without a mark at its start in Windows' own way, so letters with accents in a UTF-8 file may come out wrong there; VisionClaw's own tool reads both.
