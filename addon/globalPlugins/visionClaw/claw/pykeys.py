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
Found on 2026-12-24 in small programs that the real Qwen3.5 9B wrote outside NVDA:
- wx.TextCtrl(self, value="", readonly=True) stops the program: wxPython has no such argument, and what is meant is a style (styled).
- Several results were put into a field for one line, so that all of them but the first cannot be reached with the arrow keys (styled).
- The field to type in began with the text of its own label in it, so that a number typed there was no number (emptied).
- Controls were made on the wx.Frame itself, two programs of six, once beside a panel nobody used. Measured that day on a desktop nobody sees: Tab then does not
  move at all, also with wx.TAB_TRAVERSAL in the frame's style; on a wx.Panel it goes from control to control (panelled).
- border=(10, 5, 0, 5) in a sizer, which stops the program: a border is one whole number (bordered).
- GetValue of a wx.Choice, which has none: what is chosen there is read with GetStringSelection (valued).
- A handler of wx.EVT_KEY_DOWN looked for Enter and did not pass the other keys on, so nothing could be typed into the field at all. Shown that day in a
  window nobody sees: a letter whose key event is not skipped never arrives (passing).
Found the same night in the list of holidays that the real Qwen4 35B A3B wrote inside NVDA:
- Its 16 lines, 766 characters, were selected before they got the focus. Of a selected text of 512 characters or more NVDA says only how many it has
  (speech.py, MAX_LENGTH_FOR_SELECTION_REPORTING, release-2026.3.1), so none of the holidays was heard (selected).
Every correction is made only where the code says for certain that it is one, and gives None where it does not. No NVDA imports.
"""
import ast
import re

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_TYPED = frozenset(("TextCtrl", "SearchCtrl", "SpinCtrl", "SpinCtrlDouble"))
_BUTTONS = frozenset(("Button", "ToggleButton"))
# What the user hears of it.
OPENS, THROWN = "its window opens on a field nobody can type into", "a button that is pressed throws the keyboard onto another control"
STUCK = "the Tab key does not move between its controls"
LONG = "of a long result only the number of its characters is spoken"
# As much as NVDA reads of a text that is selected when its field gets the focus is 511 characters, and each line ends with one more than Python counts.
MOST_READ = 500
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
	for frame in _frames(tree):
		on = _onFrame(frame)
		if on:
			said.append((on[0].lineno, KIND, "the controls are made on the wx.Frame itself, where the Tab key does not move between them: make a wx.Panel on the frame first, and make every control on that panel and give it the sizer", STUCK))
	for statement, name, _adds in _long(tree)[:1]:
		said.append((statement.lineno, KIND, f"{name} is selected whole before it gets the focus, and of {MOST_READ} characters or more a screen reader then says only how many there are: call SelectAll there only where the text is shorter", LONG))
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
	made = lines.text() if some else None
	made = panelled(made or text) or made
	return selected(made or text) or made


def _long(tree):
	"""The statements that select a whole result, however long, before or after it gets the focus: [(the statement, the field, whether text is added to its end)]. Only in a function that fills this read-only field of
	several lines itself or has it filled: a button Select all does not."""
	fields = {name for name, call in _fields(tree).items() if "TE_READONLY" in ast.unparse(call) and "TE_MULTILINE" in ast.unparse(call)}
	if not fields:
		return []
	functions = {node.name: node for node in ast.walk(tree) if isinstance(node, _FUNCTIONS)}
	puts = lambda node: {(ast.unparse(one.func.value), one.func.attr) for one in ast.walk(node) if isinstance(one, ast.Call) and isinstance(one.func, ast.Attribute)}  # noqa: E731
	looked, spots = set(), []
	for node in ast.walk(tree):
		if isinstance(node, ast.If) and re.search(r"\blen\(|\.(?:GetLastPosition|GetNumberOfLines|GetLineLength)\(", ast.unparse(node.test)):
			looked |= {id(one) for part in node.body for one in ast.walk(part)}
	everywhere = puts(tree)
	for function in functions.values():
		done = puts(function)
		for name in {name for name, _what in done if name in functions} | {ast.unparse(one.func).split(".")[-1] for one in ast.walk(function) if isinstance(one, ast.Call)}:
			done |= puts(functions[name]) if name in functions else set()
		for block in _blocks(function):
			for statement in block:
				on, does, given = _call(statement)
				if on in fields and (does == "SelectAll" and not given or does == "SetSelection" and given == ["-1", "-1"]) and id(statement) not in looked and (on, "SetFocus") in done and any(
						(on, what) in done for what in ("SetValue", "ChangeValue", "AppendText", "WriteText")):
					spots.append((statement, on, (on, "AppendText") in everywhere or (on, "WriteText") in everywhere))
	return spots


def selected(text):
	"""The file where a result is selected only as far as a screen reader reads a selected text; a longer one is heard from its first line, and read on with the arrow keys. None where nothing was to be done."""
	text = str(text or "")
	tree = _parsed(text) if "TE_MULTILINE" in text else None
	spots = _long(tree) if tree is not None else []
	if not spots:
		return None
	lines = _Lines(text)
	for statement, name, adds in spots:
		step = "\t" if text.split("\n")[statement.lineno - 1][:1] == "\t" else "    "
		# A text that was added to leaves the cursor at its end.
		lines.under(statement, f"if len({name}.GetValue()) < {MOST_READ} - {name}.GetNumberOfLines():", *(("else:", f"{step}{name}.SetInsertionPoint(0)") if adds else ()))
	return lines.text()


# --- Controls on the frame itself, where Tab does not move ---

_FOCUSED = frozenset((
	"TextCtrl", "SearchCtrl", "SpinCtrl", "SpinCtrlDouble", "Button", "ToggleButton", "BitmapButton", "CheckBox", "Choice", "ComboBox", "ListBox", "CheckListBox", "ListCtrl", "ListView", "TreeCtrl", "RadioButton", "RadioBox",
	"Slider"))
_SHOWN = frozenset(("StaticText", "StaticLine", "StaticBitmap", "StaticBox", "Gauge"))
# What may be made with the frame as its owner and is no part of what is in it.
_BESIDE = frozenset(("Timer", "StatusBar", "MenuBar", "Menu", "MessageBox", "CallAfter", "CallLater", "PostEvent", "GetTextFromUser", "GetNumberFromUser", "GetPasswordFromUser", "BusyInfo", "Icon", "Panel"))


def _frames(tree):
	"""The classes of a file that are a wx.Frame, and handle no Tab key themselves."""
	return [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and [ast.unparse(base) for base in node.bases] == ["wx.Frame"] and not re.search(r"WXK_TAB|\.Navigate\w*\(", ast.unparse(node))]


def _isSelf(node):
	return isinstance(node, ast.Name) and node.id == "self"


def _given(call):
	"""The arguments of a call that are the frame itself."""
	return [one for one in [*call.args, *(word.value for word in call.keywords)] if _isSelf(one)]


def _wx(call):
	"""The name of what of wxPython a call makes, or ""."""
	name = ast.unparse(call.func)
	return name[3:] if name.startswith("wx.") else ""


def _onFrame(frame):
	"""The calls that make a control the keyboard can be on, on the frame itself, where there are two or more: then Tab would have to move and does not."""
	calls = [node for node in ast.walk(frame) if isinstance(node, ast.Call) and _wx(node) in _FOCUSED and (node.args and _isSelf(node.args[0]) or any(word.arg == "parent" and _isSelf(word.value) for word in node.keywords))]
	return sorted(calls, key=lambda one: one.lineno) if len(calls) > 1 else []


def panelled(text):
	"""The file with the controls of a frame on a panel, so that Tab moves between them, or None where nothing was to be done or it is not certain. A panel that is there
	and holds nothing is used; else one is made right after the frame."""
	text = str(text or "")
	tree = _parsed(text) if "wx.Frame" in text else None
	if tree is None:
		return None
	lines, swaps, some = _Lines(text), [], False
	for frame in _frames(tree):
		if not _onFrame(frame):
			continue
		functions = {one.name: one for one in frame.body if isinstance(one, ast.FunctionDef)}
		calls = [(node, function) for function in functions.values() for node in ast.walk(function) if isinstance(node, ast.Call)]
		attributes = {ast.unparse(node) for node in ast.walk(frame) if isinstance(node, ast.Attribute)}
		sizers = [(node, function) for node, function in calls if isinstance(node.func, ast.Attribute) and node.func.attr in ("SetSizer", "SetSizerAndFit")]
		added = {ast.unparse(one) for node, _function in calls if isinstance(node.func, ast.Attribute) and node.func.attr in ("Add", "Insert", "Prepend", "AddMany") for one in node.args[:2]}
		panels = [(node, function) for function in functions.values() for node in ast.walk(function) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and _wx(node.value) == "Panel" and _given(node.value)]
		start = functions.get("__init__")
		moved, sure = [], start is not None and not attributes & {"self.GetSizer", "self.GetChildren", "self.DestroyChildren", "self.CreateToolBar"} and len(panels) <= 1 and len(sizers) <= 1
		for node, function in calls:
			given = _given(node)
			if not given:
				continue
			kind = _wx(node)
			if kind in _FOCUSED | _SHOWN or kind == "StaticBoxSizer":
				moved.append((given[0], node, function))
			elif kind and kind not in _BESIDE and not kind.endswith(("Dialog", "DC", "Event")):
				sure = False  # a notebook, a grid or something else that is a part of the window too
			elif not kind and any(isinstance(one, ast.Assign) and one.value is node and ast.unparse(one.targets[0]) in added for one in ast.walk(function)):
				sure = False  # a control of the program's own
		if not sure or any(isinstance(word.value, ast.Constant) for node, _f in sizers for word in node.keywords):
			continue
		if panels:
			made, where = panels[0]
			if len(made.targets) != 1 or not isinstance(made.targets[0], (ast.Name, ast.Attribute)) or made not in where.body:
				continue
			name = ast.unparse(made.targets[0])
			# The panel holds nothing and is nowhere in the window's sizer.
			if name in added or any(ast.unparse(one) == name for node, _function in calls for one in [*node.args, *(word.value for word in node.keywords)]):
				continue
			others = {function.name for _one, _node, function in moved} | {function.name for _node, function in sizers}
			early = [node.lineno for node, function in calls if function is where and (any(node is one for _g, one, _f in moved) or ast.unparse(node.func)[5:] in functions and ast.unparse(node.func).startswith("self."))]
			if others - {where.name} and where is not start or early and min(early) < made.lineno:
				continue
			if isinstance(made.targets[0], ast.Name) and others - {where.name}:
				if "self.panel" in attributes:
					continue
				swaps.append((made.targets[0], f"self.panel = {name}"))
				name = "self.panel"
		else:
			first = [one for one in start.body if isinstance(one, ast.Expr) and isinstance(one.value, ast.Call) and isinstance(one.value.func, ast.Attribute) and one.value.func.attr == "__init__"]
			name = "self.panel" if "self.panel" not in attributes else "self.mainPanel"
			if len(first) != 1 or name in attributes or any(node.lineno < first[0].lineno for _g, node, function in moved if function is start):
				continue
			lines.edits.append((first[0].end_lineno, first[0].end_lineno, [lines._indent(first[0]) + f"{name} = wx.Panel(self)"]))
		swaps += [(one, name) for one, _node, _function in moved]
		swaps += [(node.func.value, name) for node, _function in sizers if _isSelf(node.func.value)]
		some = True
	for node, new in sorted(swaps, key=lambda one: (one[0].lineno, one[0].col_offset), reverse=True):
		lines.swap(node, new)
	made = lines.text() if some else None
	return made if made and not any(_onFrame(frame) for frame in _frames(_parsed(made))) else None


def bordered(text):
	"""The file with one whole number as the border of what is put into a sizer, where several were given, or None."""
	text = str(text or "")
	tree = _parsed(text) if "border" in text else None
	if tree is None:
		return None
	number = lambda node: isinstance(node, ast.Constant) and type(node.value) in (int, float)  # noqa: E731
	edits = []
	for node in ast.walk(tree):
		if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("Add", "Insert", "Prepend"):
			for word in node.keywords:
				if word.arg == "border" and isinstance(word.value, (ast.Tuple, ast.List)) and word.value.elts and all(map(number, word.value.elts)):
					edits.append((word.value, str(int(max(one.value for one in word.value.elts)))))
				elif word.arg == "border" and number(word.value) and isinstance(word.value.value, float):
					edits.append((word.value, str(int(word.value.value))))
	return _written(text, edits) if edits else None


# Windows of their own, and names of classes that say nothing a window could be called by.
_TOP = ("wx.Frame", "wx.Dialog", "wx.MiniFrame")
_NO_TITLE = re.compile(r"(?i)^(?:my|main|app|the)?_?(?:frame|window|dialog|app|gui|ui|form|main)?$")


def created(text):
	"""The file where a window that is made with nothing at all gets None as its parent, and a title where it has none, or None. wx.Frame() with no argument only
	prepares a window for a later Create(): no window ever comes up, every control on it fails unseen, and the program ends without an error. Found inside NVDA on
	2026-12-24 in a program of the real Qwen3 14B, which hands *args on and then calls its class with nothing."""
	text = str(text or "")
	# Made in two steps on purpose, or from a file of its own.
	tree = _parsed(text) if re.search(r"\bwx\.(?:Mini)?(?:Frame|Dialog)\b", text) and not re.search(r"\bCreate\(|\bLoad(?:Frame|Dialog)\(|\bPostCreate\(", text) else None
	if tree is None:
		return None

	def bare(call, args):
		"""Whether nothing says what the window belongs to."""
		return not args and all(word.arg not in (None, "parent") for word in call.keywords)

	def written(call, args, name):
		words = [ast.unparse(one) for one in call.args[:len(call.args) - len(args)]] + ["None"] + [f"{word.arg}={ast.unparse(word.value)}" for word in call.keywords]
		if "SetTitle(" not in text and not any(word.arg == "title" for word in call.keywords) and name and not _NO_TITLE.match(name):
			parts = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|_+", " ", re.sub(r"(?i)_?(?:frame|window|dialog)$", "", name) or name).split()
			words.append(f'title="{" ".join([parts[0][:1].upper() + parts[0][1:], *(part.lower() for part in parts[1:])])}"')
		return f"{ast.unparse(call.func)}({', '.join(words)})"

	edits, handed = [], set()
	for node in ast.walk(tree):
		if not isinstance(node, ast.ClassDef) or len(node.bases) != 1 or ast.unparse(node.bases[0]) not in _TOP:
			continue
		begins = next((one for one in node.body if isinstance(one, ast.FunctionDef) and one.name == "__init__"), None)
		if begins is None:
			handed.add(node.name)
			continue
		direct = f"{ast.unparse(node.bases[0])}.__init__"
		calls = [one for one in ast.walk(begins) if isinstance(one, ast.Call) and ast.unparse(one.func) in (direct, "super().__init__", f"super({node.name}, self).__init__")]
		if len(calls) != 1:
			continue
		args = calls[0].args[1:] if ast.unparse(calls[0].func) == direct else calls[0].args
		given = begins.args
		if len(args) == 1 and isinstance(args[0], ast.Starred) and given.vararg and ast.unparse(args[0].value) == given.vararg.arg and len(given.args) == 1:
			handed.add(node.name)
		elif bare(calls[0], args):
			edits.append((calls[0], written(calls[0], args, node.name)))
	for node in ast.walk(tree):
		if isinstance(node, ast.Call) and (ast.unparse(node.func) in _TOP or isinstance(node.func, ast.Name) and node.func.id in handed) and bare(node, node.args):
			edits.append((node, written(node, [], node.func.id if isinstance(node.func, ast.Name) else "")))
	return _written(text, edits) if edits else None


# What a control is asked with by a method it does not have, and the one that is meant.
_MEANT = {
	"wx.TextCtrl": {"SetLabel": "SetValue", "SetLabelText": "SetValue"}, "wx.Choice": {"GetValue": "GetStringSelection", "SetValue": "SetStringSelection"},
	"wx.ListBox": {"GetValue": "GetStringSelection", "SetValue": "SetStringSelection"}, "wx.RadioBox": {"GetValue": "GetStringSelection", "SetValue": "SetStringSelection"}}


def valued(text):
	"""The file with SetValue where SetLabel is called on a text field, and GetStringSelection where GetValue is called on a list to choose from, or None."""
	text = str(text or "")
	tree = _parsed(text) if "SetLabel" in text or "GetValue" in text or "SetValue" in text else None
	if tree is None:
		return None
	kinds = {}
	for node in ast.walk(tree):
		if isinstance(node, (ast.Assign, ast.AnnAssign, ast.For, ast.arg, ast.withitem)):
			targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None) or getattr(node, "optional_vars", None)]
			for target in [node.arg] if isinstance(node, ast.arg) else [ast.unparse(one) for one in targets if one is not None]:
				kinds.setdefault(target, set()).add(ast.unparse(node.value.func) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) else "")
	meant = lambda func: _MEANT.get(next(iter(kinds.get(ast.unparse(func.value), ("", ""))), ""), {}).get(func.attr) if len(kinds.get(ast.unparse(func.value), ())) == 1 else None  # noqa: E731
	calls = [node.func for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and not node.keywords and len(node.args) == (0 if node.func.attr == "GetValue" else 1) and meant(node.func)]
	lines = _Lines(text)
	for func in sorted(calls, key=lambda one: (one.lineno, one.col_offset), reverse=True):
		lines.swap(func, ast.unparse(func.value) + "." + meant(func))
	return lines.text() if calls else None


def _fields(tree):
	"""{how a field is named in the code: the call that makes it} for every wx.TextCtrl that is given its name once."""
	made, others = {}, set()
	for node in ast.walk(tree):
		if isinstance(node, (ast.Assign, ast.AnnAssign, ast.For, ast.arg, ast.withitem)):
			targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None) or getattr(node, "optional_vars", None)]
			for target in [node.arg] if isinstance(node, ast.arg) else [ast.unparse(one) for one in targets if one is not None]:
				call = node.value if isinstance(node, ast.Assign) else None
				if target in made or not (isinstance(call, ast.Call) and ast.unparse(call.func) == "wx.TextCtrl"):
					others.add(target)
				else:
					made[target] = call
	return {name: call for name, call in made.items() if name not in others}


def _written(text, edits):
	"""text with parts of it written anew: [(node, new)]."""
	raw = text.encode("utf-8")
	starts = [0]
	for line in raw.split(b"\n"):
		starts.append(starts[-1] + len(line) + 1)
	spans = sorted(((starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset, new) for node, new in edits), reverse=True)
	for first, last, new in spans:
		raw = raw[:first] + new.encode("utf-8") + raw[last:]
	made = raw.decode("utf-8")
	return made if _parsed(made) is not None else None


_NO_ARGUMENT = {"readonly": "wx.TE_READONLY", "read_only": "wx.TE_READONLY", "readOnly": "wx.TE_READONLY", "multiline": "wx.TE_MULTILINE", "multi_line": "wx.TE_MULTILINE"}


def styled(text):
	"""The file where a wx.TextCtrl gets as its style what it was given as an argument it does not have, and where a field that only shows several lines is
	made for several lines; or None."""
	text = str(text or "")
	tree = _parsed(text) if "TextCtrl" in text else None
	if tree is None:
		return None
	fields = _fields(tree)
	# The fields that get a text with an end of a line in it, given there or in the line of the same function that makes the text.
	several = set()
	for function in [node for node in ast.walk(tree) if isinstance(node, _FUNCTIONS)]:
		holds = lambda node: any(isinstance(one, ast.Constant) and isinstance(one.value, str) and "\n" in one.value.strip(" ") for one in ast.walk(node))  # noqa: E731
		texts = {ast.unparse(one.targets[0]) for one in ast.walk(function) if isinstance(one, ast.Assign) and len(one.targets) == 1 and holds(one.value)}
		for node in ast.walk(function):
			if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("SetValue", "ChangeValue", "AppendText", "WriteText") and len(node.args) == 1:
				if holds(node.args[0]) or ast.unparse(node.args[0]) in texts:
					several.add(ast.unparse(node.func.value))
	edits = []
	for name, call in [(name, call) for name, call in fields.items()] + [("", node) for node in ast.walk(tree) if isinstance(node, ast.Call) and ast.unparse(node.func) == "wx.TextCtrl" and node not in fields.values()]:
		segment = ast.get_source_segment(text, call) or "#"
		wrong = [one for one in call.keywords if one.arg in _NO_ARGUMENT]
		if len(call.args) > 5 or "#" in segment or any(one.arg is None for one in call.keywords) or any(isinstance(one, ast.Starred) for one in call.args) or not all(isinstance(one.value, ast.Constant) and isinstance(one.value.value, bool) for one in wrong):
			continue
		style = next((ast.unparse(one.value) for one in call.keywords if one.arg == "style"), "")
		wanted = [_NO_ARGUMENT[one.arg] for one in wrong if one.value.value]
		if name in several and "wx.TE_READONLY" in style.split(" | ") + wanted:
			wanted.append("wx.TE_MULTILINE")
		wanted = [one for one in dict.fromkeys(wanted) if one not in style]
		if not wrong and not wanted:
			continue
		node = next((one.value for one in call.keywords if one.arg == "style"), None)
		if node is not None and not isinstance(node, (ast.Name, ast.Attribute, ast.BinOp)):
			style = f"({style})"
		parts = [ast.get_source_segment(text, one) for one in call.args] + [f"{one.arg}={ast.get_source_segment(text, one.value)}" for one in call.keywords if one not in wrong and one.arg != "style"]
		flags = " | ".join(([style] if style else []) + wanted)
		edits.append((call, "wx.TextCtrl(" + ", ".join(parts + ([f"style={flags}"] if flags else [])) + ")"))
	return _written(text, edits) if edits else None


def emptied(text):
	"""The file where a field to type in no longer begins with the text of a label in it, or None. Only where the program reads what is typed there."""
	text = str(text or "")
	tree = _parsed(text) if "TextCtrl" in text and "StaticText" in text else None
	if tree is None:
		return None
	plain = lambda said: re.sub(r"[&:\s]+", " ", said).strip().lower()  # noqa: E731
	word = lambda node: node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) and plain(node.value) else None  # noqa: E731
	calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
	labels = {plain(said) for call in calls if ast.unparse(call.func) == "wx.StaticText" for said in [word(one) for one in [*call.args, *(one.value for one in call.keywords)]] if said}
	read = {ast.unparse(call.func.value) for call in calls if isinstance(call.func, ast.Attribute) and call.func.attr == "GetValue"}
	fields = {name: call for name, call in _fields(tree).items() if name in read and "TE_READONLY" not in ast.unparse(call) and not any(one.arg in _NO_ARGUMENT for one in call.keywords)}
	edits = []
	for call in fields.values():
		given = [one.value for one in call.keywords if one.arg == "value"] + call.args[2:3]
		edits += [(one, '""') for one in given if word(one) and plain(word(one)) in labels]
	for call in calls:
		if isinstance(call.func, ast.Attribute) and call.func.attr in ("SetValue", "ChangeValue") and len(call.args) == 1 and ast.unparse(call.func.value) in fields and word(call.args[0]) and plain(word(call.args[0])) in labels:
			edits.append((call.args[0], '""'))
	return _written(text, edits) if edits else None


_KEY_EVENTS = frozenset(("wx.EVT_KEY_DOWN", "wx.EVT_CHAR", "wx.EVT_CHAR_HOOK"))


def passing(text):
	"""The file where a handler of key presses passes on every key it does nothing with, or None. Only a handler that passes none on, itself or in what it calls."""
	text = str(text or "")
	tree = _parsed(text) if any(one in text for one in _KEY_EVENTS) else None
	if tree is None:
		return None
	bound = {ast.unparse(node.args[1]).split(".")[-1] for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Bind" and len(node.args) > 1 and
		ast.unparse(node.args[0]) in _KEY_EVENTS and isinstance(node.args[1], (ast.Name, ast.Attribute))}
	functions = {}
	for node in ast.walk(tree):
		if isinstance(node, ast.FunctionDef):
			functions.setdefault(node.name, []).append(node)
	skips = lambda function: any(isinstance(one, ast.Attribute) and one.attr in ("Skip", "DoAllowNextEvent", "ProcessEvent") for one in ast.walk(function))  # noqa: E731
	lines, done = _Lines(text), 0
	for name in sorted(bound & set(functions)):
		function = functions[name][0]
		if len(functions[name]) != 1 or not function.args.args or function.args.args[-1].arg == "self" or skips(function) or any(isinstance(one, (ast.Raise, ast.Yield)) for one in ast.walk(function)):
			continue
		event = function.args.args[-1].arg
		# The event handed on to a function that is not in this file, or to one that passes the key on, may be passed on there.
		handed = [ast.unparse(one.func).split(".")[-1] for one in ast.walk(function) if isinstance(one, ast.Call) and any(isinstance(given, ast.Name) and given.id == event for given in [*one.args, *(kw.value for kw in one.keywords)])]
		if any(one not in functions or any(skips(there) for there in functions[one]) for one in handed):
			continue
		last = function.body[-1]
		indent = lines._indent(last)
		step = "\t" if "\t" in indent else "    "
		if isinstance(last, ast.If):
			chain = last
			while len(chain.orelse) == 1 and isinstance(chain.orelse[0], ast.If) and lines.lines[chain.orelse[0].lineno - 1].strip().startswith("elif"):
				chain = chain.orelse[0]
			if chain.orelse:
				new = [lines._indent(chain.orelse[-1]) + f"{event}.Skip()"]
			else:
				new = [indent + "else:", indent + step + f"{event}.Skip()"]
		elif isinstance(last, (ast.Return, ast.Pass)):
			continue
		else:
			new = [indent + f"{event}.Skip()"]
		lines.edits.append((last.end_lineno, last.end_lineno, new))
		done += 1
	return lines.text() if done else None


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
