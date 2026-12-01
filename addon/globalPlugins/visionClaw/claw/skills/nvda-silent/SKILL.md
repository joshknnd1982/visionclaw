---
name: NVDA stopped talking or acts strangely
description: Finds out why NVDA is quiet or odd in a program, and names the key that most likely fixes it.
when: stopped talking, not talking, silent, no speech, quiet, nvda is not reading, nothing is read, says nothing, sleep mode, acts strangely, behaves strangely
uses: nvda_question, where_am_i, object_facts, nvda_info
log: errors, speech, audio, freezes, add-ons, session
lands: stay
type: repair
---

Name the usual causes, each with its key. Sleep mode for this program is switched with NVDA+shift+s. The speech mode is changed with NVDA+s, and one mode is off. Browse mode and focus mode are switched with NVDA+space. Say which program and control the user is in when that is known. Say only keys that are in the information given or in these sentences.
