---
name: Find the largest files in a folder
description: Names the largest files in a folder and the folders below it, the largest first.
type: files
when: biggest files, largest files, big files, hogging space, taking the most space, taking up the most, takes the most room, what is taking up
wants: folder
params:
- folder | folder | the name of the folder
- count | int 1 to 500 | how many | default 10
pocket: largest
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File | Sort-Object -Property Length -Descending | Select-Object -First {count}
shows: FullName, Length
each: {FullName:name}, {Length:size}, in {FullName:dir}
count: file | files
none: There are no files in {folder:name}.
---
