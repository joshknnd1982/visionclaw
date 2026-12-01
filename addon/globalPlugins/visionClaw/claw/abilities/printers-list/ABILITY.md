---
name: List the printers
description: Lists the printers that are set up on this computer.
type: system
when: which printers, what printers, printers are set up, printers installed, list printers, list my printers, list the printers
powershell: Get-CimInstance -ClassName Win32_Printer
shows: Name, PortName, WorkOffline
each: {Name}, on {PortName:or}, working offline: {WorkOffline:yesno}
count: printer | printers
none: No printer is set up.
---
