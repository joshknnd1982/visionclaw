---
name: Change a setting safely
description: Reads an NVDA setting as it is, changes it after asking you, reads it back to see that it changed, and says how to put it back.
when: and read it back to me, and read it back, read it back, and check that it changed, check that it changed, make sure it changed, and verify that it changed, change it safely
type: change
risk: change
lands: stay
log: settings, errors
links:
- before: tool find_setting; words {rest}; title read the setting as it is now; writes old; quiet
- change: recipe change_setting; words {rest}; title change the setting, after asking you
- after: tool find_setting; words {rest}; title read the setting back; needs change; verify differs old; quiet; says VisionClaw read the setting again afterwards, and it has changed. To put it back, say: undo that.
---
Say settings by the names NVDA gives them.
