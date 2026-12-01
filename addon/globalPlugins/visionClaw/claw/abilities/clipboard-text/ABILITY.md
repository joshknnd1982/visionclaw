---
name: Read the text on the clipboard with PowerShell
description: Reads the text that is on the clipboard now.
type: text
when: on the clipboard, what's on the clipboard, text on the clipboard, read the clipboard
explicit: yes
risk: CLIPBOARD
powershell: Get-Clipboard -Format Text
lead: The clipboard holds:
none: The clipboard holds no text.
---

Get-Clipboard with -Format (read from this computer's PowerShell on 2026-11-21). The clipboard may hold private text, so this is asked about like everything that is not plain looking. NVDA's own command says the clipboard without PowerShell: NVDA+c.
