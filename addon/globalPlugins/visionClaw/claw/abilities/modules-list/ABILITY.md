---
name: List PowerShell's modules
description: Lists the PowerShell modules that are on this computer.
type: tools
when: modules
explicit: yes
powershell: Get-Module -ListAvailable
shows: Name, Version
each: {Name} {Version}
count: module | modules
---
