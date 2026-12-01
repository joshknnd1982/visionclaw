---
name: Switch Windows to dark mode
description: Sets programs and Windows itself to the dark colour mode.
type: change
risk: REGISTRY_WRITE
when: turn on dark mode, switch to dark mode, enable dark mode, use dark mode, windows in dark mode, go to dark mode, set dark mode, turn off light mode
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name 'AppsUseLightTheme' -Value 0; Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name 'SystemUsesLightTheme' -Value 0
none: Programs and Windows are now set to the dark mode. Some programs change at once and some only after they are started again.
---

Sets AppsUseLightTheme and SystemUsesLightTheme to 0, which is dark (Microsoft Learn, "Reference for Windows 11 and Windows 10 settings", Personalization, colors, read on 2026-11-21). Nothing changes for speech or braille. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
