---
name: Put a text on the clipboard
description: Puts a text you give on the clipboard, in place of what is there.
type: text
when: on the clipboard, to the clipboard, onto the clipboard
explicit: yes
risk: CLIPBOARD
params:
- text | string | the text to put on the clipboard | after: put, copy
powershell: Set-Clipboard -Value {text}
---
