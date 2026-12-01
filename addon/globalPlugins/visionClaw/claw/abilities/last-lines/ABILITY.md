---
name: Read the last lines of a file
description: Gives the last lines of a text file, word for word, as for a log.
type: text
when: last lines, last line, end of the file, end of the log, at the end of, bottom of the file, tail of, tail
wants: file
params:
- file | file | the name of the file, with its ending
- count | int 1 to 500 | how many | default 10
pocket: tail
native: tail --lines={count} {file}
powershell: Get-Content -LiteralPath {file} -Tail {count}
lead: The last lines of {file:name}:
none: {file:name} is empty.
---

PowerShell reads a file without a mark at its start in Windows' own way.
