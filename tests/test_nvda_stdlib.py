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

A module inside one of Python's packages is held against the list too: NVDA ships xml with xml.etree, xml.parsers and
xml.sax, but not xml.dom, which pypdf imports (found on 2026-12-16, Phase 2a of docs/PLAN-chatbot.md). Such an import
is let through only inside a try whose except catches ImportError, which is how an optional module is imported with a
fallback; the old check of the top-level name stands for every import, guarded or not.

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


def inside():
	"""The modules inside Python's packages that NVDA ships, and the packages they are in."""
	with open(os.path.join(HERE, "nvda_stdlib.json"), encoding="utf-8") as handle:
		names = set(json.load(handle)["submodules"])
	return names, {name.split(".")[0] for name in names}


_CATCHES = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def _guards(handler):
	"""Whether an except clause catches a failed import."""
	kind = handler.type
	if kind is None:
		return True
	kinds = kind.elts if isinstance(kind, ast.Tuple) else [kind]
	return any(isinstance(one, ast.Name) and one.id in _CATCHES for one in kinds)


def dottedImports(source):
	"""(dotted module name, line, whether it is inside a try that catches a failed import) for every absolute import of
	a module inside a package: "xml.dom.minidom", "xml.dom"."""
	found = []

	def visit(node, guarded):
		if isinstance(node, ast.Try) or type(node).__name__ == "TryStar":
			catches = any(_guards(handler) for handler in node.handlers)
			for child in node.body:
				visit(child, guarded or catches)
			for child in node.handlers + node.orelse + node.finalbody:
				visit(child, guarded)
			return
		if isinstance(node, ast.Import):
			for alias in node.names:
				if "." in alias.name:
					found.append((alias.name, node.lineno, guarded))
		elif isinstance(node, ast.ImportFrom) and not node.level and node.module and "." in node.module:
			found.append((node.module, node.lineno, guarded))
		for child in ast.iter_child_nodes(node):
			visit(child, guarded)

	visit(ast.parse(source), False)
	return found


def missingInside(names, packages, source):
	"""The modules inside Python's packages that a file imports unguarded and NVDA's Python does not have."""
	standard = set(getattr(sys, "stdlib_module_names", ()))
	problems = []
	for dotted, line, guarded in dottedImports(source):
		parts = dotted.split(".")
		if guarded or parts[0] not in standard or parts[0] not in packages:
			continue
		for end in range(2, len(parts) + 1):
			if ".".join(parts[:end]) not in names:
				problems.append((".".join(parts[:end]), line))
				break
	return problems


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
	# Inside a package: xml.etree is there, xml.dom is not; guarded by a try that catches ImportError, it may be
	# imported, since the add-on then goes on without it.
	names, packages = inside()
	assert "xml.etree.ElementTree" in names and "xml.parsers.expat" in names and "xml.dom" not in names
	assert missingInside(names, packages, "from xml.dom.minidom import Document\n") == [("xml.dom", 1)]
	assert missingInside(names, packages, "def f():\n\timport xml.dom.minidom\n") == [("xml.dom", 2)]
	assert missingInside(names, packages, "from xml.etree import ElementTree\nimport os.path\n") == []
	assert missingInside(names, packages, "try:\n\tfrom xml.dom.minidom import Document\nexcept ImportError:\n\tpass\n") == []
	assert missingInside(names, packages, "try:\n\tfrom xml.dom.minidom import Document\nexcept KeyError:\n\tpass\n") == [
		("xml.dom", 2)]
	# The old check of the top-level name stands for a guarded import too.
	assert missing(have, "try:\n\timport symtable\nexcept ImportError:\n\tpass\n") == [("symtable", 2)]


def testAddon():
	_data, have = shipped()
	known, packages = inside()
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
			for module, line in missingInside(known, packages, source):
				problems.append(
					f"{os.path.relpath(path, ROOT)}:{line} imports {module}, which NVDA's Python does not have, outside a try "
					"that catches ImportError")
	assert not problems, "\n".join(problems)


if __name__ == "__main__":
	testList()
	testAddon()
	print("OK")
