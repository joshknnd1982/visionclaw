---
name: List NVDA's add-on folders with their versions
description: Lists the add-ons that are in NVDA's configuration folder on the disk, each with the version its own file states.
type: addons
when: add-on folders, addon folders, add-ons on disk, add-ons on the disk, add-ons in nvda's configuration, add-on folders in nvda
params:
- manifests | files | every add-on's own file of facts | here: nvda manifests
powershell: Select-String -Path {manifests} -Pattern '^\s*version\s*=\s*"?([^"]*?)"?\s*$' | ForEach-Object { [pscustomobject]@{ Path = $_.Path; Version = $_.Matches[0].Groups[1].Value } }
shows: Path, Version
each: {Path:folder}, version {Version}
count: add-on folder | add-on folders
none: No add-on folder with a file of facts was found in NVDA's configuration folder.
---

Reads the line that states the version in each add-on's manifest.ini, in the folder addons of NVDA's configuration folder (seen on this project's development computer on 2026-11-21), and keeps only the version itself, without the quotes some manifests put around it. Each add-on is said as its folder's name and its version, as in "Access8Math, version 5.0"; found inside NVDA on 2026-11-25, the line was said raw before ("version = 5.0"). A folder is there also for an add-on that is turned off or waits for a restart of NVDA: which add-ons are running is asked of NVDA itself, in plain words. Nothing is changed: VisionClaw never installs, removes, turns on or turns off an add-on.
