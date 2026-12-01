---
name: Say which processor this is
description: Says the processor's name and how many cores it has.
type: system
when: processor, cpu, how many cores
explicit: yes
powershell: Get-CimInstance -ClassName Win32_Processor
shows: Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed
one: {Name}, {NumberOfCores} cores, {NumberOfLogicalProcessors} logical processors, {MaxClockSpeed} megahertz at most.
---
