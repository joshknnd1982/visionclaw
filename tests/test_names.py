# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every name a file of the add-on uses is one it has: imported, made in the file, or Python's own. Found inside NVDA on 2026-12-22: the
description window's questions all ended in "NameError: name 'intent' is not defined", because __init__.py used claw/intent.py without
importing it, and the tests stood in for the function that did. Read with Python's own symbol tables; nothing is imported or run.

  python tests/test_names.py
"""
import builtins
import os
import symtable

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "addon")
# What Python gives a module, and what NVDA puts into the builtins for add-ons (addonHandler.initTranslation).
GIVEN = set(dir(builtins)) | {"__file__", "__builtins__", "__name__", "__path__", "__package__", "__spec__", "__doc__", "__class__", "_", "ngettext", "pgettext", "npgettext"}


def missing(source, name="file"):
	"""The global names used in a file that nothing in it makes, each with where it is used."""
	top = symtable.symtable(source, name, "exec")
	made = {symbol.get_name() for symbol in top.get_symbols() if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()}
	found = []

	def walk(table):
		for symbol in table.get_symbols():
			if symbol.is_global() and symbol.is_declared_global() and symbol.is_assigned():
				made.add(symbol.get_name())
		for child in table.get_children():
			walk(child)

	def look(table):
		for symbol in table.get_symbols():
			used = symbol.get_name()
			if symbol.is_referenced() and not symbol.is_parameter() and (symbol.is_global() or table.get_type() == "module") and used not in made and used not in GIVEN:
				found.append((used, table.get_name(), table.get_lineno()))
		for child in table.get_children():
			look(child)

	walk(top)
	look(top)
	return found


assert missing("import a\ndef f(x):\n\treturn a.b(x) + c\n") == [("c", "f", 2)]
assert missing("from a import b as c\nd = 1\nclass E:\n\tq = d\n\tdef f(self):\n\t\tglobal g\n\t\tg = [i for i in c]\n\t\treturn g, len(self.q), E\n") == []

read, wrong = 0, []
for folder, folders, names in os.walk(ROOT):
	folders[:] = [name for name in folders if name not in ("__pycache__", "data", "vendor", "engine", "native")]
	for name in names:
		if name.endswith(".py"):
			path = os.path.join(folder, name)
			with open(path, encoding="utf-8-sig") as f:
				read += 1
				wrong += [f"{os.path.relpath(path, ROOT)}: {used} in {where}, line {line}" for used, where, line in missing(f.read(), name)]
assert read > 150, read
assert not wrong, "\n".join(wrong)
print("OK")
