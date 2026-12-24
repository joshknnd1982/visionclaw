# JAWS scripts: where the person is, keys and keyboard help

- Where the person is: GetFocus and GetCurrentWindow give a window's handle. GetWindowName, GetWindowClass and GetControlID tell of a window. GetObjectName, GetObjectType, GetObjectValue and GetObjectState tell of the object with the focus. GetAppFileName gives the program's file.
- JAWS calls these by itself where the source has them: AutoStartEvent when the program gets the focus, AutoFinishEvent when it loses it, FocusChangedEvent with the handles of the new and the old window. To keep what JAWS did before, call the function of the same name from inside yours.
- The key map has the program's name and ends in .jkm. Its sections stand in square brackets: Common Keys, Desktop Keys, Laptop Keys. A line is a key, an equals sign and a script's name, as Control+Shift+T=SayTheTime.
- The documentation has the program's name and ends in .jsd. It has one entry for each script, the entries apart by an empty line: a line that begins with a colon, the word script and the script's name; then lines that begin with a colon and Synopsis, Description and Category. JAWS's keyboard help says the synopsis.
