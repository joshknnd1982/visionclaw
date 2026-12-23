# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - an add-on it wrote, made to run in older versions of NVDA as well. The owner, 2026-12-22: "including making addons for
# older nvda versions back to 2017.1 or whatever nvda was out back in 2016 or so."
#
# The model writes for the NVDA of today, as always, and plain code writes that into code which runs in the older ones and in today's:
# the same file for both. Read in NVDA's own list of changes (user_docs/en/changes.md, release-2026.3.1):
#   2019.3  Python 3; every NVDA before it runs Python 2.7
#   2018.3  the decorator scriptHandler.script; before it an add-on names its keys in __gestures, which every NVDA still reads
#   2021.2  controlTypes.Role and State; before it ROLE_... and STATE_..., which 2022.1 removed
#   and the table _SINCE below, for what an add-on may use that older versions do not have
# What cannot be written so is said, with the version it needs. Nobody has run such an add-on in an old NVDA: that is said too.
import ast
import re

EARLIEST = (2016, 1)
# Add-ons are made for 2024.1 and later unless the words ask for more.
USUAL = (2024, 1)
_PYTHON3, _SCRIPT, _ROLES = (2019, 3), (2018, 3), (2021, 2)
# (a pattern of the code, the NVDA that has it first, what it is)
_SINCE = (
	(r"\bcore\.postNvdaStartup\b", (2020, 1), "waiting for NVDA's start"), (r"\bSettingsPanel\b", (2018, 2), "a page in NVDA's settings"),
	(r"\bguiHelper\b", (2016, 4), "NVDA's helper for windows"), (r"\bbrowseableMessage\b", (2016, 2), "a message in a window of its own"),
	(r"\bextensionPoints\b|\bpost_configProfileSwitch\b", (2018, 3), "NVDA's extension points"), (r"\bgetWinVer\b", (2021, 1), "asking which Windows it is"),
	(r"\bspeech\.(?:speech|sayAll|setSpeechMode|SpeechMode|speechWithoutPauses)\b", (2021, 1), "NVDA's newer speech module"), (r"\bspeech\.priorities\b|\btextUtils\b", (2019, 3), "NVDA's newer speech"),
	(r"\bdisplayString\b", (2021, 2), "the name of a kind of control in the user's language"), (r"\bMessageDialog\b", (2025, 1), "NVDA's newer message boxes"),
	(r"\bpost_browseModeStateChange\b", (2024, 1), "being told of browse mode"), (r"\bdecide_\w+|\bfilter_displaySize\b", (2023, 1), "NVDA's newer extension points"),
	(r"\bsynthChanged\b", (2023, 2), "being told of another synthesizer"))
# Modules of Python 3 with another name in Python 2.
_RENAMED = {"winreg": "_winreg", "queue": "Queue", "configparser": "ConfigParser", "builtins": "__builtin__"}
_NEW_MODULES = frozenset((
	"pathlib", "dataclasses", "enum", "asyncio", "statistics", "secrets", "zoneinfo", "graphlib", "contextvars", "concurrent", "ipaddress", "tomllib", "selectors", "html", "http", "typing_extensions"))
_NEW_METHODS = frozenset(("removeprefix", "removesuffix", "isascii", "casefold", "format_map"))


def _text(version):
	return f"{version[0]}.{version[1]}"


def wanted(text):
	"""The oldest NVDA the words ask an add-on to run in, as (year, number), or None where they ask for none older than usual."""
	said = " ".join(str(text or "").split())
	if not re.search(r"\bnvda\b", said, re.IGNORECASE):
		return None
	# A bare year counts only right after NVDA's name or "back to"; anything else may be a year the add-on is about.
	parts = re.findall(
		r"\bnvda\s+(?:versions?\s+)?20[12]\d(?:\.\d)?(?:(?:\s*,\s*|\s+(?:and|or|to|through)\s+)+(?:nvda\s+)?20[12]\d(?:\.\d)?)*|\b(?:back|down) to\s+(?:nvda\s+)?(?:version\s+)?20[12]\d(?:\.\d)?"
		r"|\b(?:for|in|with|on|from|since|supports?|and|or)\s+(?:nvda\s+)?(?:version\s+)?20[12]\d\.\d", said, re.IGNORECASE)
	found = [(int(year), int(number or 1)) for year, number in re.findall(r"\b(20[12]\d)(?:\.(\d))?\b", " ".join(parts))]
	if found:
		oldest = max(min(found), EARLIEST)
		return oldest if oldest < USUAL else None
	if re.search(r"\b(?:older|old|earlier|all|every|any)\s+(?:versions?\s+of\s+)?nvda\b|\bnvda\b[^.!?]{0,30}\b(?:older|old|earlier|all)\s+versions?\b", said, re.IGNORECASE):
		return (2017, 1)
	return None


class _Older(ast.NodeTransformer):
	"""Code of today as code that Python 2.7 and an NVDA without the script decorator run too."""

	def __init__(self, minimum):
		self.minimum, self.cannot, self.classes, self.uses = minimum, [], [], set()

	def _no(self, what):
		if what not in self.cannot:
			self.cannot.append(what)

	# --- Python ---

	def visit_JoinedStr(self, node):
		text, args = "", []
		for part in node.values:
			if isinstance(part, ast.Constant):
				text += str(part.value).replace("{", "{{").replace("}", "}}")
				continue
			spec = ""
			if part.format_spec is not None:
				if any(not isinstance(piece, ast.Constant) for piece in part.format_spec.values):
					self._no("a number whose form is worked out while the add-on runs")
				spec = ":" + "".join(str(piece.value) for piece in part.format_spec.values if isinstance(piece, ast.Constant))
			text += "{%d%s%s}" % (len(args), "!" + chr(part.conversion) if part.conversion in (114, 115) else "", spec)
			args.append(self.visit(part.value))
		if not args:
			return ast.Constant(text.replace("{{", "{").replace("}}", "}"))
		return ast.Call(ast.Attribute(ast.Constant(text), "format", ast.Load()), args, [])

	def visit_AnnAssign(self, node):
		if node.value is None:
			return None
		return ast.Assign([node.target], self.visit(node.value), lineno=node.lineno)

	def _function(self, node):
		node.returns = None
		args = node.args
		if args.kwonlyargs or args.posonlyargs:
			self._no("arguments that can only be given by their name")
		for arg in [*args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
			if arg is not None:
				arg.annotation = None
		return self.generic_visit(node)

	visit_FunctionDef = _function

	def visit_AsyncFunctionDef(self, node):
		self._no("Python's async")
		return node

	def visit_Raise(self, node):
		node.cause = None
		return self.generic_visit(node)

	def _new(what):
		def visit(self, node):
			self._no(what)
			return self.generic_visit(node)
		return visit

	visit_Nonlocal, visit_NamedExpr = _new("a value that a function inside a function changes"), _new("a value set inside a condition")
	visit_Match, visit_YieldFrom = _new("Python's match"), _new("yield from")
	visit_TryStar = _new("groups of errors")

	def visit_Starred(self, node):
		if isinstance(node.ctx, ast.Store):
			self._no("taking a list apart with a star")
		return self.generic_visit(node)

	def visit_List(self, node):
		if any(isinstance(item, ast.Starred) for item in node.elts) and isinstance(node.ctx, ast.Load):
			self._no("a star inside a list")
		return self.generic_visit(node)

	visit_Tuple = visit_Set = visit_List

	def visit_Set(self, node):
		return self.generic_visit(node)

	def visit_Dict(self, node):
		if None in node.keys:
			self._no("a dictionary inside a dictionary")
		return self.generic_visit(node)

	def visit_Name(self, node):
		if node.id in ("FileNotFoundError", "PermissionError", "FileExistsError", "IsADirectoryError", "NotADirectoryError", "ConnectionError", "TimeoutError"):
			node.id = "EnvironmentError"
		return node

	def visit_Attribute(self, node):
		if node.attr in _NEW_METHODS:
			self._no(f"the text function {node.attr}")
		if isinstance(node.value, ast.Name) and node.value.id == "controlTypes" and node.attr in ("Role", "State"):
			self.uses.add("names")
			return ast.Name("_" + node.attr, ast.Load())
		return self.generic_visit(node)

	def visit_Import(self, node):
		plain, tries = [], []
		for item in node.names:
			first = item.name.split(".")[0]
			if first in ("typing", "__future__"):
				continue
			if item.name in _RENAMED:
				tries.append(ast.parse(f"try:\n\timport {item.name}{' as ' + item.asname if item.asname else ''}\nexcept ImportError:\n\timport {_RENAMED[item.name]} as {item.asname or item.name}").body[0])
			elif first in _NEW_MODULES:
				self._no(f"Python's module {first}")
			else:
				plain.append(item)
		return ([ast.Import(plain)] if plain else []) + tries

	def visit_ImportFrom(self, node):
		first = (node.module or "").split(".")[0]
		if first in ("typing", "__future__"):
			return None
		if first in _NEW_MODULES or first in _RENAMED:
			self._no(f"Python's module {first}")
			return node
		if node.module == "scriptHandler":
			node.names = [item for item in node.names if item.name != "script"]
			return node if node.names else None
		if node.module == "controlTypes" and any(item.name in ("Role", "State") for item in node.names):
			self.uses.add("names")
			for item in node.names:
				if item.name in ("Role", "State"):
					self.uses.add((item.asname or item.name, "_" + item.name))
			node.names = [item for item in node.names if item.name not in ("Role", "State")]
			return node if node.names else None
		return node

	def visit_Call(self, node):
		if isinstance(node.func, ast.Name) and node.func.id == "super" and not node.args and self.classes:
			node.args = [ast.Name(self.classes[-1], ast.Load()), ast.Name("self", ast.Load())]
		return self.generic_visit(node)

	# --- NVDA ---

	def visit_ClassDef(self, node):
		self.classes.append(node.name)
		if not node.bases:
			node.bases = [ast.Name("object", ast.Load())]
		keys, body = {}, []
		for item in node.body:
			after = []
			if isinstance(item, ast.FunctionDef):
				kept = []
				for decorator in item.decorator_list:
					call = decorator if isinstance(decorator, ast.Call) else None
					if call is None or getattr(call.func, "id", getattr(call.func, "attr", "")) != "script":
						kept.append(decorator)
						continue
					facts = {word.arg: word.value for word in call.keywords}
					for index, name in enumerate(("description", "category", "gesture", "gestures")):
						if index < len(call.args):
							facts.setdefault(name, call.args[index])
					for key in [facts.get("gesture"), *getattr(facts.get("gestures"), "elts", [])]:
						if isinstance(key, ast.Constant) and key.value:
							keys[key.value] = item.name[len("script_"):]
						elif key is not None and not isinstance(key, ast.Constant):
							self._no("a key that is worked out while the add-on runs")
					for name, fact in (("description", "__doc__"), ("category", "category")):
						if facts.get(name) is not None and not (isinstance(facts[name], ast.Constant) and facts[name].value is None):
							after.append(ast.Assign([ast.Attribute(ast.Name(item.name, ast.Load()), fact, ast.Store())], facts[name], lineno=item.lineno))
				item.decorator_list = kept
			body += [item, *after]
		if keys:
			there = next((item for item in body if isinstance(item, ast.Assign) and getattr(item.targets[0], "id", "") == "__gestures" and isinstance(item.value, ast.Dict)), None)
			if there is None:
				there = ast.Assign([ast.Name("__gestures", ast.Store())], ast.Dict([], []), lineno=node.lineno)
				body.insert(1 if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) else 0, there)
			for key, name in keys.items():
				there.value.keys.append(ast.Constant(key))
				there.value.values.append(ast.Constant(name))
		node.body = body
		node = self.generic_visit(node)
		self.classes.pop()
		return node


_NAMES = (
	"# NVDA 2021.2 and later have controlTypes.Role and State, older ones ROLE_... and STATE_...\n"
	"try:\n\t_Role, _State = controlTypes.Role, controlTypes.State\nexcept AttributeError:\n\tclass _Names(object):\n\t\tdef __init__(self, start):\n\t\t\tself._start = start\n\n"
	"\t\tdef __getattr__(self, name):\n\t\t\treturn vars(controlTypes)[self._start + name]\n\t_Role, _State = _Names(\"ROLE_\"), _Names(\"STATE_\")\n")


class Cannot(Exception):
	"""The add-on cannot be written for a version that old. least: the oldest that has what it uses, or None; what: in plain words."""

	def __init__(self, what, least=None):
		super().__init__(what)
		self.what, self.least = what, least


def needs(source, minimum):
	"""(the oldest NVDA that has everything the code uses, what of it is newer than minimum), or (minimum, "")."""
	found = [(version, what) for pattern, version, what in _SINCE if version > minimum and re.search(pattern, source)]
	return max(found) if found else (minimum, "")


def convert(source, minimum):
	"""An add-on's code as code that runs from minimum on and in the NVDA of today. Raises Cannot."""
	least, what = needs(source, minimum)
	if what:
		raise Cannot(f"it uses {what}, which NVDA has since {_text(least)}", least)
	if minimum >= _ROLES:
		return source
	tree = ast.parse(source)
	header = "\n".join(line for line in source.splitlines()[:12] if line.startswith("#") and "coding" not in line)
	change = _Older(minimum)
	tree = ast.fix_missing_locations(change.visit(tree))
	if change.cannot:
		raise Cannot("it uses " + " and ".join(change.cannot[:2]) + ", which Python 2 of those versions does not know", _PYTHON3 if minimum < _PYTHON3 else None)
	lines = []
	for line in ast.unparse(tree).splitlines():
		spaces = len(line) - len(line.lstrip(" "))
		lines.append("\t" * (spaces // 4) + line.lstrip(" "))
	body = "\n".join(lines)
	if "names" in change.uses:
		names = _NAMES + "".join(f"{own} = {name}\n" for own, name in sorted(item for item in change.uses if isinstance(item, tuple)))
		at = [index for index, line in enumerate(lines) if re.match(r"(?:import|from) ", line)]
		if not re.search(r"^import .*\bcontrolTypes\b", body, re.MULTILINE):
			names = "import controlTypes\n" + names
		last = at[-1] + 1 if at else 0
		body = "\n".join(lines[:last]) + "\n\n" + names + "\n" + "\n".join(lines[last:])
	return (
		"# -*- coding: utf-8 -*-\n" + (header + "\n" if header else "")
		+ f"# Made to run in NVDA {_text(minimum)} and later.\nfrom __future__ import division, unicode_literals\n" + body.strip() + "\n")


def said(version_):
	return _text(version_)


def version(text):
	"""(year, number) of a version as said() writes it."""
	year, number = str(text).split(".")[:2]
	return int(year), int(number)


def madeFor(version, asked=None, why=""):
	"""Said in the question and afterwards."""
	text = f"It is made for NVDA {_text(version)} and later. VisionClaw could only try it in the NVDA that runs now."
	return (f"You asked for NVDA {_text(asked)}, but {why}. " if asked and asked != version else "") + text


def fit(source, minimum):
	"""(the code for the oldest NVDA that can be reached, that version, why it is not the one asked for or "")."""
	why, reached = "", minimum
	for _try in range(4):
		try:
			return convert(source, reached), reached, why
		except Cannot as e:
			why = why or e.what
			if e.least is None or e.least <= reached:
				break
			reached = e.least
			if reached >= USUAL:
				break
	return source, USUAL, why
