---
name: Keep only what has a text in it
description: Keeps only those of the things found that have a text in one of their columns.
type: query
params:
- field | field | the column to look in
- text | contains | the text it must have | after: contain, contains, containing, mention, mentions, named, called, with
pocket: st_match
stage: Where-Object -Property {field} -Like -Value {text}
---
