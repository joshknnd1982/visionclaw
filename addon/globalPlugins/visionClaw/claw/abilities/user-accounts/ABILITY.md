---
name: List the accounts on this computer
description: Lists the accounts of this computer and whether each is turned on.
type: system
when: user accounts, accounts on this computer, local users, which users, local accounts
powershell: Get-LocalUser
shows: Name, Enabled
each: {Name}, turned on: {Enabled:yesno}
count: account | accounts
---
