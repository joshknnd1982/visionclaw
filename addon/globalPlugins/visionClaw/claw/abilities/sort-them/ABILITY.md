---
name: Sort what was found
description: Puts the things the ability before it found in order by one of their columns.
type: query
params:
- by | field | the column to sort by
- descending | switch -Descending | the largest or latest first | after: descending, biggest first, largest first, newest first, highest first, latest first, in reverse
pocket: st_sort
stage: Sort-Object -Property {by} {descending}
---
