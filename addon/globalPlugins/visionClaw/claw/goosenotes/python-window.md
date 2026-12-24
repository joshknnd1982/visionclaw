# Windows made with wxPython

- The frame holds one wx.Panel. Every control and every StaticText is made on that panel, as in wx.Button(panel, label="&Start"), never on self: then Tab moves between them. The sizer belongs to the panel: panel.SetSizer(sizer).
- Right before each field stands its label, a wx.StaticText. A field to type in begins empty, and no message is ever put into it.
- A field that shows results is wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY). There is no argument readonly or multiline, and a field without wx.TE_MULTILINE holds one line.
- What was wrong with the input is said in a wx.MessageBox.
- Make every control before a line uses it, such as Bind, SetFocus or Disable.
- The text of a wx.TextCtrl is changed with SetValue, that of a wx.StaticText or wx.Button with SetLabel. Each wants a text, so a number goes through str(). Borders in a sizer are whole numbers.
- A number is best asked for with a wx.SpinCtrl, whose GetValue gives a whole number.
- A clock is made once in the frame: self.timer = wx.Timer(self) and self.Bind(wx.EVT_TIMER, self.onTick, self.timer). self.timer.Start(1000) begins it, a tick each second, and self.timer.Stop() ends it. No thread is needed for it.
- Never wait in a window with time.sleep or a loop.
- Act on a button or Enter, never on each letter that is typed. After every button one field, whose first line says all that came out, gets the focus with SetFocus. A clock never moves the focus.
- Nobody sees what print writes, and nobody can type into input().
- An & in a label gives it the key Alt and the letter after it.
