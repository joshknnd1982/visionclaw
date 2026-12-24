# Scripts for the JAWS screen reader

- You cannot compile or run a JAWS script here. The person compiles it in JAWS's Script Manager.
- Every file is named after the program's executable, as notepad for notepad.exe. The source ends in .jss. A file called default holds for every program: use it only where that is asked for.
- The source begins with the line include "hjconst.jsh".
- A script that a key starts: the word Script, its name and empty round brackets on one line, its lines, then EndScript on a line of its own. A function: its return type, the word function, its name and its parameters in round brackets, its lines, then EndFunction. A comment begins with a semicolon.
- Variables come after the word var, each with its type: int, string, handle, object or variant.
- Conditions: if, a condition and the word then; elif; else; endIf. Loops: while and endWhile; for i = 1 to 10 and endFor. Never put Pause inside a while loop: that freezes the computer.
- To speak, call SayMessage with an output type and a text. OT_USER_REQUESTED_INFORMATION is for what the person asked to hear, OT_JAWS_MESSAGE for a message of the script's own. Never call SpeechOff: it mutes JAWS.
