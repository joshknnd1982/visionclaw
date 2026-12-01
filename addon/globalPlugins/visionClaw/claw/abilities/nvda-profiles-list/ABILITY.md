---
name: List NVDA's configuration profile files
description: Lists the files of NVDA's configuration profiles on the disk, with when each was last changed.
type: addons
when: profile files, profiles on disk, profiles on the disk, profile files in nvda, configuration profile files, profile files does nvda
params:
- profiles | folder | NVDA's folder of profiles | here: nvda profiles
powershell: Get-ChildItem -LiteralPath {profiles} -File
shows: Name, LastWriteTime
each: {Name}, last changed {LastWriteTime}
count: profile file | profile files
none: NVDA has no configuration profile files.
---

Each file in the folder profiles of NVDA's configuration folder is one configuration profile, named after it. Which profile is in use now is asked of NVDA itself, in plain words.
