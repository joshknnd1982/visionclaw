---
name: Find files by a pattern of their name
description: Lists the files of one kind, or whose names fit a pattern, in a folder and the folders below it, each by its name.
type: files
when: files named, files called, files that end, files ending, list files, list every file
wants: folder
explicit: yes
params:
- folder | folder | the name of the folder
- files | pattern | which files, as a pattern of the name | default *
- limit | int 1 to 200 | how many to give at most | default 100; one more
pocket: find_files
powershell: Get-ChildItem -LiteralPath {folder} -Recurse -File -Filter {files} | Select-Object -First {limit}
shows: FullName, Length
each: {FullName:name}, {Length:size}, in {FullName:dir}
count: file | files
none: No file in {folder:name} fits that.
---
