---
name: Set the time zone
description: Sets the computer's time zone to the one you name.
type: change
risk: SETTINGS
when: time zone to, set my time zone, set the time zone, change my time zone, change the time zone, switch the time zone
params:
- zone | name | the time zone's name as Windows writes it, such as the names the list of time zones gives | after: zone to, to
powershell: Set-TimeZone -Id {zone}
none: The time zone is now set to {zone}. The clock shows that zone's time from now on.
---

Set-TimeZone with -Id (its parameters were read from this computer's PowerShell on 2026-11-21). The name must be one Windows knows: ask which time zones have a word in the name to hear them. Where Windows refuses the change for this account, VisionClaw says so and nothing is changed. It is not recorded for undo that: set the zone you had before in the same way.
