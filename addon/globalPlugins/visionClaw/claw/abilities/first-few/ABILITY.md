---
name: Keep only the first few
description: Keeps only the first few of the things the ability before it found.
type: query
params:
- count | int 1 to 500 | how many | default 10
pocket: st_first
stage: Select-Object -First {count}
---
