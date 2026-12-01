---
name: Say the power plan
description: Says which power plan Windows uses now.
type: system
when: power plan, power scheme
powershell: powercfg.exe /getactivescheme
lead: Windows says:
none: Windows named no power plan.
---
