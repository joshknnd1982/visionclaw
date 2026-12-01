---
name: NVDA inside and out
description: Asks NVDA itself what it has and uses, then asks Windows about NVDA as a program and about the add-on folders on the disk.
when: nvda inside and out, nvda inside and outside, nvda from the outside too, full report on nvda, deep query nvda, deep query of nvda, everything about my nvda
type: query
risk: read
lands: stay
log: errors, add-ons
links:
- inside: recipe nvda_info; words which synthesizer, braille display and add-ons does NVDA use; title ask NVDA what it has and uses
- program: recipe ps_look; words ask windows about nvda itself; title ask Windows about NVDA as a program
- folders: recipe ps_look; words list the add-on folders in nvda's configuration; title list the add-on folders on the disk
---
Say first what NVDA itself reports, then what Windows says about NVDA as a program, then the add-on folders with their versions. Name each add-on exactly as it is written. Say that a folder on the disk does not mean the add-on is running.
