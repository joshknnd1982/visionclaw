---
name: Say what takes the most room in VisionClaw's data folder
description: Names the folders inside VisionClaw's data folder that take the most room, the largest first.
type: repair
when: your data folder, visionclaw's data folder, room in your data, part of your data, parts of your data
params:
- data | folder | VisionClaw's data folder | here: own data
powershell: Get-ChildItem -LiteralPath {data} -Recurse -File | Group-Object -Property DirectoryName | ForEach-Object { [pscustomobject]@{ Folder = $_.Name; Files = $_.Count; Size = ($_.Group | Measure-Object -Property Length -Sum).Sum } } | Sort-Object -Property Size -Descending | Select-Object -First 15
shows: Folder, Files, Size
each: {Folder:name}: {Size:size} in {Files} files, in {Folder:dir}
count: folder | folders
none: VisionClaw's data folder is empty.
---

Each folder is counted by the files directly in it. Nothing is deleted: models, notes, memories, guides and scratchpads are removed only when you ask for that in words, each after a question.
