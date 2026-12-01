---
name: List the power plans
description: Lists the power plans this computer has, with the one in use marked by Windows.
type: system
when: power plans, power schemes, list the power plans, which power plans
powershell: powercfg.exe /list
lead: Windows says, with a star after the plan in use:
none: Windows named no power plan.
---
