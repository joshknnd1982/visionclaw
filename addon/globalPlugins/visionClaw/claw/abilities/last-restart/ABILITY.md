---
name: Say when Windows was last started
description: Says when the computer was last started.
type: system
when: been up, uptime, up time, last restarted, last reboot, last rebooted, last started, been on, been running
explicit: yes
powershell: Get-CimInstance -ClassName Win32_OperatingSystem
shows: LastBootUpTime, LocalDateTime
one: Windows was last started on {LastBootUpTime}. It is now {LocalDateTime}.
---
