---
name: Count the files of a kind in a folder
description: Counts the files in a folder and the folders below it, all of them or those of one kind.
type: files
when: how many files, count the files, number of files
wants: folder
explicit: yes
params:
- folder | folder | the name of the folder
- files | pattern | which files, as a kind of file | default *
pocket: count_files
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File -Filter {files} | Measure-Object
shows: Count
one: There are {Count} such files in {folder:name} and the folders below it.
---
