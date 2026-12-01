---
name: Find the programs that use the most memory
description: Names the running programs that use the most memory, the largest first.
type: system
when: eating memory, eating all my memory, using the most memory, hogging memory, using all my memory, most memory, memory hogs, using my ram, eating my ram, using so much memory
params:
- count | int 1 to 500 | how many | default 10
powershell: Get-Process | Sort-Object -Property WorkingSet64 -Descending | Select-Object -First {count}
shows: ProcessName, Id, WorkingSet64
each: {ProcessName}, {WorkingSet64:size}
count: program | programs
---
