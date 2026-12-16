# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Writes tests/nvda_stdlib.json: the Python modules an installed NVDA ships, read from its folder without running it:
every top-level module and package in its library.zip, and every compiled module (.pyd) beside it. NVDA's build leaves
out some of Python's own standard modules; an add-on that imports one of them does not load at all. VisionClaw 1.23.0
and 1.23.1 imported symtable, which NVDA 2026.3.1 does not ship, and NVDA loaded none of VisionClaw's commands.
tests/test_nvda_stdlib.py fails when the add-on imports a standard module that is not in this list.

It also lists the modules inside Python's own packages that NVDA ships ("submodules"): NVDA ships the package xml with
xml.etree, xml.parsers and xml.sax, but not xml.dom, which pypdf imports (found on 2026-12-16, Phase 2a of
docs/PLAN-chatbot.md). The test holds an import of such a module against this list too.

  python tools/write_nvda_stdlib.py [NVDA folder] VERSION

The folder is an installed NVDA, by default C:\\Program Files\\NVDA. Read it again for a newer NVDA; never write the
list by hand.
"""
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tests", "nvda_stdlib.json")


def modules(folder):
	"""The top-level names NVDA's Python can import from its own folder."""
	found = set()
	with zipfile.ZipFile(os.path.join(folder, "library.zip")) as library:
		for name in library.namelist():
			top = name.split("/")[0]
			top = re.sub(r"\.(pyc|py)$", "", top)
			if top and re.fullmatch(r"[A-Za-z_]\w*", top):
				found.add(top)
	for name in os.listdir(folder):
		if name.lower().endswith(".pyd"):
			found.add(name[:-4].split(".")[0])
	return found


def submodules(folder):
	"""The dotted names of the modules and packages inside Python's own packages in NVDA's library.zip:
	"xml.etree", "xml.etree.ElementTree"."""
	standard = set(getattr(sys, "stdlib_module_names", ()))
	found = set()
	with zipfile.ZipFile(os.path.join(folder, "library.zip")) as library:
		for name in library.namelist():
			parts = name.split("/")
			if len(parts) < 2 or parts[0] not in standard:
				continue
			parts[-1] = re.sub(r"\.(pyc|py)$", "", parts[-1])
			if parts[-1] == "__init__":
				parts = parts[:-1]
			for end in range(2, len(parts) + 1):
				if all(re.fullmatch(r"[A-Za-z_]\w*", part) for part in parts[:end]):
					found.add(".".join(parts[:end]))
	return found


def pythonVersion(folder):
	for name in os.listdir(folder):
		match = re.fullmatch(r"python3(\d+)\.dll", name, re.IGNORECASE)
		if match:
			return f"3.{match.group(1)}"
	return ""


def main(argv):
	args = argv[1:]
	folder = r"C:\Program Files\NVDA"
	if len(args) == 2:
		folder, version = args
	elif len(args) == 1:
		version = args[0]
	else:
		print(__doc__)
		return 2
	found = modules(folder)
	inside = submodules(folder)
	data = {
		"about": "The Python modules NVDA ships, read by tools/write_nvda_stdlib.py from an installed NVDA's library.zip "
			"and the compiled modules beside it. Python's built-in modules are in python3x.dll and are not listed.",
		"nvda": version,
		"python": pythonVersion(folder),
		"modules": sorted(found, key=str.lower),
		"submodules": sorted(inside, key=str.lower),
	}
	with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
		json.dump(data, handle, indent="\t", ensure_ascii=False)
		handle.write("\n")
	print(f"Wrote {len(found)} modules and {len(inside)} modules inside Python's packages of NVDA {version} "
		f"(Python {data['python']}) to {os.path.relpath(OUT, ROOT)}")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
