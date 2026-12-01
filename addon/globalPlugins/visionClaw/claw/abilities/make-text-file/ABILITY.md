---
name: Make a text file
description: Makes a new text file with a text you give, in one of your own folders.
type: files
when: make a text file, create a text file, new text file, write a file, make a file, create a file
explicit: yes
risk: FILES_NEW
params:
- text | string | the text to put into the file | after: that says, saying, with the text, containing, with the line
- file | newfile | what to call the new file, with its ending
powershell: {text} | Out-File -LiteralPath {file} -Encoding utf8 -Width 32000 -NoClobber
---

The file is written as UTF-8. Nothing is written over a file that is there.
