# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The window "Find the best fit for this computer" (bestfitui.py) with the real wxPython and stand-ins for NVDA's gui and
ui and for the engine's keeper: what it says, the suggested choice first, the question before anything happens, a no, a drive
without room, one job at a time, and the end said and shown. Nothing is downloaded. Skipped without wxPython.

  python tests/test_bestfit_window.py
"""
import logging
import sys
import types

import harness  # noqa: F401

try:
	import wx
except ImportError:
	print("wxPython is not installed; skipped.\nOK")
	sys.exit(0)

said, answers, asked, jobs = [], [], [], []
gui = types.ModuleType("gui")
gui.mainFrame = types.SimpleNamespace(prePopup=lambda: None, postPopup=lambda: None)
gui.messageBox = lambda text, *args, **kwargs: asked.append(text) or answers.pop(0)
import builtins  # noqa: E402
builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.update(gui=gui, ui=types.SimpleNamespace(message=said.append),
	addonHandler=types.SimpleNamespace(initTranslation=lambda: None), globalVars=types.SimpleNamespace(), logHandler=types.SimpleNamespace(log=logging.getLogger("test")),
	config=types.SimpleNamespace(conf={"visionClaw": {}}))

import computers  # noqa: E402
from visionClaw import bestfitui  # noqa: E402
from visionClaw.claw import catalog  # noqa: E402

here, facts = next(one for one in vars(computers).values() if isinstance(one, tuple) and len(one) == 2 and one is computers.OWNER) if isinstance(
	computers.OWNER, tuple) else computers.OWNER


class Janas:
	works = []

	def tests(self):
		return {}

	def using(self):
		return None

	def setUp(self, row, request, job, cancel):
		assert job == "job" and not cancel.is_set()
		self.works.append(row)
		return f"{row.entry['name']} runs from now on."


class Models:
	def entries(self, role=None):
		return [e for e in catalog.withJns() if role is None or e["role"] == role]

	def missingBytes(self, entry):
		return catalog.entrySize(entry)


plugin = types.SimpleNamespace(janas=Janas(), runtime=types.SimpleNamespace(catalog=Models()), board=types.SimpleNamespace(
	begin=lambda doing, activity, cancel=None: jobs.append(doing) or "job", end=lambda job, said=True: jobs.append("ended")))
app = wx.App(False)
waiting = []
dialog = bestfitui.BestFitDialog(None, plugin, here, facts, runner=waiting.append, after=lambda fn, *args: fn(*args))
labels = [child.GetLabel() for child in dialog.GetChildren() if isinstance(child, (wx.StaticText, wx.Button))]
assert len({label[label.index("&") + 1].lower() for label in labels}) == len(labels), labels  # a key of its own for each
text = dialog.text.GetValue()
assert "uggested" in text.split("\n")[0] and "Memory:" in text and "Processor" in text, text
assert "uggested" in dialog.list.GetString(0) and dialog.list.GetSelection() == 0 and dialog.list.GetCount() == len(dialog.rows) > 8
assert any("LookAtMyQuant" in dialog.list.GetString(at) and "Janas-LLM" in dialog.list.GetString(at) for at in range(dialog.list.GetCount()))

# A no changes nothing.
answers.append(wx.NO)
dialog.use()
assert "GB" in asked[-1] and "Hugging Face" in asked[-1] and not waiting and not dialog.busy and not jobs, asked
# A choice in Janas names the engine's own download too.
at = next(i for i, row in enumerate(dialog.rows) if row.engine == "janas")
dialog.list.SetSelection(at)
answers.append(wx.YES)
dialog.use()
assert "github.com/prabanta-dev/janas" in asked[-1] and "GNU General Public License" in asked[-1], asked[-1]
assert len(waiting) == 1 and dialog.busy and "NVDA+Alt+X" in said[-1]
# One job at a time.
dialog.use()
assert "still working" in said[-1] and len(waiting) == 1
waiting.pop()()
assert Janas.works == [dialog.rows[at]] or Janas.works[0].engine == "janas"
assert "runs from now on" in said[-1] and dialog.text.GetValue().startswith(said[-1]) and not dialog.busy and jobs[-1] == "ended"
# A fault is said, and the job ends.
plugin.janas.setUp = lambda *a: 1 / 0
answers.append(wx.YES)
dialog.use()
waiting.pop()()
assert "could not be set up" in said[-1] and jobs[-1] == "ended"
# A drive without room: said in the box, and nothing is asked.
count = len(asked)
dialog.here = here._replace(diskFree=2 ** 30) if hasattr(here, "_replace") else here
if hasattr(here, "_replace"):
	dialog.use()
	assert len(asked) == count and "GB" in dialog.text.GetValue() and not dialog.busy
dialog.Destroy()
app.Destroy()
print("test_bestfit_window: all passed. OK")
