---
name: List the time zones Windows knows
description: Lists the time zones Windows knows, all of them or those with a word in their name, each with the name to say when setting it.
type: system
when: time zones have, time zones with, which time zones, list the time zones, list time zones, time zones that, available time zones
wants: word zones
params:
- text | contains | a word that is in the zone's name | optional; after: have, with, containing, contain, called, named
powershell: Get-TimeZone -ListAvailable | Where-Object { $_.DisplayName -like {text} -or $_.Id -like {text} }
shows: Id, DisplayName
each: {Id}: {DisplayName}
count: time zone | time zones
none: Windows knows no time zone with that in its name.
---

Get-TimeZone with -ListAvailable (its parameters were read from this computer's PowerShell on 2026-11-21, which listed 144 zones). The first name on each line is the one to say when setting the zone.
