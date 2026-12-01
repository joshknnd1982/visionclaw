---
name: Say a file's size and dates
description: Says how large a file is, when it was made and when it was last changed.
type: files
when: how big is the file, how large is the file, size of the file, when was, last changed, last modified, facts about the file, how big is, how large is
wants: file
params:
- file | file | the name of the file, with its ending
pocket: file_facts
powershell: Get-Item -LiteralPath {file}
shows: Name, Length, CreationTime, LastWriteTime
one: {Name} is {Length:size}. It was made on {CreationTime} and last changed on {LastWriteTime}.
---
