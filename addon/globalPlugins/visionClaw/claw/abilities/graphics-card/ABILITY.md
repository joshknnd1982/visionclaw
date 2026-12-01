---
name: Say which graphics card this is
description: Names the graphics adapters, with the driver's version.
type: system
when: graphics card, video card, which gpu, what gpu, gpu do i have, gpu does, graphics adapter, graphics driver, display adapter, graphics chip
powershell: Get-CimInstance -ClassName Win32_VideoController
shows: Name, DriverVersion, VideoModeDescription
each: {Name}, driver version {DriverVersion}, showing {VideoModeDescription:or}
count: graphics adapter | graphics adapters
none: Windows reports no graphics adapter.
---
