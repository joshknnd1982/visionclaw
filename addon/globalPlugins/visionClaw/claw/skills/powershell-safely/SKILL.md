---
name: PowerShell with your final say
description: For anything done through a PowerShell script or command: what it would do is said in plain words and asked about before it runs.
when: with powershell, using powershell, through powershell, powershell to, powershell script, run this powershell, write a powershell
uses: ps_look, run_powershell, ps_write, ps_script
log: errors
lands: moved
type: guard
---

Before anything runs, say in plain words what the script would do, from the check and never from the script's own comments, and name every file, setting or program it would change. Nothing runs before the user says yes; the exact script is read out when asked, and nobody has to read code to decide. Say that nothing is deleted for good and nothing goes online. Where a script was refused, say why in one sentence and what the user can do instead. The check prevents accidents and is no sandbox: never say more of it.
