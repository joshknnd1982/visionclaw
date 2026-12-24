# Windows made with Windows Forms

- Main has the attribute STAThread, calls Application.EnableVisualStyles, and ends with Application.Run and the form.
- A label gives its name to the control that comes right after it in the tab order, so set TabIndex on both, one after the other.
- A clock is a System.Windows.Forms.Timer: its Tick comes on the window's own thread, and its Interval is in thousandths of a second.
- Never wait in a window with Thread.Sleep. Long work goes into a BackgroundWorker or a thread, which changes a control only through Invoke.
- Turn typed text into a number with int.TryParse, and say so where it is no number.
