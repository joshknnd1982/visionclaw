---
name: Say this computer's network addresses
description: Lists this computer's IPv4 addresses on its own networks.
type: system
when: ip address, ip addresses, network address
explicit: yes
powershell: Get-NetIPAddress -AddressFamily IPv4
shows: InterfaceAlias, IPAddress
each: {InterfaceAlias}: {IPAddress}
count: address | addresses
---
