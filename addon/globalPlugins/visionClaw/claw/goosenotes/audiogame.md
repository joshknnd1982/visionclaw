# A game played by ear

- The player sees nothing: everything is told by speech and by sound, and worked with the keyboard alone.
- Make one window with wxPython, a wx.Frame with a wx.Panel, and bind wx.EVT_CHAR_HOOK on the frame to read the keys: the arrow keys, Space, Enter and Escape.
- Say what happens with speech.say(text), in short sentences: the rules at the start and again with the key H, the score with the key S.
- Make every sound once, when the program starts: gamesound.tone(pitch, seconds), gamesound.sweep(first pitch, last pitch, seconds), gamesound.noise(seconds).
- Tell where a thing is by its sound: gamesound.play(sound, pan=x), where x goes from -1.0 at the left ear to 1.0 at the right.
- Give each event a sound of its own, and say it too.
- Let the game move with a wx.Timer bound to wx.EVT_TIMER, never with time.sleep or a loop that waits. Begin slowly.
