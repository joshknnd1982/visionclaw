---
name: Say how many files VisionClaw is and how much room they take
description: Counts the files of VisionClaw's own folder, its data included, and says how much room they take together.
type: repair
when: files does visionclaw have, files is visionclaw made, room does visionclaw take, big is visionclaw, large is visionclaw, visionclaw take up, files visionclaw has
params:
- addon | folder | VisionClaw's own folder | here: own addon
powershell: Get-ChildItem -LiteralPath {addon} -Recurse -File | Measure-Object -Property Length -Sum
shows: Count, Sum
one: VisionClaw is {Count} files that take {Sum:size} together, with everything in its data folder: models, guides, notes and logs.
none: VisionClaw's own folder could not be counted.
---

Most of the room is the models. Which models are stored, and removing those no longer used, is asked in plain words or done in the models window, NVDA+Alt+M.
