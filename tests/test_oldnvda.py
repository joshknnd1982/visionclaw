# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""An add-on made for older versions of NVDA too: what the words ask, code of today written so that Python 2.7 and an NVDA without the
script decorator run it, the same code run here against a stand-in for an old NVDA and one of today, and what cannot be written so.
There is no Python 2.7 here: that the code is free of what Python 2.7 does not know is checked from its tree."""
import ast
import sys
import types

import harness  # noqa: F401
from visionClaw.claw import microaddons, oldnvda

for words, version in (
		("write an NVDA add-on for NVDA 2017.1 that says the time", (2017, 1)), ("make an add-on that beeps on links, it must work back to NVDA 2016", (2016, 1)),
		("write an add-on for older NVDA versions that says the time", (2017, 1)), ("an nvda add-on compatible with 2019.3 and later", (2019, 3)),
		("write an add-on that works in NVDA 2018.2, 2021.1 and 2026.3", (2018, 2)), ("make it work with every version of nvda", (2017, 1)),
		("write an NVDA add-on that says the time when I press NVDA+Shift+T", None), ("write an add-on for nvda 2026.1", None), ("write a dice game from 2017.1", None),
		("write an NVDA add-on that says how many days until 2030", None), ("an nvda add-on that counts the days since 2015", None), ("an nvda add-on for the year 2016", None), ("an nvda add-on that runs back to 2013.1", (2016, 1))):
	assert oldnvda.wanted(words) == version, (words, oldnvda.wanted(words))

MODERN = '''# Says things.
import controlTypes
import globalPluginHandler
import ui
import queue
from datetime import datetime
from scriptHandler import script, getLastScriptRepeatCount


class Counter:
	total: int = 0


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	"""What it does."""
	scriptCategory = "Clock"

	def __init__(self) -> None:
		super().__init__()
		self.count = 0

	@script(description="Says the time", gesture="kb:NVDA+shift+t", speakOnDemand=True)
	def script_time(self, gesture) -> None:
		self.count += 1
		ui.message(f"It is {datetime(2026, 1, 2, 3, 4):%H:%M}, {{once}} {self.count / 2:.1f} é {gesture!r}")

	@script(description="Second", gestures=["kb:NVDA+alt+1", "kb:NVDA+alt+2"])
	def script_second(self, gesture):
		try:
			raise FileNotFoundError("x") from None
		except FileNotFoundError:
			ui.message("gone")

	def event_gainFocus(self, obj, nextHandler):
		if obj.role == controlTypes.Role.BUTTON and controlTypes.State.CHECKED in obj.states:
			ui.message("a checked button")
		nextHandler()
'''
old = oldnvda.convert(MODERN, (2016, 1))
tree = ast.parse(old)
kinds = {type(node).__name__ for node in ast.walk(tree)}
assert not kinds & {"JoinedStr", "AnnAssign", "Nonlocal", "NamedExpr", "Match", "AsyncFunctionDef", "YieldFrom", "TryStar"}, kinds
assert all(not node.decorator_list and node.returns is None and not node.args.kwonlyargs for node in ast.walk(tree) if isinstance(node, ast.FunctionDef))
assert all(node.cause is None for node in ast.walk(tree) if isinstance(node, ast.Raise)) and "super(GlobalPlugin, self)" in old and "class Counter(object):" in old
assert old.startswith("# -*- coding: utf-8 -*-\n# Says things.\n") and "unicode_literals" in old and "import Queue as queue" in old and "import script" not in old and "    " not in old
assert microaddons.check(old) == [], microaddons.check(old)
assert sorted(microaddons.gestures(old)) == [("NVDA+alt+1", "Second"), ("NVDA+alt+2", "Second"), ("NVDA+shift+t", "Says the time")], microaddons.gestures(old)


def run(names):
	"""The converted add-on against a stand-in for one NVDA: names is its controlTypes."""
	said = []

	class ScriptableObject:
		# What baseObject.ScriptableObject does in every NVDA: a class names its keys in __gestures.
		def __init__(self):
			self.keys = {}
			for cls in type(self).__mro__:
				self.keys.update({key: getattr(self, "script_" + name) for key, name in getattr(cls, "_%s__gestures" % cls.__name__, {}).items()})

		def terminate(self):
			pass
	stands = {
		"controlTypes": types.SimpleNamespace(**names), "globalPluginHandler": types.SimpleNamespace(GlobalPlugin=ScriptableObject), "ui": types.SimpleNamespace(message=said.append),
		"scriptHandler": types.SimpleNamespace(getLastScriptRepeatCount=lambda: 0)}
	kept = {name: sys.modules.get(name) for name in stands}
	sys.modules.update(stands)
	try:
		space = {"__name__": "old"}
		exec(compile(old, "old.py", "exec"), space)
		made = space["GlobalPlugin"]()
		made.keys["kb:NVDA+shift+t"]("g")
		made.keys["kb:NVDA+alt+2"](None)
		button, checked = names["ROLE_BUTTON"] if "ROLE_BUTTON" in names else names["Role"].BUTTON, names["STATE_CHECKED"] if "STATE_CHECKED" in names else names["State"].CHECKED
		made.event_gainFocus(types.SimpleNamespace(role=button, states={checked}), lambda: said.append("passed on"))
		made.event_gainFocus(types.SimpleNamespace(role=-1, states=set()), lambda: said.append("passed on"))
	finally:
		for name, module in kept.items():
			sys.modules.pop(name) if module is None else sys.modules.update({name: module})
	return said, made.script_time.__doc__


wants = (["It is 03:04, {once} 0.5 é 'g'", "gone", "a checked button", "passed on", "passed on"], "Says the time")
assert run({"ROLE_BUTTON": 9, "STATE_CHECKED": 16}) == wants, run({"ROLE_BUTTON": 9, "STATE_CHECKED": 16})
assert run({"Role": types.SimpleNamespace(BUTTON="b"), "State": types.SimpleNamespace(CHECKED="c")}) == wants

# From 2021.2 on the code is left as it is; what an older NVDA does not have raises the version, and that is said.
assert oldnvda.convert(MODERN, (2022, 1)) == MODERN
panel = MODERN + "\nfrom gui.settingsDialogs import SettingsPanel\n"
code, version, why = oldnvda.fit(panel, (2017, 1))
assert version == (2018, 2) and "a page in NVDA's settings, which NVDA has since 2018.2" in why and "script(" not in code
assert oldnvda.madeFor(version, (2017, 1), why).startswith("You asked for NVDA 2017.1, but it uses a page in NVDA's settings")
walrus = MODERN.replace("self.count += 1", "nonlocalValue = (count := 3)")
code, version, why = oldnvda.fit(walrus, (2017, 1))
assert version != (2017, 1) and why
assert oldnvda.fit(MODERN, (2017, 1))[1:] == ((2017, 1), "")
print("OK")
