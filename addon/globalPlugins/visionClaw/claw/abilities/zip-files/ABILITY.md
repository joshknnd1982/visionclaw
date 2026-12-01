---
name: Pack a folder into a zip file
description: Packs a folder of yours into a new zip file. The folder stays as it is.
type: files
when: zip up, zip the, zip my, compress the folder, compress my, make a zip, into a zip, zip file of, pack up
risk: FILES_NEW
params:
- folder | folder | the name of the folder
- archive | newfile | what to call the zip file
powershell: Compress-Archive -LiteralPath {folder} -DestinationPath {archive}
---

Hidden files are left out by PowerShell, and a file larger than 2 gigabytes cannot be packed. Nothing is written over a zip file that is there.
