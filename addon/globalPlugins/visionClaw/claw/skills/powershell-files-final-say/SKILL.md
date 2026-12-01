---
name: Files changed by a script: your final say
description: For a PowerShell script that makes, changes, moves or renames files: every file is named before, nothing is written over or deleted for good, and the user decides.
when: powershell to rename, powershell to move, powershell to copy, script that renames, script that moves, script that copies, which files will it change, what files will it change
uses: run_powershell, ps_write, ps_script, ps_look
log: errors
lands: moved
type: guard
---

Before a script touches files, name each file and folder it would make, change, move or rename, by its name and its folder, and say how many there are. It works only in the user's own folders; nothing is written over, a copy is kept before a file is changed, and nothing is deleted for good: deleting is asked for in words and goes to the Recycle Bin. Nothing happens before the user says yes. Afterwards say what really changed, looked at again, and that undo that puts it back.
