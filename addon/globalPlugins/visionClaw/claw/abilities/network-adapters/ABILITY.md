---
name: List the network adapters
description: Lists the network adapters and whether each is connected.
type: system
when: network adapters, network adapter, network cards, network card, wifi adapter, ethernet adapter, wireless adapter
powershell: Get-NetAdapter
shows: Name, InterfaceDescription, MediaConnectState
each: {Name}, {InterfaceDescription}, {MediaConnectState:connected}
count: network adapter | network adapters
none: Windows reports no network adapter.
---
