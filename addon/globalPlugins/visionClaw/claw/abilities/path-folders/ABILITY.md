---
name: List the folders on the PATH
description: Lists the folders Windows looks through for a command, one to a line.
type: system
when: path variable, on my path, in my path, the path environment, folders on the path, path folders
powershell: [Environment]::GetEnvironmentVariable('Path').Split(';')
lead: The folders on your PATH:
none: The PATH is empty.
---
