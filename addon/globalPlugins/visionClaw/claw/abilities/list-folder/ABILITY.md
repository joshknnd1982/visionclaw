---
name: List what is in a folder
description: Lists the files and folders directly in a folder.
type: files
when: what is in, whats in, list the folder, list what, contents of, list my
wants: folder
explicit: yes
params:
- folder | folder | the name of the folder
- limit | int 1 to 200 | how many to give at most | default 200; one more
pocket: list_folder
powershell: Get-ChildItem -LiteralPath {folder} | Select-Object -First {limit}
shows: Name, Length, LastWriteTime, PSIsContainer
each: {Name}, a {PSIsContainer:kind}, changed {LastWriteTime}
count: thing | things
none: {folder:name} is empty.
---
