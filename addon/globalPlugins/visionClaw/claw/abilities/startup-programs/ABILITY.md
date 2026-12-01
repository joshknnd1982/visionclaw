---
name: List what starts with Windows
description: Lists the programs that start by themselves when you sign in to Windows.
type: system
when: start by themselves, start with windows, startup programs, start-up programs, run at startup, starts when windows starts, start automatically, when windows starts, when i sign in, at startup
powershell: Get-CimInstance -ClassName Win32_StartupCommand
shows: Name, Command, Location
each: {Name}: {Command}
count: program starts with Windows | programs start with Windows
none: Windows reports nothing that starts by itself.
---

VisionClaw only lists them. Turning one off is done in Windows Settings, under Apps, Startup.
