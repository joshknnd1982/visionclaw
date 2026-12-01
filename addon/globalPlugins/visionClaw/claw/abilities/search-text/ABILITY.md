---
name: Search for text in the files of a folder
description: Finds the lines that hold a word or phrase in the files of a folder and of the folders below it.
type: text
when: lines that mention, files mention, mention, mentions, the word, have the word, grep, grep for, search inside, search in the files, search for the text, find the text, look for the word, containing the word, which files have, which files contain, which files say, line with, lines with
wants: folder
params:
- text | string | the word or words to look for, exactly as the user said them | after: line with, lines with, mention, mentions, mentioning, containing, contains, contain, the word, the text, the phrase, grep for, grep, search for, look for, say, says
- folder | folder | the name of the folder
- files | pattern | which files, as a kind of file | default *
- limit | int 1 to 200 | how many to give at most | default 50; one more
- paths | files | the files, which plain code names one by one
pocket: search_text
native: grep --fixed-strings --ignore-case --line-number --with-filename --binary-files=without-match --regexp={text} {paths}
native lead: Each line is the file's name, the line's number and the line.
powershell: Select-String -LiteralPath {paths} -Pattern {text} -SimpleMatch | Select-Object -First {limit}
shows: Path, LineNumber, Line
each: {Path:name}, line {LineNumber}: {Line}
count: line | lines
none: No line in those files has {text}.
---

Capital and small letters count as the same. Files that are not text are left out. VisionClaw's own search reads files written as UTF-8 or in Windows' own way; PowerShell is handed every file by its name, at most 300. Where you say to use grep and grep is on this computer, grep is handed the same files and its own lines are said as it writes them.
