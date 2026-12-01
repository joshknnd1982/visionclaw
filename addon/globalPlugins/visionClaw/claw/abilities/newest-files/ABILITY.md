---
name: Find the files changed most recently
description: Names the files in a folder and the folders below it that were changed last, the newest first.
type: files
when: newest files, changed most recently, recently changed files, latest files, changed last
wants: folder
explicit: yes
params:
- folder | folder | the name of the folder
- count | int 1 to 500 | how many | default 10
pocket: newest
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File | Sort-Object -Property LastWriteTime -Descending | Select-Object -First {count}
shows: FullName, LastWriteTime
each: {FullName:name}, changed {LastWriteTime}, in {FullName:dir}
count: file | files
none: There are no files in {folder:name}.
---
