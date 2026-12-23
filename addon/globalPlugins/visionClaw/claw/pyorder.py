# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw - a Python program that would stop as soon as it is started, because its window uses something before it was made.

Found on 2026-12-23 with the real Qwen3 14B, which wrote a talking timer: __init__ calls self.InitUI(), which puts self.text_ctrl into the
window, and makes self.text_ctrl only afterwards. The file is valid Python, so nothing noticed it, and the user would have heard of an
error only when they started the program. Plain code reads for certain where that is, and moves the call behind what it needs where
nothing in between needs the call; else Goose is told (builder.py).

The same timer then stopped a second time: labels made on a panel were put into a sizer of the window itself, which wxPython refuses. Told so in
wxPython's own words, the real 14B wrote the same again. Plain code gives such controls the right window (parented).

A third one, inside NVDA the same day: self.timer = wx.Timer(self) and then self.timer.Bind(wx.EVT_TIMER, ...). A wx.Timer that was given an owner sends its
event to the owner and never to itself, and the event of a timer goes no further up, so the program started without an error and never counted. Plain
code binds it where the event arrives (timed), and says where nothing is bound at all (idle). No NVDA imports.
"""
import ast
import re

_NESTED = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def _own(node, me):
	return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == me


def _walk(node):
	"""Every part of a statement that is worked out when it runs, and nothing of a function that is only made there."""
	yield node
	for child in ast.iter_child_nodes(node):
		if not isinstance(child, _NESTED):
			yield from _walk(child)


def _steps(statements):
	"""(what runs for certain, whether it is certain) for each statement, in order."""
	for statement in statements:
		if isinstance(statement, _NESTED):
			continue
		if isinstance(statement, (ast.If, ast.While)):
			yield statement.test, True
			parts, sure = statement.body + statement.orelse, False
		elif isinstance(statement, (ast.For, ast.AsyncFor)):
			yield statement.iter, True
			parts, sure = statement.body + statement.orelse, False
		elif isinstance(statement, (ast.With, ast.AsyncWith)):
			for item in statement.items:
				yield item.context_expr, True
			parts, sure = statement.body, True
		elif isinstance(statement, ast.Try):
			parts, sure = statement.body + [one for handler in statement.handlers for one in handler.body] + statement.orelse + statement.finalbody, False
		else:
			yield statement, True
			continue
		for step, certain in _steps(parts):
			yield step, sure and certain


class _Uses:
	"""What a method of a class uses and makes of self, with the methods it calls."""

	def __init__(self, methods):
		self.methods = methods

	def of(self, statements, me, seen=()):
		needs, may, made = set(), set(), set()
		for step, certain in _steps(statements):
			parts, called = list(_walk(step)), []
			# A method that is only named, as in self.Bind(wx.EVT_BUTTON, self.onRoll), does not run now.
			runs = {id(node.func) for node in parts if isinstance(node, ast.Call)}
			for node in parts:
				if _own(node, me):
					if isinstance(node.ctx, ast.Load):
						if node.attr in self.methods:
							if id(node) in runs:
								called.append(node.attr)
						elif node.attr not in made:
							(needs if certain else may).add(node.attr)
					elif certain:
						made.add(node.attr)
					else:
						may.add(node.attr)
			for name in called:
				if name not in seen:
					other = self.methods[name]
					if other.args.args:
						theirs = self.of(other.body, other.args.args[0].arg, seen + (name,))
						(needs if certain else may).update(theirs[0] - made)
						may |= theirs[1]
						made |= theirs[2] if certain else set()
		return needs, may, made


def _found(tree):
	"""(class, the call in __init__, what it needs, the place in __init__'s body where the last of it is made, whether the call may go behind it)."""
	for one in ast.walk(tree):
		if not isinstance(one, ast.ClassDef) or one.keywords:
			continue
		bases = [ast.unparse(base) for base in one.bases]
		if any(base != "object" and not base.startswith("wx.") for base in bases):
			continue  # what another class makes is not known here
		methods = {}
		for item in one.body:
			if isinstance(item, ast.FunctionDef):
				methods[item.name] = item
		start = methods.get("__init__")
		if start is None or not start.args.args or any(name in methods for name in ("__getattr__", "__getattribute__")):
			continue
		known = {target.id for item in one.body if isinstance(item, (ast.Assign, ast.AnnAssign)) for target in (item.targets if isinstance(item, ast.Assign) else [item.target]) if isinstance(target, ast.Name)} | {"__class__", "__dict__"}
		me, uses, body = start.args.args[0].arg, _Uses(methods), start.body
		for at, statement in enumerate(body):
			call = statement.value if isinstance(statement, ast.Expr) else None
			if not (isinstance(call, ast.Call) and _own(call.func, me) and call.func.attr in methods):
				continue
			before = uses.of(body[:at], me)
			needs, _may, made = uses.of([statement], me)
			later = {}
			for place in range(at + 1, len(body)):
				if isinstance(body[place], (ast.Assign, ast.AnnAssign)):
					for target in body[place].targets if isinstance(body[place], ast.Assign) else [body[place].target]:
						if _own(target, me):
							later.setdefault(target.attr, place)
			# wxPython's own names begin with a capital letter: what does not is the program's own.
			missing = {name for name in needs if name in later and name not in known | before[1] | before[2] and not (bases and name[:1].isupper())}
			if not missing:
				continue
			until = max(later[name] for name in missing)
			between = uses.of(body[at + 1:until + 1], me)
			changes = made | _may
			alone = not call.args and not call.keywords and not any(isinstance(node, (ast.Return, ast.Raise)) for step in body[at + 1:until + 1] for node in _walk(step))
			yield one, statement, sorted(missing), body[until], alone and not (between[0] | between[1]) & changes


def stops(text):
	"""What stops a Python file as soon as it is started, as a sentence for the model, or ""."""
	try:
		found = list(_found(ast.parse(str(text or ""))))
	except (SyntaxError, ValueError, RecursionError):
		return ""
	return " ".join(
		f"In line {call.lineno}, the class {one.name} calls {ast.unparse(call)} before " + " and ".join("self." + name for name in names) + f" {'is' if len(names) == 1 else 'are'} made, so the program stops with an error as soon as it "
		f"starts: make {'it' if len(names) == 1 else 'them'} first." for one, call, names, _until, _may in found[:3])


def ordered(text):
	"""The file with such a call moved behind what it needs, or None where there is none or something in between needs the call."""
	text = str(text or "")
	made = None
	for _round in range(5):
		try:
			found = next((item for item in _found(ast.parse(text)) if item[4]), None)
		except (SyntaxError, ValueError, RecursionError):
			return None
		if found is None:
			break
		lines = text.split("\n")
		_one, call, _names, until, _may = found
		# Only a call that stands in lines of its own.
		if lines[call.lineno - 1][:call.col_offset].strip() or lines[call.end_lineno - 1].rstrip("\r")[call.end_col_offset:].strip() or call.lineno != call.end_lineno:
			return made
		line = lines[call.lineno - 1]
		lines.insert(until.end_lineno, line)
		del lines[call.lineno - 1]
		text = "\n".join(lines)
		try:
			ast.parse(text)
		except (SyntaxError, ValueError):
			return made
		made = text
	return made


# --- Controls on another window than the sizer they are put into ---

def _mismatched(tree):
	"""(the first argument of a control's call that has to be another window, that window) for each control that is put into a sizer of another window than the one it
	was made on, at which wxPython stops with an error. What is not certain is left out."""
	for one in ast.walk(tree):
		if not isinstance(one, ast.ClassDef):
			continue
		made, sizers, boxes, adds, sets = {}, {}, set(), [], []
		for function in one.body:
			if not isinstance(function, ast.FunctionDef):
				continue
			def called(expression, here=function.name):
				"""A name as it is meant in the whole class: self.x everywhere, a local name only in its function."""
				if isinstance(expression, ast.Name):
					return "self" if expression.id == "self" else f"{here}:{expression.id}"
				return ast.unparse(expression) if _own(expression, "self") else ""
			for node in ast.walk(function):
				if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.value, ast.Call):
					name, kind = called(node.targets[0]), ast.unparse(node.value.func)
					if not name or not kind.startswith("wx."):
						continue
					if kind.endswith("Sizer"):
						sizers.setdefault(name, []).append(node.value)
						if "Static" in kind:
							boxes.add(name)
					elif node.value.args:
						made.setdefault(name, []).append((node.value.args[0], called(node.value.args[0]), function.name))
				elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
					if node.func.attr in ("Add", "Insert", "Prepend"):
						adds.append((called(node.func.value), called(node.args[1] if node.func.attr == "Insert" and len(node.args) > 1 else node.args[0])))
					elif node.func.attr in ("SetSizer", "SetSizerAndFit"):
						sets.append((called(node.func.value), called(node.args[0]), node, function.name))
		for window, sizer, call, where in sets:
			if not window or len(sizers.get(sizer, ())) != 1 or sum(1 for item in sets if item[1] == sizer) != 1:
				continue
			within, inside = {sizer}, True
			while inside:
				more = {child for parent, child in adds if parent in within and child in sizers} - within
				within |= more
				inside = bool(more)
			if within & boxes:
				continue
			children = [made[child] for parent, child in adds if parent in within and child in made]
			if any(len(items) != 1 or not items[0][1] for items in children):
				continue
			wrong = [items[0] for items in children if items[0][1] != window]
			if not wrong:
				continue
			parents = {items[0][1] for items in children}
			if len(parents) == 1 and (parents == {"self"} or not next(iter(parents)).count(":") or next(iter(parents)).split(":")[0] == where):
				# All of them are on one window, and the sizer was given to another: it is given to theirs.
				yield call.func.value, next(iter(parents)).split(":")[-1]
				continue
			for argument, _theirs, function in wrong:
				if ":" not in window or window.split(":")[0] == function:
					yield argument, window.split(":")[-1]


def parented(text):
	"""The file with such controls made on the window their sizer belongs to, or None where nothing was to be done."""
	text = str(text or "")
	try:
		found = {(node.lineno, node.col_offset, node.end_col_offset): right for node, right in _mismatched(ast.parse(text)) if node.lineno == node.end_lineno}
	except (SyntaxError, ValueError, RecursionError):
		return None
	if not found:
		return None
	lines = text.split("\n")
	for (line, start, end), right in sorted(found.items(), reverse=True):
		raw = lines[line - 1].encode("utf-8")
		lines[line - 1] = (raw[:start] + right.encode("utf-8") + raw[end:]).decode("utf-8")
	made = "\n".join(lines)
	try:
		return made if not list(_mismatched(ast.parse(made))) else None
	except (SyntaxError, ValueError, RecursionError):
		return None


# --- Timers whose event arrives nowhere ---

_TIMER, _EVENT = "wx.Timer", "EVT_TIMER"


def _timerParts(tree):
	"""(timers, binds, plain) of each class, and of what stands outside of classes. timers: {name: [(its owner's name, "" for none; the call; the
	function it is in)]}; binds: [(the call to Bind, the name it is bound on, the source's name or None, the function)]; plain: the names made
	by a call, which are no second name of another thing. A name is as it is meant in the whole class: self.x everywhere, a local name in its function."""
	outside = [node for node in tree.body if not isinstance(node, ast.ClassDef)]
	for body in [one.body for one in ast.walk(tree) if isinstance(one, ast.ClassDef)] + [outside]:
		functions = [("", node) for node in body if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))] + [
			(node.name, node) for node in body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
		timers, binds, plain, copied = {}, [], set(), set()
		for where, function in functions:
			me = function.args.args[0].arg if where and body is not outside and function.args.args else ""
			own = {node.id for node in ast.walk(function) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)} | ({item.arg for item in function.args.args} if where else set())

			def called(expression, me=me, own=own, where=where):
				if isinstance(expression, ast.Name):
					return "self" if me and expression.id == me else f"{where}:{expression.id}" if expression.id in own else f":{expression.id}"
				return "self." + expression.attr if me and _own(expression, me) else ""
			for node in ast.walk(function):
				if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
					for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
						name = called(target)
						if not name:
							continue
						(plain if isinstance(node.value, ast.Call) else copied if not isinstance(node.value, ast.Constant) else set()).add(name)
						if isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == _TIMER:
							given = node.value.args[0] if node.value.args else next((word.value for word in node.value.keywords if word.arg == "owner"), None)
							timers.setdefault(name, []).append(("" if given is None else called(given) or "?", node.value, where))
				elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Bind" and node.args and ast.unparse(node.args[0]).endswith(_EVENT):
					source = node.args[2] if len(node.args) > 2 else next((word.value for word in node.keywords if word.arg == "source"), None)
					sure = len(node.args) <= 3 and not any(word.arg not in ("source", "handler") for word in node.keywords)
					binds.append((node, called(node.func.value) if sure else "", None if source is None else called(source) or "?", where))
		if timers:
			yield timers, binds, plain - copied


def _arrives(name, here):
	"""How a thing is called in a function, from its name in the whole class, or "" where it is not known there."""
	where, _sign, rest = name.rpartition(":")
	return name if name == "self" or name.startswith("self.") else rest if not where or where == here else ""


def timed(text):
	"""The file with the event of each timer bound where it arrives, or None where nothing was to be done or it is not certain."""
	text = str(text or "")
	if _EVENT not in text or re.search(r"\bSetOwner\b|\bEVT_TIMER\s*\(|\bwx\.Timer\s*=", text):
		return None
	try:
		parts = list(_timerParts(ast.parse(text)))
	except (SyntaxError, ValueError, RecursionError):
		return None
	edits = {}  # (line, start, end), counted in bytes: the new text
	for timers, binds, plain in parts:
		sure = lambda name: name == "self" or name in plain
		for call, on, source, where in binds:
			name = on if on in timers else source if source in timers else next(iter(timers)) if source is None and len(timers) == 1 else ""
			owners = {owner for owner, _made, _where in timers.get(name, ())}
			if not on or len(owners) != 1 or not sure(on):
				continue
			owner, spot = next(iter(owners)), call.func.value
			if owner == "" and on != name and source == name:
				# Made without an owner, so its event comes to the timer itself: it is given the one it is bound on.
				made = [(made, _arrives(on, there)) for _owner, made, there in timers[name]]
				if all(to for _made, to in made):
					edits.update({(node.func.end_lineno, node.func.end_col_offset, node.func.end_col_offset + 2): f"({to})" for node, to in made if not node.args and not node.keywords and node.end_col_offset == node.func.end_col_offset + 2})
				continue
			to = _arrives(owner, where) if owner and owner != name and sure(owner) else ""
			if not to or on == owner or spot.lineno != spot.end_lineno or not sure(name):
				continue
			edits[(spot.lineno, spot.col_offset, spot.end_col_offset)] = to
			if source is None and on == name:
				last = max((call.args[-1:] + [word.value for word in call.keywords]), key=lambda node: (node.end_lineno, node.end_col_offset))
				edits[(last.end_lineno, last.end_col_offset, last.end_col_offset)] = f", source={ast.unparse(spot)}"
	if not edits:
		return None
	lines = text.split("\n")
	for (line, start, end), new in sorted(edits.items(), reverse=True):
		raw = lines[line - 1].encode("utf-8")
		lines[line - 1] = (raw[:start] + new.encode("utf-8") + raw[end:]).decode("utf-8")
	made = "\n".join(lines)
	try:
		ast.parse(made)
	except (SyntaxError, ValueError, RecursionError):
		return None
	return made


_ASKS = frozenset(("SpinCtrl", "SpinCtrlDouble", "Slider", "ComboBox", "Choice", "ListBox", "RadioBox", "RadioButton", "CheckBox", "SearchCtrl", "TextEntryDialog", "NumberEntryDialog", "GetTextFromUser", "GetNumberFromUser", "Gauge"))
_PUTS = frozenset(("SetValue", "ChangeValue", "AppendText", "WriteText", "Replace", "LoadFile", "SetLabel"))
_READONLY = "wx.TE_READONLY"


def _reached(tree):
	"""The names of the functions a timer calls, with those they call."""
	bodies = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
	todo = [ast.unparse(node.args[1]).split(".")[-1] for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(
		node.func, ast.Attribute) and node.func.attr == "Bind" and len(node.args) > 1 and ast.unparse(node.args[0]).endswith(_EVENT)]
	found = set()
	while todo:
		name = todo.pop()
		if name in bodies and name not in found:
			found.add(name)
			todo += [ast.unparse(node.func).split(".")[-1] for node in ast.walk(bodies[name]) if isinstance(node, ast.Call)]
	return found


def typable(text):
	"""The file with the one field its number is read from open for typing, or None where nothing was to be done or it is not certain. Found inside NVDA on
	2026-12-23: the timer of the real Qwen3 14B read how long it runs from a field that is read-only and says 0, so nobody could ever start it. Only where
	the program has no other way in, and nothing but a nought or its own timer ever puts anything into that field: a calculator's display is left alone."""
	text = str(text or "")
	if _READONLY not in text or not re.search(r"\b(?:int|float)\s*\(", text):
		return None
	try:
		tree = ast.parse(text)
	except (SyntaxError, ValueError, RecursionError):
		return None
	calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
	if any(ast.unparse(call.func).split(".")[-1] in _ASKS for call in calls):
		return None
	nothing = lambda node: isinstance(node, ast.Constant) and str(node.value).strip(" 0.:") == ""  # noqa: E731
	fields = [node for node in ast.walk(tree) if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "wx.TextCtrl"]
	shut = [node for node in fields if _READONLY in ast.unparse(node.value)]
	read = {ast.unparse(call.args[0].func.value) for call in calls if isinstance(call.func, ast.Name) and call.func.id in ("int", "float") and call.args and isinstance(call.args[0], ast.Call) and isinstance(
		call.args[0].func, ast.Attribute) and call.args[0].func.attr == "GetValue"}
	if len(shut) != 1 or len(fields) != 1 or ast.unparse(shut[0].targets[0]) not in read:
		return None
	name, made = ast.unparse(shut[0].targets[0]), shut[0].value
	begins = next((word.value for word in made.keywords if word.arg == "value"), made.args[2] if len(made.args) > 2 else None)
	style = next((word.value for word in made.keywords if word.arg == "style"), None)
	if style is None or begins is not None and not nothing(begins):
		return None
	ticks = _reached(tree)
	own = {id(call) for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in ticks for call in ast.walk(node)}
	for call in calls:
		if isinstance(call.func, ast.Attribute) and call.func.attr in _PUTS and ast.unparse(call.func.value) == name and id(call) not in own and not (call.args and nothing(call.args[0])):
			return None
	edits = [(node, "0") for node in ast.walk(style) if isinstance(node, ast.Attribute) and ast.unparse(node) == _READONLY]
	if begins is not None and begins.value != "":
		edits.append((begins, '""'))  # what is typed would else stand beside the nought
	lines = text.split("\n")
	for node, new in sorted(edits, key=lambda edit: (edit[0].lineno, edit[0].col_offset), reverse=True):
		if node.lineno != node.end_lineno:
			return None
		raw = lines[node.lineno - 1].encode("utf-8")
		lines[node.lineno - 1] = (raw[:node.col_offset] + new.encode("utf-8") + raw[node.end_col_offset:]).decode("utf-8")
	made = "\n".join(lines)
	try:
		ast.parse(made)
	except (SyntaxError, ValueError, RecursionError):
		return None
	return made


def idle(text):
	"""A timer that is started though nothing in the file is bound to its event, as a sentence for the model, or ""."""
	text = str(text or "")
	if _TIMER not in text or re.search(r"EVT_TIMER|\bNotify\b|\bSetOwner\b|\bwxEVT_TIMER\b", text):
		return ""
	try:
		tree = ast.parse(text)
		names = {ast.unparse(target) for node in ast.walk(tree) if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == _TIMER for target in node.targets}
		started = next((node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("Start", "StartOnce") and ast.unparse(node.func.value) in names), None)
	except (SyntaxError, ValueError, RecursionError):
		return ""
	return "" if started is None else (
		f"In line {started.lineno}, {ast.unparse(started.func.value)} is started and nothing happens each time it runs out, because nothing is bound to its event: bind wx.EVT_TIMER on the window the timer was made with, with the timer as the source.")
