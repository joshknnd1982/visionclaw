---
name: Copy a file
description: Copies a file of yours to a new name or into another of your folders.
type: files
when: copy the file, copy
wants: file
explicit: yes
risk: FILES_NEW
params:
- file | file | the name of the file, with its ending
- target | newfile | what to call the copy, with its ending
powershell: Copy-Item -LiteralPath {file} -Destination {target}
---

Nothing is copied over a file that is there.
