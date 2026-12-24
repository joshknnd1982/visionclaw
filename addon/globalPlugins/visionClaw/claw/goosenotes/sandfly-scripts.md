# Scripts for the SandFly screen reader on Android

- A SandFly script is one Lua file, for Lua 5.4. You cannot run it here.
- Its first statement is local manifest = { ... } with plain values only. It must have id, name, author, minApiVersion and testedApiVersion; use 10 for both versions. It may have version, description, apps (the packages it works in), permissions and commands.
- Ask only for the permissions the script uses, as a list of words: speech to speak, screen to read the screen, actions to click or focus, events to hear of changes, notifications, clipboard, input, network, dialogs. Never ask for java, passwords or files unless the person asked for exactly that.
- A command the person starts is an entry of commands in the manifest with an id, a title and a gesture or keys, and a function given to sf.onCommand with that id. A gesture is a word such as swipeUpThenRight; keys are written as 'sf+shift+n'.
- A call may take two seconds at most, and a function for speech far less: do no long work in them.
- Every command says what it did with sf.speak, so that nothing happens in silence.
