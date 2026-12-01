---
name: Name the programs that have network connections open
description: Names the programs that have a connection to another computer open right now.
type: system
when: using the network, uses the network, using my network, on the network right now, network connections open, programs are online, using the internet right now
powershell: Get-NetTCPConnection -State Established | Select-Object -Property OwningProcess -Unique | ForEach-Object { Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue } | Sort-Object -Property ProcessName -Unique
shows: ProcessName, Id
each: {ProcessName}
count: program with a connection open | programs with a connection open
none: Windows named no program with a connection open.
---

Get-NetTCPConnection with -State (read from this computer's PowerShell on 2026-11-21). It says which programs hold a connection, not how much they send; nothing goes online for it. A name such as svchost is Windows itself.
