# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw - where the keyboard is in a wxPython window that Goose's model wrote, and two habits of a model that break such a program.

Found on 2026-12-23 in the talking timer that the real Qwen3 14B wrote inside NVDA, and measured on a copy of it on a desktop nobody sees (Python 3.15,
wxPython 4.3.2, wxWidgets 3.3.4):
- The window opened with the focus in its read-only display, so a number typed there went nowhere (begins).
- Pressing Start disables Start. wxWidgets then puts the focus on the next control that is not disabled, which was Speech Settings, so the next press of
  Space would have opened that window instead of pausing (kept).
- Pressing Start after Pause read the number from the field again and began from the top (resumed).
- SetLabel of a wx.TextCtrl stops the program with an assertion that says to use SetValue. It cost Goose a round of two and a half minutes (valued).
Every correction is made only where the code says for certain that it is one, and gives None where it does not. No NVDA imports.
"""
import ast
import re

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_TYPED = frozenset(("TextCtrl", "SearchCtrl", "SpinCtrl", "SpinCtrlDouble"))
_BUTTONS = frozenset(("Button", "ToggleButton"))
# What the user hears of it.
OPENS, THROWN = "its window opens on a field nobody can type into", "a button that is pressed throws the keyboard onto another control"
KIND = "focus"
_PRESSES = frozenset(("wx.EVT_BUTTON", "wx.EVT_TOGGLEBUTTON", "wx.EVT_TIMER"))
# These may run the same as a button, and say nothing for or against it.
_EITHER = frozenset(("wx.EVT_TEXT_ENTER", "wx.EVT_MENU", "wx.EVT_CLOSE", "wx.EVT_CHAR_HOOK", "wx.EVT_KEY_DOWN"))


def _parsed(text):
	if "wx." not in text:
		return None
	try:
		return ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return None


def _made(statement):
	"""(the name, the kind, the call) of a control that a statement makes, or None."""
	if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.value, ast.Call) and isinstance(statement.targets[0], (ast.Name, ast.Attribute)):
		name = ast.unparse(statement.value.func)
		if name.startswith("wx."):
			return ast.unparse(statement.targets[0]), name[3:], statement.value
	return None


def _call(statement):
	"""(what it is called on, the method, its arguments as text) of a statement that is one call without keywords, or ("", "", [])."""
	call = statement.value if isinstance(statement, ast.Expr) else None
	if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and not call.keywords:
		return ast.unparse(call.func.value), call.func.attr, [ast.unparse(one) for one in call.args]
	return "", "", []


def _off(statement):
	"""The control a statement certainly disables, or ""."""
	on, does, given = _call(statement)
	return on if does == "Disable" and not given or does == "Enable" and given == ["False"] else ""


def _on(statement):
	on, does, given = _call(statement)
	return on if does == "Enable" and given in ([], ["True"]) else ""


def _blocks(node):
	"""Every list of statements inside a function, its own first, and none of a function made in it."""
	for name in ("body", "orelse", "finalbody"):
		part = getattr(node, name, None)
		if isinstance(part, list) and part:
			yield part
			for one in part:
				if not isinstance(one, (*_FUNCTIONS, ast.ClassDef)):
					yield from _blocks(one)
	for handler in getattr(node, "handlers", None) or ():
		yield from _blocks(handler)


class _Lines:
	"""A file whose whole statements get lines before or after them, or are written anew; everything else stays as it is."""

	def __init__(self, text):
		self.lines, self.edits, self.sure = text.split("\n"), [], True

	def _indent(self, statement):
		raw = self.lines[statement.lineno - 1].encode("utf-8")
		last = self.lines[statement.end_lineno - 1].encode("utf-8")[statement.end_col_offset:].decode("utf-8").strip()
		if raw[:statement.col_offset].strip() or last and not last.startswith("#"):
			self.sure = False  # another statement stands on the same line
		return raw[:statement.col_offset].decode("utf-8")

	def before(self, statement, *new):
		self.edits.append((statement.lineno - 1, statement.lineno - 1, [self._indent(statement) + one for one in new]))

	def under(self, statement, head, *after):
		"""The statement, which stands on one line, put under a condition, with lines after it."""
		indent, at = self._indent(statement), statement.lineno - 1
		if statement.lineno != statement.end_lineno:
			self.sure = False
		step = "\t" if "\t" in indent else "    "
		self.edits.append((at, at + 1, [indent + head, indent + step + self.lines[at].strip(), *(indent + one for one in after)]))

	def swap(self, node, new):
		"""A part of one line written anew."""
		if node.lineno != node.end_lineno:
			self.sure = False
			return
		raw, at = self.lines[node.lineno - 1].encode("utf-8"), node.lineno - 1
		self.lines[at] = (raw[:node.col_offset] + new.encode("utf-8") + raw[node.end_col_offset:]).decode("utf-8")

	def text(self):
		if not self.sure:
			return None
		ending = "\r" if self.lines[0].endswith("\r") else ""
		for first, last, new in sorted(self.edits, key=lambda edit: edit[0], reverse=True):
			self.lines[first:last] = [one.rstrip("\r") + ending for one in new]
		made = "\n".join(self.lines)
		return made if _parsed(made) is not None else None


class _Window:
	"""A class that is a wxPython window, with its controls and functions."""

	def __init__(self, node):
		self.functions = {one.name: one for one in node.body if isinstance(one, _FUNCTIONS)}
		self.controls, self.where = {}, {}  # name: (kind, call), None where it is made as two kinds; name: the functions that make it
		for function in self.functions.values():
			for one in ast.walk(function):
				made = _made(one)
				if made:
					name, kind, call = made
					self.controls[name] = None if name in self.controls and (self.controls[name] or ("",))[0] != kind else (kind, call)
					self.where.setdefault(name, set()).add(function.name)

	def kind(self, name):
		return (self.controls.get(name) or ("", None))[0]

	def typed(self, name):
		"""Whether something can be typed into that control."""
		kind, call = self.controls.get(name) or ("", None)
		return kind in _TYPED and "TE_READONLY" not in ast.unparse(call)

	def said(self, name, *methods):
		"""Whether one of these methods is called on that control anywhere in the window."""
		return any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in methods and ast.unparse(node.func.value) == name for function in self.functions.values() for node in ast.walk(function))

	def opening(self):
		"""The names of the functions that run while the window is made."""
		found, todo = set(), ["__init__"]
		while todo:
			name = todo.pop()
			if name in self.functions and name not in found:
				found.add(name)
				todo += [ast.unparse(one.value.func)[5:] for one in self.functions[name].body if isinstance(one, ast.Expr) and isinstance(one.value, ast.Call) and ast.unparse(one.value.func).startswith("self.")]
		return found

	def reached(self, names):
		"""Those functions of the window with every one they name, also where it is only handed on."""
		found, todo = set(), list(names)
		while todo:
			name = todo.pop()
			if name in self.functions and name not in found:
				found.add(name)
				todo += [node.attr for node in ast.walk(self.functions[name]) if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self"]
		return found

	def bound(self):
		"""{(the event, what it comes from): the functions it runs}"""
		found = {}
		for function in self.functions.values():
			for node in ast.walk(function):
				if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Bind" and len(node.args) >= 2:
					source = ast.unparse(node.args[2]) if len(node.args) > 2 else ast.unparse(node.func.value)
					runs = [one.attr for one in ast.walk(node.args[1]) if isinstance(one, ast.Attribute) and isinstance(one.value, ast.Name) and one.value.id == "self"]
					found.setdefault((ast.unparse(node.args[0]), source), set()).update(runs)
		return found

	def pressed(self):
		"""The functions that run only because a button was pressed or a timer ran out, and not while the user goes through a list or the window is made."""
		runs, others = set(), set()
		for (event, _source), names in self.bound().items():
			(runs if event in _PRESSES else others).update(names if event not in _EITHER else ())
		return self.reached(runs) - self.reached(others) - self.opening()

	def bare(self, name):
		"""Whether a read-only field certainly has nothing to say when the window opens: it is empty or holds a few fixed words, such as "Countdown:". A text that
		is to be read first, as in a window that explains something, is where the focus belongs."""
		_kind, call = self.controls[name]
		texts = [word.value for word in call.keywords if word.arg == "value"] + call.args[2:3]
		opening = self.opening()
		for part in (self.functions[one] for one in opening):
			if re.search(r"Thread|CallAfter|CallLater", ast.unparse(part)):
				return False  # it may be filled a moment later
			for node in ast.walk(part):
				if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and ast.unparse(node.func.value) == name and node.func.attr in ("SetValue", "ChangeValue", "AppendText", "WriteText", "LoadFile"):
					texts += node.args[:1]
		return all(isinstance(one, ast.Constant) and isinstance(one.value, str) and len(one.value.split()) <= 3 for one in texts)


def _windows(tree):
	return [_Window(node) for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and any(ast.unparse(base) in ("wx.Frame", "wx.Dialog", "wx.Panel") for base in node.bases)]


def _begins(window):
	"""(the statement that puts the focus on a field nobody can type into when the window opens, the field to type into) or None."""
	opening, last = window.opening(), []
	for name in opening:
		last += [statement for statement in window.functions[name].body if _call(statement)[1:] == ("SetFocus", [])]
	if len(last) != 1:
		return None
	shut = _call(last[0])[0]
	if window.kind(shut) != "TextCtrl" or window.typed(shut) or window.where[shut] - opening or not window.bare(shut):
		return None
	open_ = [(call.lineno, name) for name, (_kind, call) in ((name, one) for name, one in window.controls.items() if one) if window.typed(name) and name.startswith("self.") and not window.where[name] - opening
		and not window.said(name, "Disable", "Enable", "Hide", "Show")]
	return (last[0], min(open_)[1]) if open_ and min(open_)[0] < last[0].lineno else None


def _thrown(window):
	"""[(the statement that disables a control the keyboard may be on, that control, where the keyboard goes instead, whether that is enabled by then)]"""
	found, pressed = [], window.pressed()
	for function in window.functions.values():
		if function.name not in pressed or re.search(r"\bSetFocus\b|\bEndModal\b|\bDestroy\b|\bClose\b", ast.unparse(function)):
			continue
		for block in _blocks(function):
			shut = {name for name in map(_off, block) if name}
			for place, statement in enumerate(block):
				name = _off(statement)
				if not name or window.kind(name) not in _BUTTONS | {"TextCtrl"} or function.name in window.where[name]:
					continue
				# A field that is emptied is what the user fills in next; else the button that can be pressed from now on.
				empty = [_call(one)[0] for one in block if _call(one)[1:] in (("Clear", []), ("SetValue", ["''"]), ("ChangeValue", ["''"]))]
				goes = next((one for one in empty if window.typed(one) and one not in shut and not window.said(one, "Disable", "Enable", "Hide", "Show")), "")
				ready = bool(goes)
				if not goes:
					ons = [(at, _on(one)) for at, one in enumerate(block) if _on(one)]
					at, goes = next(((at, one) for at, one in ons if window.kind(one) in _BUTTONS and one not in shut and not window.said(one, "Hide", "Show")), (0, ""))
					ready = bool(goes) and at < place
				if goes:
					found.append((statement, name, goes, ready))
	return found


def found(tree):
	"""What is wrong with where the keyboard goes, as (line, kind, the sentence for a model, the words for the user)."""
	said = []
	for window in _windows(tree):
		opens, thrown = _begins(window), _thrown(window)
		if opens:
			said.append((opens[0].lineno, KIND, f"{_call(opens[0])[0]} gets the focus when the window opens, and nothing can be typed into it: call SetFocus on {opens[1]} there instead", OPENS))
		if thrown:
			line, name, goes = thrown[0][0].lineno, thrown[0][1], thrown[0][2]
			said.append((line, KIND, f"{name} is disabled while it has the focus, so the keyboard is thrown onto some other control: enable {goes} and call SetFocus on it in the line before", THROWN))
	return said


def placed(text):
	"""The file with the keyboard where the user needs it, or None where nothing was to be done or it is not certain."""
	text = str(text or "")
	tree = _parsed(text)
	if tree is None:
		return None
	lines, some = _Lines(text), False
	for window in _windows(tree):
		opens = _begins(window)
		if opens:
			lines.swap(opens[0].value.func.value, opens[1])
			some = True
		for statement, name, goes, ready in _thrown(window):
			# Only where the keyboard really is on what is disabled: Enter in a field may have done the same.
			lines.before(statement, *([] if ready else [f"{goes}.Enable(True)"]), f"if {name}.HasFocus(): {goes}.SetFocus()")
			some = True
	return lines.text() if some else None


def valued(text):
	"""The file with SetValue where SetLabel is called on a text field, or None."""
	text = str(text or "")
	tree = _parsed(text) if "SetLabel" in text else None
	if tree is None:
		return None
	kinds = {}
	for node in ast.walk(tree):
		if isinstance(node, (ast.Assign, ast.AnnAssign, ast.For, ast.arg, ast.withitem)):
			targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None) or getattr(node, "optional_vars", None)]
			for target in [node.arg] if isinstance(node, ast.arg) else [ast.unparse(one) for one in targets if one is not None]:
				kinds.setdefault(target, set()).add(ast.unparse(node.value.func) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) else "")
	calls = [node.func for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("SetLabel", "SetLabelText") and len(node.args) == 1 and not node.keywords
		and kinds.get(ast.unparse(node.func.value)) == {"wx.TextCtrl"}]
	lines = _Lines(text)
	for func in sorted(calls, key=lambda one: (one.lineno, one.col_offset), reverse=True):
		lines.swap(func, ast.unparse(func.value) + ".SetValue")
	return lines.text() if calls else None


def resumed(text):
	"""A timer that goes on where Pause stopped it, or None. Only where a window has a button Pause and none to go on with, Pause only stops the timer, and
	Start reads the number from its fields each time. A number the user changed meanwhile is a new one."""
	text = str(text or "")
	tree = _parsed(text)
	if tree is None or re.search(r"(?i)resum|continue|paused", text):
		return None
	spots = []
	for window in _windows(tree):
		texts = lambda call: [node.value for node in ast.walk(call) if isinstance(node, ast.Constant) and isinstance(node.value, str)]  # noqa: E731
		pauses = [name for name, one in window.controls.items() if one and one[0] == "Button" and any(word.replace("&", "").strip().lower() == "pause" for word in texts(one[1]))]
		timers = {name for name in window.controls if window.kind(name) == "Timer"}
		bound = window.bound()
		if len(pauses) != 1 or len(timers) != 1 or len(bound.get(("wx.EVT_BUTTON", pauses[0]), ())) != 1:
			continue
		timer, pause = next(iter(timers)), window.functions.get(next(iter(bound[("wx.EVT_BUTTON", pauses[0])])))
		ticks = [window.functions[name] for (event, _source), names in bound.items() if event == "wx.EVT_TIMER" for name in names if name in window.functions]
		counts = {ast.unparse(node.target) for tick in ticks for node in ast.walk(tick) if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Sub)}
		stops = pause is not None and any(_call(one) == (timer, "Stop", []) for one in pause.body) and not any(isinstance(one, ast.If) and not ast.unparse(one.test).endswith(".HasFocus()") for one in ast.walk(pause))
		if not stops or len(counts) != 1:
			continue
		count = next(iter(counts))
		sets = {name: [one for block in _blocks(function) for one in block if isinstance(one, ast.Assign) and [ast.unparse(target) for target in one.targets] == [count]] for name, function in window.functions.items()}
		starts = [name for name, function in window.functions.items() if function not in ticks and name != "__init__" and any(
			isinstance(node, ast.Call) and ast.unparse(node.func) == timer + ".Start" for node in ast.walk(function)) and ".GetValue()" in ast.unparse(function)]
		begins = [name for name in window.opening() if sets[name]]
		if len(starts) != 1 or len(sets[starts[0]]) != 1 or sets[pause.name] or not begins or not count.startswith("self."):
			continue
		start = window.functions[starts[0]]
		fields = sorted({ast.unparse(node.func.value) for node in ast.walk(start) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "GetValue"})
		# Something Pause notes down and Start looks at: the program has its own way.
		noted = {ast.unparse(target) for one in ast.walk(pause) if isinstance(one, ast.Assign) for target in one.targets}
		looked = {ast.unparse(node) for node in ast.walk(start) if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load)}
		if noted & looked or not all(window.typed(field) and field.startswith("self.") for field in fields):
			continue
		others = [one for name, found_ in sets.items() if name not in (start.name, *begins) and window.functions[name] not in ticks for one in found_]
		spots.append((pause, sets[start.name][0], others, count, "(" + ", ".join(field + ".GetValue()" for field in fields) + ",)"))
	if len(spots) != 1:
		return None
	pause, reads, others, count, held = spots[0]
	lines = _Lines(text)
	first = next((one for one in pause.body if not (isinstance(one, ast.Expr) and isinstance(one.value, ast.Constant))), None)
	if first is None:
		return None
	lines.before(first, "# Start goes on from here, unless another number was typed.", f"self.pausedWith = {held}")
	lines.under(reads, f'if getattr(self, "pausedWith", None) != {held} or {count} <= 0:', "self.pausedWith = None")
	for one in others:
		lines.before(one, "self.pausedWith = None")
	return lines.text()
