---
name: Compare two text files
description: Says which lines are in one of two text files and not in the other.
type: text
when: compare, difference between, different between, differences between, the same or, are the same, diff, differ, what changed between
wants: two files
params:
- first | file | the name of the first file, with its ending
- second | file | the name of the second file, with its ending
- limit | int 1 to 200 | how many to give at most | default 50; one more
pocket: compare
powershell: Compare-Object -ReferenceObject (Get-Content -LiteralPath {first}) -DifferenceObject (Get-Content -LiteralPath {second}) | Select-Object -First {limit}
shows: SideIndicator, InputObject
each: {SideIndicator:side}: {InputObject}
count: line that differs | lines that differ
none: The two files have the same lines.
---

The order of the lines does not count: a line that only moved is not named. An empty file cannot be compared by PowerShell.
