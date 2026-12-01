---
name: Say what Windows knows about NVDA itself
description: Says from outside NVDA where NVDA runs from, its file's version, when it was started, its memory and whether it responds.
type: addons
when: nvda itself, nvda running from, nvda runs from, memory does nvda use, nvda from outside, ask windows about nvda, memory is nvda using
powershell: Get-Process -Name 'nvda' -ErrorAction SilentlyContinue | Select-Object -First 1 | ForEach-Object { [pscustomobject]@{ Path = $_.Path; Version = $_.MainModule.FileVersionInfo.ProductVersion; Started = $_.StartTime; Memory = $_.WorkingSet64; Responding = $_.Responding } }
shows: Path, Version, Started, Memory, Responding
one: NVDA is running. Its program file: {Path:or}. The version its file states: {Version:or}. Started on {Started:or}. Memory in use: {Memory:size}. Responding: {Responding:yesno}.
none: Windows found no program called nvda running.
---

This is Windows' view of NVDA as a program. Windows may keep the path and version of NVDA to itself, because NVDA runs with rights of its own. What NVDA has and uses inside (its synthesizer, add-ons, settings and functions) is asked of NVDA itself, in plain words, without PowerShell. VisionClaw never ends or restarts NVDA.
