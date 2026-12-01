---
name: Say how the mouse is set
description: Says whether the mouse buttons are swapped and how fast the pointer is set.
type: system
when: mouse buttons swapped, mouse pointer set, mouse pointer speed, mouse speed, mouse settings, swap mouse buttons, fast is my mouse, mouse set up
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Control Panel\Mouse'
shows: SwapMouseButtons, MouseSensitivity
one: The mouse buttons are {SwapMouseButtons:swapped}. The pointer speed is {MouseSensitivity}, on a scale from 1, the slowest, to 20.
---

Read from the values SwapMouseButtons and MouseSensitivity: seen on this project's development computer on 2026-11-21, where they were 0 and 10 and Windows itself reported the buttons as not swapped and the speed as 10 (GetSystemMetrics and SystemParametersInfo, Microsoft Learn). They say what is stored, which is what Windows uses from the next sign-in.
