---
name: Say how large VisionClaw's own log files are
description: Lists VisionClaw's own log files with their sizes and when each was last written.
type: repair
when: your own log files, visionclaw's own log files, visionclaw's log files, your log files, size of your logs, big are your logs, large are your logs
params:
- logs | folder | VisionClaw's folder of logs | here: own logs
powershell: Get-ChildItem -LiteralPath {logs} -File
shows: Name, Length, LastWriteTime
each: {Name}, {Length:size}, last written {LastWriteTime}
count: log file | log files
none: VisionClaw has no log files, as when its log is turned off.
---

Only the files' names, sizes and dates are read, not what is in them. To hear what went wrong, ask what went wrong in your own log: plain code reads the log then. The log is a file on this computer and is never sent anywhere.
