---
name: Say which BIOS this is
description: Says the maker, version and date of the computer's BIOS.
type: system
when: bios, firmware version, uefi version
powershell: Get-CimInstance -ClassName Win32_BIOS
shows: Manufacturer, SMBIOSBIOSVersion, ReleaseDate
one: The BIOS is by {Manufacturer}, version {SMBIOSBIOSVersion}, of {ReleaseDate}.
---
