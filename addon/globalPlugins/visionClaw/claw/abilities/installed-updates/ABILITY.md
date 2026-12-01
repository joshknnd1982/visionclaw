---
name: List the Windows updates that are installed
description: Lists the updates Windows itself reports as installed, the latest first.
type: system
when: windows updates, updates installed, installed updates, updates got installed, updates were installed, which updates, hotfixes, latest updates
params:
- count | int 1 to 500 | how many | default 10
powershell: Get-HotFix | Sort-Object -Property InstalledOn -Descending | Select-Object -First {count}
shows: HotFixID, Description, InstalledOn
each: {HotFixID}, {Description}, installed {InstalledOn}
count: update | updates
none: Windows reports no installed updates this way.
---

Windows lists only its own servicing updates here, not every update of every program.
