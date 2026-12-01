---
name: Count how often each line of a file comes
description: Says each different line of a text file with how many times it comes, the most often first, as sort and uniq do. The file is not changed.
type: text
when: how often each line, how many times each line, lines that repeat, repeated lines, duplicate lines, each line with its count, count each line
wants: file
params:
- file | file | the name of the file, with its ending
pocket: sort_unique
powershell: Get-Content -LiteralPath {file} | Group-Object -NoElement | Sort-Object -Property Count -Descending
shows: Name, Count
each: {Name:or}: {Count}
count: different line | different lines
none: {file:name} is empty.
---

Group-Object without -Property groups the lines by their value, without regard to case unless -CaseSensitive is given,
and -NoElement leaves only Count and Name (Microsoft Learn, "Group-Object", PowerShell 5.1, read on 2026-11-24); VisionClaw's
own pocket tool counts the same way and is used first. Only reads.
