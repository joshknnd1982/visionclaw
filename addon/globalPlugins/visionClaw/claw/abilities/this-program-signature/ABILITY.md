---
name: Say whether the program in front is signed
description: Says whether the file of the program in front carries a digital signature, whether Windows accepts it, and who signed it.
type: accessibility
app type: not windows shell
when: this program signed, signed this program, this app signed, signed this app, signature of this program, this program's signature
params:
- app | name | which program is in front | here: app
powershell: Get-Process -Name {app} -ErrorAction SilentlyContinue | Select-Object -First 1 | ForEach-Object { Get-AuthenticodeSignature -LiteralPath $_.Path } | Select-Object -Property Status, StatusMessage, @{ Name = 'Signer'; Expression = { $_.SignerCertificate.Subject } }
shows: Status, StatusMessage, Signer
one: Windows says of this program's file: {Status}. {StatusMessage} Signed by: {Signer:or}.
none: Windows gave nothing for the program in front.
---

Get-AuthenticodeSignature with -LiteralPath (read from this computer's PowerShell on 2026-11-21). A signature says who published the file and that it was not changed since; it does not say that a program is safe or accessible.
