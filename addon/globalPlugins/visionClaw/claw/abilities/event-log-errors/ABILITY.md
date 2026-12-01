---
name: Read the latest errors of Windows' event log
description: Reads the latest errors from Windows' System or Application event log.
type: system
when: event log, event viewer, errors in the log, system log, application log, windows errors, event logs
params:
- log | one of System, Application | which log | default System
- count | int 1 to 500 | how many | default 10
powershell: Get-WinEvent -FilterHashtable @{LogName={log}; Level=2} -MaxEvents {count}
shows: TimeCreated, ProviderName, Id, Message
each: {TimeCreated}, {ProviderName}, event {Id}: {Message}
count: error | errors
none: That log has no errors.
---
