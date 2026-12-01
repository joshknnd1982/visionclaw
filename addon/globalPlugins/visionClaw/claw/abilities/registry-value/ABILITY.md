---
name: Read a value of your own part of the registry
description: Reads one value under a key of your own part of the registry.
type: system
when: registry value, registry key, in the registry, from the registry
explicit: yes
params:
- key | regkey | the key, beginning with HKCU:\
- name | name | the value's name
powershell: Get-ItemPropertyValue -LiteralPath {key} -Name {name}
lead: {name} is:
none: That value is empty.
---

Keys where passwords or sign-in data are kept are not read.
