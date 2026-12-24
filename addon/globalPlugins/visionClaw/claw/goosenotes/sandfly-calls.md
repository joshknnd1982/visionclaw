# SandFly scripts: what a script may call

- Everything is called through the global sf.
- To speak: sf.speak with a text and, where wanted, a table with interrupt, rate, pitch or language. sf.message shows a short message. sf.speech.stop() stops speech.
- The screen: sf.screen.focused() gives the item with the focus. sf.screen.find, sf.screen.findAll and sf.screen.waitFor look for items. sf.app() gives the app in front.
- An item has text, contentDescription, id, className, role and bounds. It is worked with item:click(), item:focus(), item:setText(text) and item:tap().
- To hear of what happens, give a function to sf.onFocus, sf.onNotification, sf.onAppEnter, sf.onAppLeave, sf.onWindowChange or sf.onTextChange. A function given to sf.onSpeech may return another text to be spoken, or false to say nothing.
