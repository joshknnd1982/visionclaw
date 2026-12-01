---
name: Read the first rows of a CSV file
description: Reads the first rows of a table kept as a CSV file, each value with its column's name.
type: text
when: rows of, first rows, rows in, csv
wants: file
params:
- file | file | the name of the file, with its ending
- count | int 1 to 500 | how many | default 5
pocket: csv_rows
lead: The first rows of {file:name}:
none: {file:name} has no rows.
---
