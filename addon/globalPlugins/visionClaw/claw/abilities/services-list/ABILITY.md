---
name: List the services that are running or stopped
description: Lists Windows' services that are running, or those that are stopped.
type: system
when: services are running, running services, which services, list services, list the services, stopped services, services that are, services running, list of services
wants: word services
params:
- status | one of Running, Stopped | running or stopped | default Running
powershell: Get-Service | Where-Object -Property Status -EQ -Value {status}
shows: Name, DisplayName, Status
each: {DisplayName} ({Name})
count: service | services
none: No service is in that state.
---
