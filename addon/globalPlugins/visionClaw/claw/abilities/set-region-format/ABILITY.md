---
name: Set the regional format
description: Sets how Windows writes dates, times and numbers, by a language and country code such as en-GB.
type: change
risk: SETTINGS
when: regional format to, region format to, set the regional format, change the regional format, set the region format, date format to
params:
- culture | name | the code of the language and country, two letters, a hyphen, two letters | after: format to, to
powershell: Set-Culture -CultureInfo {culture}
none: The regional format is now set to {culture}. Programs use it once they are started again.
---

Set-Culture with -CultureInfo (its parameters were read from this computer's PowerShell on 2026-11-21). It changes how dates and numbers are written, and so how NVDA reads them; it does not change the language of Windows or of NVDA. It is not recorded for undo that: set the format you had before in the same way.
