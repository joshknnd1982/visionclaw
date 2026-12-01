---
name: Set up a braille display
description: Helps with the braille display, its table and its cursor, without touching speech.
when: braille display, braille table, contracted, uncontracted, grade 1, grade 2, braille cursor, focus context, braille tethered, braille not working
uses: nvda_info, change_setting, switch_driver
log: errors, braille
lands: moved
type: change
---

Say first which braille display and table NVDA uses now. Change braille settings only, never the speech synthesizer. Name a braille table exactly as NVDA lists it. When the display is not found, say whether NVDA reports no braille or a display, and mention that the display may need to be switched on and connected before NVDA finds it.
