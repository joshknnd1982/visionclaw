---
name: List the sections of NVDA's settings file
description: Lists the names of the sections in NVDA's settings file, without any of the values.
type: addons
when: sections of nvda's settings file, sections does nvda's settings file, nvda's settings file, sections of nvda.ini, nvda.ini have, sections nvda.ini
params:
- ini | file | NVDA's settings file | here: nvda settings file
powershell: Select-String -LiteralPath {ini} -Pattern '^\s*\[+[^\]]+\]+\s*$'
shows: Line
each: {Line}
count: section | sections
none: NVDA's settings file has no sections, as when no setting was ever changed.
---

Reads only the lines of nvda.ini that name a section, in square brackets; a section inside another has two pairs. No value is read, so nothing that an add-on keeps there, such as a key for a remote connection, is said. To hear or change a setting, ask in plain words: NVDA itself is asked, not the file.
