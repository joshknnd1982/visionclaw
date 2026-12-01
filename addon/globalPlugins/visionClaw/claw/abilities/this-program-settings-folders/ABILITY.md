---
name: Find where the program in front keeps its settings
description: Finds the folders with this program's name in the two places where programs usually keep their settings.
type: accessibility
app type: not windows shell
when: this program keep its settings, this program keeps its settings, this program store its settings, this app keep its settings, this program's settings folder, settings of this program kept
params:
- folders | files | the two places where programs keep settings | here: app settings
- app | contains | which program is in front | here: app
powershell: Get-ChildItem -LiteralPath {folders} -Directory -Filter {app}
shows: FullName, LastWriteTime
each: {FullName}, last changed {LastWriteTime}
count: folder | folders
none: No folder with this program's name is where programs usually keep their settings. It may keep them under its maker's name, beside its own file, or in the registry.
---

Looks in the folders AppData Roaming and AppData Local of your account for folders that have the program's name in theirs. Nothing in them is read or changed. VisionClaw does not change a program's settings file: the kinds of file differ from program to program, and a wrong line can stop a program from starting.
