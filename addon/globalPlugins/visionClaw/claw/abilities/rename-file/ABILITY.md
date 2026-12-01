---
name: Rename a file
description: Gives a file of yours another name.
type: files
when: rename
wants: file
explicit: yes
risk: FILES_CHANGE
params:
- file | file | the name of the file, with its ending
- name | name | the new name, with its ending | after: to, as
powershell: Rename-Item -LiteralPath {file} -NewName {name}
---

PowerShell does not rename over a file that is there.
