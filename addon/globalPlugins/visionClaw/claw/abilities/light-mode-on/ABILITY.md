---
name: Switch Windows to light mode
description: Sets programs and Windows itself to the light colour mode.
type: change
risk: REGISTRY_WRITE
when: turn on light mode, switch to light mode, enable light mode, use light mode, windows in light mode, windows to light mode, back to light mode, set light mode, turn off dark mode
wants: windows itself
powershell: Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name 'AppsUseLightTheme' -Value 1; Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name 'SystemUsesLightTheme' -Value 1
none: Programs and Windows are now set to the light mode. Some programs change at once and some only after they are started again.
---

Sets AppsUseLightTheme and SystemUsesLightTheme to 1, which is light (Microsoft Learn, "Reference for Windows 11 and Windows 10 settings", Personalization, colors, read on 2026-11-21). Nothing changes for speech or braille. VisionClaw reads the value back and says what it was and what it is now; say undo that to put it back.
