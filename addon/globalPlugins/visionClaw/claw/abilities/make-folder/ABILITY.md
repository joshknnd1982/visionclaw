---
name: Make a folder
description: Makes a new, empty folder in one of your own folders.
type: files
when: make a folder, create a folder, new folder, make a new folder, create a new folder
explicit: yes
risk: FILES_NEW
params:
- folder | newfolder | what to call the new folder
powershell: New-Item -ItemType Directory -Path {folder}
---

Nothing is made where something of that name is already there.
