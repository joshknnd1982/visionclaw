---
name: List the files of an installed add-on
description: Lists the files of an add-on in NVDA's configuration folder, by a word in the add-on's name, each with its size.
type: addons
when: files of the add-on, files of the addon, files does the add-on, files does the addon, add-on's files, files in the add-on
params:
- addons | folder | NVDA's folder of add-ons | here: nvda addons
- name | contains | the add-on's name, or a word in it | after: add-on, addon
- limit | int 1 to 500 | how many to give at most | default 100; one more
powershell: Get-ChildItem -LiteralPath {addons} -Recurse -File | Where-Object { $_.FullName -like {name} } | Select-Object -First {limit}
shows: FullName, Length
each: {FullName:name}, {Length:size}, in {FullName:dir}
count: file | files
none: No file of an add-on with that in its name was found.
---

Lists every file below NVDA's folder of add-ons whose place has the name in it. The files are only named; none is opened or changed.
