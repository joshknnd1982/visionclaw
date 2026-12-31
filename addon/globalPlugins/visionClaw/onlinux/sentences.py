# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the sentences in its code that do not go through _(): what a tool answers, what a model is told.
# There are some two thousand of them that name NVDA, Windows or the Recycle Bin, most with a file's or a window's name put
# into them (f"Windows did not open {name}."). They are changed as VisionClaw's modules are loaded: Python's own reading of
# the source (ast) gives the parts that are written in the code, and only those go through claw/host.words, so a file or a
# page that has the word Windows in its name keeps it. The source files stay as they are, and errors name their lines.
#
# Left alone: patterns (re), key names, single words, what goes through _() (onlinux/wording.py does that), and comments.
#
# The result is kept in $XDG_CACHE_HOME/visionclaw/code, by the source's own checksum, so that only the first start reads
# everything; Linda's Python keeps no compiled files itself (it runs with -B).

import ast
import hashlib
import importlib.abc
import importlib.machinery
import marshal
import os
import re
import sys

from ..claw import host, safewrite

# Raised when what is changed, or how, changes.
VERSION = b"5"
_TRANSLATED = ("_", "gettext", "ngettext", "pgettext", "npgettext")
_PATTERN = re.compile(r"\\[bswdBSWD]|\(\?|\[\^|\.\*|\]\+|\w\|\w")
_KEYS = re.compile(r"^(?:NVDA|Windows)\+[A-Z]")
# The part of the add-on this package is in is what is changed: globalPlugins.visionClaw.
_PACKAGE = __name__.rsplit(".", 2)[0]
_OWN = tuple(f"{_PACKAGE}.{name}" for name in ("onlinux", "claw.host"))
# The document program whose documents are formatted and measured is LibreOffice Writer (onlinux/writer.py). Only in the
# modules about that: elsewhere "a Word file" is one, whatever opens it.
_WRITER_IN = ("docformat.py", "doctools.py", "planner.py")
_WRITER = tuple((re.compile(pattern), said) for pattern, said in (
	(r"choose Enable Editing if Word offers it", "choose Edit Mode in the Edit menu"),
	(r"\b(?:Microsoft )?Word\b(?! files?\b)", "LibreOffice Writer"),
))


def changes(value):
	"""Whether a text in the code is a sentence, or a part of one."""
	if _KEYS.match(value):
		return True
	return bool(re.search(r"\S\s|\s\S", value)) and not value.startswith("kb:") and not _PATTERN.search(value)


def _writer(text):
	for pattern, said in _WRITER:
		text = pattern.sub(said, text)
	return text


class _Sentences(ast.NodeTransformer):
	def __init__(self, path=""):
		super().__init__()
		self._documents = os.path.basename(path) in _WRITER_IN

	def visit_Call(self, node):
		name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
		if name in _TRANSLATED or (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "re"):
			return node
		return self.generic_visit(node)

	def visit_Expr(self, node):
		# A text that stands alone is a comment on what follows it.
		return node if isinstance(node.value, ast.Constant) else self.generic_visit(node)

	def visit_Constant(self, node):
		if self._documents and isinstance(node.value, str) and "Word" in node.value and changes(node.value):
			node = ast.copy_location(ast.Constant(_writer(node.value), node.kind), node)
		if isinstance(node.value, str) and ("NVDA" in node.value or "Windows" in node.value or "Recycle Bin" in node.value or (
				"File Explorer" in node.value or "Start menu" in node.value or "winget" in node.value)) and changes(node.value):
			said = host.asOnLinux(node.value)
			if said != node.value:
				return ast.copy_location(ast.Constant(said, node.kind), node)
		return node


def compiled(data, path):
	"""The code of a module, from its source as bytes, with its sentences as they are said on Linux."""
	return compile(_Sentences(path).visit(ast.parse(data, path)), path, "exec", dont_inherit=True)


def _folder():
	base = os.environ.get("XDG_CACHE_HOME") or ""
	return os.path.join(base if os.path.isabs(base) else os.path.join(os.path.expanduser("~"), ".cache"), "visionclaw", "code")


class Loader(importlib.machinery.SourceFileLoader):
	"""Loads one of VisionClaw's modules with its sentences as they are said on Linux."""

	mark = b""

	def exec_module(self, module):
		super().exec_module(module)
		if hasattr(module, "wx"):
			from . import labels
			labels.adopt(module)

	def get_code(self, fullname):
		path = self.get_filename(fullname)
		data = self.get_data(path)
		name = hashlib.sha256(b"\0".join((self.mark, path.encode("utf-8", "surrogateescape"), data))).hexdigest()
		kept = os.path.join(_folder(), name)
		try:
			with open(kept, "rb") as f:
				return marshal.loads(f.read())
		except (OSError, ValueError, EOFError, TypeError):
			pass
		code = compiled(data, path)
		try:
			os.makedirs(os.path.dirname(kept), mode=0o700, exist_ok=True)
			with safewrite.atomic(kept, f".{os.getpid()}", "wb") as f:
				f.write(marshal.dumps(code))
		except OSError:
			pass  # it is only slower
		return code


class Finder(importlib.abc.MetaPathFinder):
	def find_spec(self, fullname, path, target=None):
		if not fullname.startswith(_PACKAGE + ".") or fullname.startswith(_OWN):
			return None
		spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
		if spec is not None and type(spec.loader) is importlib.machinery.SourceFileLoader:
			spec.loader = Loader(spec.loader.name, spec.loader.path)
		return spec


def clean(most=1200):
	"""Take away what is kept of older versions, the longest unused first."""
	try:
		files = sorted((os.stat(entry.path).st_mtime, entry.path) for entry in os.scandir(_folder()) if entry.is_file())
		for _when, path in files[:-most]:
			os.remove(path)
	except OSError:
		pass


def install():
	"""Before any other module of VisionClaw is loaded. Once."""
	if any(isinstance(finder, Finder) for finder in sys.meta_path):
		return
	with open(host.__file__, "rb") as f, open(__file__, "rb") as g:
		Loader.mark = b"\0".join((VERSION, sys.implementation.cache_tag.encode(), f.read(), g.read()))
	sys.meta_path.insert(0, Finder())
