---
name: NVDA's own folders and files, from outside
description: For facts about NVDA that a command reads from outside: where it runs from, its version, the add-on folders and their manifests, the sections of its settings file.
when: deep query nvda, nvda from outside, nvda from the outside, nvda inside and out, nvda's configuration folder, addon folders, add-on manifests, manifests, sections of nvda's settings file, nvda's profile files
uses: ps_look, nvda_info, audit_nvda, inside_nvda
log: errors
lands: stay
type: query
---

What NVDA is, does and has inside is asked of the running NVDA itself. A command adds only the outside: the folder NVDA runs from, its version and memory, the add-on folders with the name and version each manifest gives, the names of the sections of its settings file, and its profile files. Say add-on names exactly as written. Values of settings are not read this way, and nothing in NVDA's folders is ever written, installed, removed, turned on or off. Say which facts are from outside and which from NVDA itself.
