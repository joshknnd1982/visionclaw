# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Puts pypdf into the add-on as addon/globalPlugins/visionClaw/claw/vendor/pypdf, from a wheel already downloaded.

The owner said yes on 2026-12-16 to pypdf 7.4.0 from PyPI (docs/PLAN-chatbot.md, D2), the one exception to "only
Python's standard library". This tool downloads nothing: it takes the wheel the owner said yes to, checks its size and
SHA-256 against what PyPI gave that day, takes only the folder pypdf and its licence, and makes three changes, each said
at the top of claw/vendor/__init__.py, so that pypdf loads inside NVDA and never starts a program:

1. Every import of pypdf by its own name ("from pypdf.errors import ...") is written as a relative one, so that it is
   VisionClaw's own copy that is imported, never another add-on's pypdf, and nothing is put on sys.path.
2. xml.dom, which NVDA's Python does not ship (tests/nvda_stdlib.json), is imported only where it is there; without it
   XMP metadata is not read and the rest of pypdf works.
3. pypdf never looks for the program jbig2dec and so never starts it.

Each change must fit exactly once, or nothing is written: a newer pypdf is read before it is taken in.

  python tools/vendor_pypdf.py PATH\\TO\\pypdf-7.4.0-py3-none-any.whl
"""
import ast
import hashlib
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(ROOT, "addon", "globalPlugins", "visionClaw", "claw", "vendor")
TARGET = os.path.join(VENDOR, "pypdf")

VERSION = "7.4.0"
WHEEL = f"pypdf-{VERSION}-py3-none-any.whl"
SIZE = 439721
SHA256 = "3a424a03c8eb7fee05a7224b74db97f117b2fadb1627bfdee0cf5b27561492e9"
SOURCE = (
	"https://files.pythonhosted.org/packages/71/66/ee656e10e45e7b452921a1dacf4a76878c89885fea815f96b1b55e07ec1a/"
	f"{WHEEL}")
LICENCE = f"pypdf-{VERSION}.dist-info/licenses/LICENSE"

# (file, the text as pypdf has it, the text VisionClaw puts in its place)
PATCHES = (
	("xmp.py",
		"from xml.dom.expatbuilder import ExpatBuilderNS\n"
		"from xml.dom.minidom import Document, ProcessingInstruction\n"
		"from xml.dom.minidom import Element as XmlElement\n"
		"from xml.dom.xmlbuilder import Options\n",
		"try:\n"
		"    from xml.dom.expatbuilder import ExpatBuilderNS\n"
		"    from xml.dom.minidom import Document, ProcessingInstruction\n"
		"    from xml.dom.minidom import Element as XmlElement\n"
		"    from xml.dom.xmlbuilder import Options\n"
		"except ImportError:  # Modified for VisionClaw: NVDA's Python has no xml.dom, so XMP metadata is not read.\n"
		"    ExpatBuilderNS = object\n"
		"    Document = ProcessingInstruction = XmlElement = Options = Any\n"),
	("_configuration.py",
		'    return shutil.which("jbig2dec")\n',
		"    return None  # Modified for VisionClaw: no program is ever started to read a picture.\n"),
	("filters.py",
		'JBIG2DEC_BINARY = shutil.which("jbig2dec")',
		"JBIG2DEC_BINARY = None  # Modified for VisionClaw: no program is ever started to read a picture."),
)
_FROM = re.compile(r"\bfrom\s+pypdf((?:\.\w+)*)\s+import\b")


def relative(package, target):
	"""The relative form of an import of target (dotted parts) from a module of package (dotted parts)."""
	shared = 0
	while shared < min(len(package), len(target)) and package[shared] == target[shared]:
		shared += 1
	return "." * (len(package) - shared + 1) + ".".join(target[shared:])


def relativeImports(source, package):
	"""source with every "from pypdf... import" written relatively; and how many were changed. "import pypdf" is
	refused: it would need the name on sys.path."""
	lines = source.split("\n")
	changed = 0
	for node in ast.walk(ast.parse(source)):
		if isinstance(node, ast.Import) and any(alias.name.split(".")[0] == "pypdf" for alias in node.names):
			raise SystemExit(f"An import of pypdf by name that cannot be made relative, line {node.lineno}")
		if isinstance(node, ast.ImportFrom) and not node.level and node.module and node.module.split(".")[0] == "pypdf":
			at = node.lineno - 1
			line = lines[at]
			match = _FROM.search(line)
			if not match:
				raise SystemExit(f"An import of pypdf that is not on one line, line {node.lineno}")
			where = relative(package, node.module.split("."))
			lines[at] = line[:match.start()] + f"from {where} import" + line[match.end():]
			changed += 1
	return "\n".join(lines), changed


def main(argv):
	if len(argv) != 2:
		print(__doc__)
		return 2
	wheel = argv[1]
	data = open(wheel, "rb").read()
	if len(data) != SIZE or hashlib.sha256(data).hexdigest() != SHA256:
		raise SystemExit(f"{wheel} is not the {WHEEL} the owner said yes to: its size or SHA-256 differs.")
	with zipfile.ZipFile(wheel) as archive:
		names = [name for name in archive.namelist() if name.startswith("pypdf/") and not name.endswith("/")]
		files = {}
		for name in names:
			if ".." in name.split("/") or name.startswith("/"):
				raise SystemExit(f"A strange path in the wheel: {name}")
			files[name[len("pypdf/"):]] = archive.read(name)
		licence = archive.read(LICENCE)
	changed = 0
	for rel, content in list(files.items()):
		if not rel.endswith(".py"):
			continue
		source = content.decode("utf-8")
		parts = ["pypdf"] + rel.split("/")[:-1]
		source, count = relativeImports(source, parts)
		changed += count
		files[rel] = source.encode("utf-8")
	for rel, old, new in PATCHES:
		source = files[rel].decode("utf-8")
		if source.count(old) != 1:
			raise SystemExit(f"The change for {rel} does not fit this pypdf: read it again before taking it in.")
		files[rel] = source.replace(old, new).encode("utf-8")
	if os.path.isdir(TARGET):
		shutil.rmtree(TARGET)
	for rel, content in sorted(files.items()):
		path = os.path.join(TARGET, *rel.split("/"))
		os.makedirs(os.path.dirname(path), exist_ok=True)
		with open(path, "wb") as f:
			f.write(content)
	with open(os.path.join(TARGET, "LICENSE"), "wb") as f:
		f.write(licence)
	left = [
		rel for rel, content in files.items() if rel.endswith(".py") and any(
			isinstance(node, ast.ImportFrom) and not node.level and (node.module or "").split(".")[0] == "pypdf"
			for node in ast.walk(ast.parse(content.decode("utf-8"))))]
	if left:
		raise SystemExit(f"Imports of pypdf by name are left in {left}")
	print(f"Wrote pypdf {VERSION} to {os.path.relpath(TARGET, ROOT)}: {len(files)} files, {changed} imports made relative, "
		f"{len(PATCHES)} changes for VisionClaw.")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
