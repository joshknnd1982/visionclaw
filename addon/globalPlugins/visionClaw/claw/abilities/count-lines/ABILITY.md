---
name: Count the lines, words and characters of a file
description: Says how many lines, words and characters a text file has.
type: text
when: how many lines, how many words, how many characters, count the lines, count the words, count the characters, word count, line count, number of lines, number of words
wants: file
params:
- file | file | the name of the file, with its ending
pocket: count_text
native: wc --lines --words --chars {file}
native lead: The numbers are lines, words and characters, in that order, then the file's name.
powershell: Get-Content -LiteralPath {file} | Measure-Object -Line -Word -Character
shows: Lines, Words, Characters
one: {file:name} has {Lines} lines, {Words} words and {Characters} characters.
---

PowerShell counts characters without the ends of lines, so its number can be a little smaller than VisionClaw's own.
