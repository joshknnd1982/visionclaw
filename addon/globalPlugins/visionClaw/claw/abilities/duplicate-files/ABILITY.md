---
name: Find files that are the same
description: Finds files in a folder and the folders below it that hold exactly the same content.
type: files
when: duplicate files, duplicates, duplicate, same file twice, copies of the same file, identical files
wants: folder
params:
- folder | folder | the name of the folder
pocket: duplicates
shows: Group, FullName, Length
each: Group {Group}: {FullName:name}, {Length:size}, in {FullName:dir}
count: file that has a twin | files that have a twin
none: No two files in {folder:name} hold the same.
---

Files of a group hold the same bytes. Nothing is deleted; which to keep is yours to decide.
