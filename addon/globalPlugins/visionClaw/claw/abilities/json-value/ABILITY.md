---
name: Read a value from a JSON file
description: Says what stands under a key of a JSON file.
type: text
when: key say, key in, key of, value of, json, setting in
wants: file
params:
- file | file | the name of the file, with its ending
- key | name | the key, as the user said it; a dot goes down a level
pocket: json_value
powershell: Get-Content -LiteralPath {file} | Out-String | ConvertFrom-Json | Select-Object -ExpandProperty {key}
lead: Under {key} in {file:name}:
none: There is nothing under {key}.
---

PowerShell reads only a key of the top level.
