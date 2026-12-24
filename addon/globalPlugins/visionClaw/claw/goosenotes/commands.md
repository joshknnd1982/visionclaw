# Commands on this computer

- Commands run in Windows PowerShell 5.1, not in bash. Between two commands stands a semicolon: && and || do not work in it.
- List files with Get-ChildItem, read a file with Get-Content, find a word with Select-String -Path and -Pattern. ls, cat, cp, mv and rm take no options of bash such as -la or -rf. Do not count on grep, sed, head, tail, touch or which.
- A program that waits for typing gets it through a pipe: each line in quotes, with commas between them, then | and the command that starts the program.
- Files are written with the tools write and edit, not with a command.
