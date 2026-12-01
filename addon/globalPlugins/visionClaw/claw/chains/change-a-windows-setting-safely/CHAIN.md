---
name: Change a Windows setting safely
description: Reads a setting of Windows as it is, changes it after asking you, reads it back to see that it changed, and says how to put it back.
when: and read it back to me, and read it back, read it back, and check that it changed, check that it changed, make sure it changed, and make sure it changed, and verify that it changed, change it safely
inputs: windows setting
type: change
risk: change
lands: stay
log: errors
links:
- before: recipe ps_look; words {rest}; title read the setting as it is now; writes old; quiet
- change: recipe run_powershell; words {rest}; title change the setting, after asking you
- after: recipe ps_look; words {rest}; title read the setting back; needs change; verify differs old; quiet; says VisionClaw read the setting again afterwards, and it has changed. To put it back, say: undo that.
---
Say the setting in plain words and what it is now. Say when the change is in force only after signing in again or after a program is opened again.
