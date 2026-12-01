---
name: Say how the battery is
description: Says how full the battery is and whether it is charging.
type: system
when: battery
explicit: yes
powershell: Get-CimInstance -ClassName Win32_Battery
shows: EstimatedChargeRemaining, BatteryStatus
one: The battery is at {EstimatedChargeRemaining} percent and is {BatteryStatus:battery}.
none: Windows reports no battery.
---
