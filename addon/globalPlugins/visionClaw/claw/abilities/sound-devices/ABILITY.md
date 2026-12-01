---
name: List the sound devices
description: Lists the speakers, headphones and microphones Windows has now.
type: system
when: sound devices, audio devices, speakers and microphones, playback devices, which microphones, sound outputs, audio outputs
powershell: Get-PnpDevice -PresentOnly -Class 'AudioEndpoint'
shows: FriendlyName, Status
each: {FriendlyName}, {Status}
count: sound device | sound devices
none: Windows reports no sound device.
---

VisionClaw only lists them and never turns a sound device on or off with a command.
