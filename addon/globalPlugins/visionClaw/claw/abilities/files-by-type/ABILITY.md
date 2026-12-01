---
name: Count a folder's files by kind
description: Says how many files of each kind, by the ending of the name, a folder and the folders below it hold.
type: files
when: by file type, by type, by kind, kinds of files, types of files, which kinds of file, break down, breakdown of
wants: folder
params:
- folder | folder | the name of the folder
pocket: by_type
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File | Group-Object -Property Extension -NoElement | Sort-Object -Property Count -Descending
shows: Name, Count
each: {Name:or}: {Count}
count: kind of file | kinds of file
none: There are no files in {folder:name}.
---
