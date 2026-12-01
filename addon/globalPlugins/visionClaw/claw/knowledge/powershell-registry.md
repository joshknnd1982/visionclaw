<!-- Written on 2026-11-21 from Microsoft Learn, read that day: about_Registry_Provider
(learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_registry_provider?view=powershell-5.1),
Get-ItemPropertyValue and Set-ItemProperty (.../microsoft.powershell.management/, ?view=powershell-5.1), "Working
with registry entries" (learn.microsoft.com/powershell/scripting/samples/working-with-registry-entries), "Predefined
Keys" (learn.microsoft.com/windows/win32/sysinfo/predefined-keys) and "Registry Virtualization"
(learn.microsoft.com/windows/win32/sysinfo/registry-virtualization). What VisionClaw itself does is from its own
code (claw/psrules.py, claw/psflow.py). In VisionClaw's own words; only names of commands, parameters and keys are
Microsoft's. Every command line shown only looks, and was handed to VisionClaw's checker that day. When it is
brought up to date, read the pages again; write nothing from memory. Each section is short on purpose: one section
is one answer. Nothing may stand between this comment and the first heading but the title. -->
# PowerShell and the registry

## What the registry drives HKCU: and HKLM: are in PowerShell
PowerShell gives the registry as two drives. HKCU: is HKEY_CURRENT_USER, where the preferences of the person who
is signed in are kept. HKLM: is HKEY_LOCAL_MACHINE, which holds settings for the whole computer. A key is written
like a folder, with backslashes, as in HKCU:\Environment.

## What a registry key and a registry value are, in PowerShell's words
Keys are like folders and can hold other keys. The values are not items inside a key: PowerShell treats them as
properties of the key. That is why values are read and set with the commands for properties, Get-ItemProperty,
Get-ItemPropertyValue and Set-ItemProperty.

## How to read one value of the registry with Get-ItemPropertyValue
Get-ItemPropertyValue gives the value of one name under one key, as in:
Get-ItemPropertyValue -LiteralPath 'HKCU:\Environment' -Name 'Path'. Get-ItemProperty with only the key gives all
its values. In plain words, ask VisionClaw with PowerShell for the registry value, its name and its key.

## How Set-ItemProperty sets a value of the registry
Set-ItemProperty sets the value of a name under a key, and makes the name where it is not there yet. It takes the
key, -Name and -Value; -Type says the kind, such as String or DWord, which is a whole number. Setting changes how
Windows or a program behaves, so VisionClaw always asks first.

## What VisionClaw does before and after it changes a registry value
VisionClaw changes single values under HKCU: only. It reads the old value first, names the key and the value in
its question, sets it after your yes, reads it again, and tells you whether it changed. Say: undo that, and the
old value is put back. Keys that start programs, hold passwords or belong to security are refused.

## Why a script cannot change HKLM, the whole computer's part of the registry
HKEY_LOCAL_MACHINE holds settings for every user of the computer, and an ordinary user account has no right to
write most of it: that takes administrator rights. VisionClaw runs nothing as administrator yet, so it reads
there and changes nothing. A setting of your own account is under HKCU.

## How to list the keys below a registry key
Get-ChildItem lists the keys below a key, as it lists the folders in a folder, as in:
Get-ChildItem -LiteralPath 'HKCU:\Software'. That tells which programs keep settings for your account. It only
looks. Keys where passwords or sign-in data are kept are not read by VisionClaw.
