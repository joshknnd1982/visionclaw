# Scripts for the SReader screen reader on Android

- A script is one JavaScript file, as for the Backtalk screen reader. You cannot run it.
- The file holds export const manifest = { ... } with id, name and author. It may have version, description, apps, permissions and commands.
- Ask only for the permissions it uses: speech, screen, actions, events, notifications, clipboard, input, network, dialogs.
- Everything is called through the global backtalk. backtalk.speak takes a text and, where wanted, an object with interrupt, rate, pitch or language. backtalk.stopSpeech() stops speech.
- backtalk.screen.focused() gives the node with the focus; backtalk.screen.find, findAll and waitFor look for nodes. A node is worked with node.click(), node.focus(), node.setText(text) and node.tap().
- To hear of what happens, give a function to backtalk.onFocus, backtalk.onNotification, backtalk.onAppEnter or backtalk.onTextChange.
- A command is an entry of commands in the manifest with an id, a title and a gesture or keys such as 'backtalk+u', and a function given to backtalk.onCommand with that id.
- There is no file system and no require. Every command says what it did with backtalk.speak.
