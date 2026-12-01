# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every module of Python's own that the add-on imports is one NVDA's Python has.

NVDA's build leaves out some of Python's standard modules. VisionClaw 1.23.0 and 1.23.1 imported symtable in
claw/codeplan.py, which NVDA 2026.3.1 does not ship: NVDA said "No module named 'symtable'" at start-up, loaded none of
VisionClaw, and none of its commands worked or was listed under Input gestures. Plain Python has every standard module,
so no other test could see it.

The modules NVDA ships are in tests/nvda_stdlib.json, written by tools/write_nvda_stdlib.py from an installed NVDA;
Python's built-in modules, which are inside python3x.dll, are taken from the Python running this test. Every import of
every file of the add-on is read, also one inside a function, since it fails as soon as that function runs.

  python tests/test_nvda_stdlib.py
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ADDON = os.path.join(ROOT, "addon")


def shipped():
	with open(os.path.join(HERE, "nvda_stdlib.json"), encoding="utf-8") as handle:
		data = json.load(handle)
	return data, set(data["modules"])


def imports(source):
	"""The top-level names of every absolute import in a file, with its line."""
	for node in ast.walk(ast.parse(source)):
		if isinstance(node, ast.Import):
			for alias in node.names:
				yield alias.name.split(".")[0], node.lineno
		elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
			yield node.module.split(".")[0], node.lineno


def missing(have, source):
	"""The standard modules a file imports that NVDA's Python does not have."""
	standard = set(getattr(sys, "stdlib_module_names", ()))
	builtin = set(sys.builtin_module_names)
	return [(name, line) for name, line in imports(source)
		if name in standard and name not in builtin and name not in have]


def testList():
	data, have = shipped()
	assert data["nvda"] and data["python"].startswith("3."), data
	# The list was read from a real NVDA: its own modules and the standard ones it does ship are in it.
	for name in ("api", "ui", "config", "globalPluginHandler", "ast", "json", "re", "zipfile", "ctypes", "wx"):
		assert name in have, name
	# The one that broke VisionClaw 1.23.0 is not, so that this test would have failed on it.
	assert "symtable" not in have
	assert missing(have, "import symtable\n") == [("symtable", 1)]
	assert missing(have, "def f():\n\tfrom symtable import symtable\n") == [("symtable", 2)]
	assert missing(have, "import ast, json\nfrom . import symtable\n") == []


def testAddon():
	_data, have = shipped()
	if not hasattr(sys, "stdlib_module_names"):
		raise SystemExit("This test needs Python 3.10 or later.")
	problems = []
	for here, _dirs, names in os.walk(ADDON):
		for name in names:
			if not name.endswith(".py"):
				continue
			path = os.path.join(here, name)
			with open(path, encoding="utf-8") as handle:
				source = handle.read()
			for module, line in missing(have, source):
				problems.append(f"{os.path.relpath(path, ROOT)}:{line} imports {module}, which NVDA's Python does not have")
	assert not problems, "\n".join(problems)


if __name__ == "__main__":
	testList()
	testAddon()
	print("OK")
