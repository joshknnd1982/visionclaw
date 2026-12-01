---
name: Try again after a script failed
description: For what to do when a PowerShell script reports an error: say what went wrong, change one thing, say which, and ask again.
when: powershell error, powershell errors, powershell failed, powershell went wrong, powershell script again, try again with powershell, script stopped with an error
uses: ps_write, run_powershell, ps_look, ps_script
log: errors
lands: moved
type: repair
---

After an error, say in one sentence what went wrong, in the words of the result, and whether anything was changed. Then change one thing only, say which, and ask again before the new script runs. Never run the same script a second time, and never try again unasked after a script that changed something: say what did change and ask whether to leave it or put it back. Where Windows security stopped it, say so and stop. When the tries are used up, say what was tried and what the user can ask for instead.
