---
name: Say whether one service is running
description: Says whether a service is running and how it starts.
type: system
when: service running, service stopped, service is, state of the service, status of the service, service doing, service started
wants: word service
params:
- name | contains | the service's name or a part of it, without the word service | before: service
powershell: Get-Service -DisplayName {name}
shows: Name, DisplayName, Status, StartType
each: {DisplayName} ({Name}) is {Status}; it starts {StartType}
none: No service has {name} in its name.
---
