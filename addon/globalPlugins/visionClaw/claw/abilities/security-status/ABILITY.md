---
name: Say whether Windows' virus protection is on
description: Says whether Windows Defender's antivirus and its real-time protection are on, and when its definitions were updated.
type: system
when: defender, real time protection, real-time protection, antivirus on, virus protection, antivirus status
powershell: Get-MpComputerStatus
shows: AntivirusEnabled, RealTimeProtectionEnabled, AntivirusSignatureLastUpdated
one: Windows Defender's antivirus is on: {AntivirusEnabled:yesno}. Real-time protection is on: {RealTimeProtectionEnabled:yesno}. Its definitions were last updated on {AntivirusSignatureLastUpdated}.
none: Windows Defender gave no answer; another antivirus program may be in charge.
---

VisionClaw only reads this and never changes a security setting.
