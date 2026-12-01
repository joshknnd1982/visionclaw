---
name: Search for text in one file
description: Finds the lines of one text file that hold a word or phrase.
type: text
when: say anything about, says anything about, anything about, mention, mentions, the word, grep, search for, look for, find the lines, lines that, contain, contains, does it say, line with, lines with
wants: file
params:
- text | string | the word or words to look for, exactly as the user said them | after: line with, lines with, anything about, about, mention, mentions, mentioning, containing, contains, contain, the word, the text, the phrase, grep for, search for, look for, says, say
- file | file | the name of the file, with its ending
- limit | int 1 to 200 | how many to give at most | default 50; one more
pocket: search_file
native: grep --fixed-strings --ignore-case --line-number --regexp={text} {file}
native lead: Each line begins with its number.
powershell: Select-String -LiteralPath {file} -Pattern {text} -SimpleMatch | Select-Object -First {limit}
shows: LineNumber, Line
each: Line {LineNumber}: {Line}
count: line | lines
none: {file:name} has no line with {text}.
---

Capital and small letters count as the same.
