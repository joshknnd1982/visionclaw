---
name: Say what Windows knows about the program in front
description: Says which file the program in front runs from, who made it, its version and when it was started.
type: accessibility
app type: not windows shell
when: this program running from, this program installed, who made this program, file is this program, this program's file, version is its file, this app running from, this app installed
params:
- app | name | which program is in front | here: app
powershell: Get-Process -Name {app} -ErrorAction SilentlyContinue | Select-Object -First 1 | ForEach-Object { [pscustomobject]@{ Path = $_.Path; Company = $_.MainModule.FileVersionInfo.CompanyName; Product = $_.MainModule.FileVersionInfo.ProductName; Version = $_.MainModule.FileVersionInfo.FileVersion; Started = $_.StartTime } }
shows: Path, Company, Product, Version, Started
one: This program runs from {Path:or}. Its file says it is {Product:or}, version {Version:or}, by {Company:or}. It was started on {Started:or}.
none: Windows gave nothing for the program in front.
---

This is what Windows says about the program's file, from outside NVDA. It helps when looking up why a program is hard to use: its maker and version are what to search or report with.
