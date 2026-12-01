---
name: Say how keys repeat when held down
description: Says how fast a key repeats while it is held down and how long Windows waits before it starts repeating.
type: system
when: keys repeat, key repeat, keyboard repeat, repeat rate, repeat delay, keyboard repeat delay
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Control Panel\Keyboard'
shows: KeyboardSpeed, KeyboardDelay
one: The repeat rate is {KeyboardSpeed}, on a scale from 0, the slowest, to 31, the fastest. The delay before a held key starts to repeat is {KeyboardDelay}, on a scale from 0, the shortest, to 3, the longest.
---

Read from the values KeyboardSpeed and KeyboardDelay: seen on this project's development computer on 2026-11-21, where they were 31 and 0, the same as Windows itself reported (SystemParametersInfo, Microsoft Learn, which gives the scales: 0 is about 2.5 repeats a second and 31 about 30; a delay of 0 is about a quarter of a second and 3 about one second). A long delay helps where keys repeat before you let go.
