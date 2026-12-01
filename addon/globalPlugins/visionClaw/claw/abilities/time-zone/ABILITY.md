---
name: Say the time zone
description: Says which time zone the computer is set to.
type: system
when: time zone, timezone
powershell: Get-TimeZone
shows: Id, DisplayName
one: The time zone is {DisplayName} ({Id}).
---
