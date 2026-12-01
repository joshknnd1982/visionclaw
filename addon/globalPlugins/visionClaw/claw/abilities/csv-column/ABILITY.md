---
name: Read one column of a CSV file
description: Reads the values of one column of a table kept as a CSV file, by the column's name or number, as cut does. The file is not changed.
type: text
when: the column, column of, a column called, column named, values in the column, values of the column
wants: file
params:
- file | file | the name of the file, with its ending
- column | name | the column's name as the first row writes it, or its number | after: column called, column named, the column; before: column of, column in, column from
pocket: columns
lead: The column {column} of {file:name}:
none: The column {column} of {file:name} is empty.
---

VisionClaw's own pocket tool only: a column is found by the name the table's first row gives it, without regard to case,
or by its number counted from 1; a column that is not there is said with the columns that are. Only reads.
