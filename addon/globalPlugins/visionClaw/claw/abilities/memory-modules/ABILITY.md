---
name: List the memory modules
description: Lists the memory modules that are in the computer, with the size of each.
type: system
when: memory modules, ram sticks, ram modules, sticks of ram, memory sticks, how many sticks, memory slots
powershell: Get-CimInstance -ClassName Win32_PhysicalMemory
shows: Capacity, Manufacturer
each: A module of {Capacity:size} by {Manufacturer:or}
count: memory module | memory modules
none: Windows reports no memory modules.
---
