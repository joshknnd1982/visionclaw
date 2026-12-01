---
name: Find the files changed in the last days
description: Names the files of a folder and the folders below it that were changed in the last days, the newest first.
type: files
when: changed since yesterday, changed since, changed in the last, changed today, changed this week, changed in my
wants: folder
params:
- folder | folder | the name of the folder
- days | int 1 to 365 | how many days back | default 1
- limit | int 1 to 500 | how many to give at most | default 100; one more
pocket: changed_since
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File | Where-Object { $_.LastWriteTime -gt (Get-Date).AddDays(-{days}) } | Sort-Object -Property LastWriteTime -Descending | Select-Object -First {limit}
shows: FullName, LastWriteTime
each: {FullName:name}, changed {LastWriteTime}, in {FullName:dir}
count: file | files
none: No file in {folder:name} was changed in that time.
---

Yesterday and today count as one day back. A file counts by when it was last written, which is also when it was made or copied there.
