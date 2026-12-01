---
name: Say how much room a folder takes
description: Adds up the sizes of all files in a folder and the folders below it.
type: files
when: how big is, how large is, how much room, how much space is, size of, taking up, takes up, disk use of
wants: folder only
params:
- folder | folder | the name of the folder
pocket: folder_size
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File -Force | Measure-Object -Property Length -Sum
shows: Count, Sum
one: {folder:name} holds {Count} files, {Sum:size} in all.
---

A large folder takes a while to go through.
