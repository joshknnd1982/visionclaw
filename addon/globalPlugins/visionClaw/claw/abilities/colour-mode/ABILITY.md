---
name: Say whether Windows is in dark or light mode
description: Says whether programs and Windows itself are set to the dark or the light colour mode.
type: system
when: dark mode, light mode, dark or light, colour mode, color mode
wants: windows itself
powershell: Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
shows: AppsUseLightTheme, SystemUsesLightTheme
one: Programs are set to the {AppsUseLightTheme:lightdark} mode and Windows itself to the {SystemUsesLightTheme:lightdark} mode.
---

Read from the values AppsUseLightTheme and SystemUsesLightTheme, where 0 is dark and 1 is light (Microsoft Learn, "Reference for Windows 11 and Windows 10 settings", Personalization, colors, read on 2026-11-21). The mode changes nothing for speech or braille; it matters to someone with some sight, and to a sighted person who helps at the screen.
