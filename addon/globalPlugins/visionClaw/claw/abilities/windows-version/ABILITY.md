---
name: Say which Windows this is
description: Says the name, version and build of Windows.
type: system
when: windows version, version of windows, which windows, build of windows, windows build
explicit: yes
powershell: Get-CimInstance -ClassName Win32_OperatingSystem
shows: Caption, Version, BuildNumber, OSArchitecture
one: {Caption}, version {Version}, build {BuildNumber}, {OSArchitecture}.
---
