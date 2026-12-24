# Programs in PowerShell

- Write for Windows PowerShell 5.1: no ?: and no ??, no && between commands, no ForEach-Object -Parallel.
- param stands at the very top of the file. Ask with Read-Host, and turn typing into a number with [int]::TryParse.
- Files are read and written with -Encoding UTF8.
- A window comes from Add-Type -AssemblyName System.Windows.Forms, and is shown with ShowDialog.
- An error that must be caught in try needs -ErrorAction Stop on the command.
