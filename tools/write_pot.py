# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The groundwork for translations: every string the add-on gives to _() is written to a gettext template (.pot), with
the "# Translators:" comment written above it in the code and where it is, so that a translator can make a .po file
for NVDA's own way of translating an add-on (addon/locale/<language>/LC_MESSAGES/nvda.po). Nothing in the add-on is
changed and nothing is translated here; the template is written outside the add-on, by default to dist/visionClaw.pot,
which is never part of a build or of git.

  python tools/write_pot.py [where to write it]
"""
import ast
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "addon")
DEFAULT = os.path.join(ROOT, "dist", "visionClaw.pot")
COMMENT = "Translators:"


class Entry:
	"""One string for translators: its text, the places it is used (file:line) and the comments above it."""

	def __init__(self, text):
		self.text, self.where, self.comments = text, [], []


def _comment(lines, line):
	"""The "# Translators:" comment right above a line of code, joined into one line; "" where there is none."""
	found, at = [], line - 2
	while at >= 0 and lines[at].strip().startswith("#"):
		found.insert(0, lines[at].strip()[1:].strip())
		at -= 1
	for index, text in enumerate(found):
		if text.startswith(COMMENT):
			return " ".join(found[index:])
	return ""


def collect(paths, base):
	"""The strings given to _() in these Python files, in the order they come; the same text once, with every place."""
	entries, byText = [], {}
	for path in paths:
		with open(path, encoding="utf-8") as f:
			source = f.read()
		try:
			tree = ast.parse(source, path)
		except SyntaxError as e:
			raise SystemExit(f"{path} cannot be read: {e}")
		lines = source.splitlines()
		where = os.path.relpath(path, base).replace(os.sep, "/")
		calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
			and node.func.id == "_" and len(node.args) == 1 and isinstance(node.args[0], ast.Constant)
			and isinstance(node.args[0].value, str)]
		for node in sorted(calls, key=lambda call: (call.lineno, call.col_offset)):
			text = node.args[0].value
			entry = byText.get(text)
			if entry is None:
				entry = byText[text] = Entry(text)
				entries.append(entry)
			entry.where.append(f"{where}:{node.lineno}")
			comment = _comment(lines, node.lineno)
			if comment and comment not in entry.comments:
				entry.comments.append(comment)
	return entries


def _quoted(text):
	return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t").replace("\n", "\\n") + '"'


def render(entries):
	"""The template as text, in the form gettext's own tools write."""
	head = [
		"# The strings of VisionClaw, an NVDA add-on, for translators.",
		"# This file is distributed under the same license as the add-on: the GNU General Public License, version 2 or later.",
		'msgid ""', 'msgstr ""',
		'"Project-Id-Version: VisionClaw\\n"',
		f'"POT-Creation-Date: {time.strftime("%Y-%m-%d %H:%M%z")}\\n"',
		'"MIME-Version: 1.0\\n"', '"Content-Type: text/plain; charset=UTF-8\\n"', '"Content-Transfer-Encoding: 8bit\\n"', ""]
	body = []
	for entry in entries:
		body += [f"#. {comment}" for comment in entry.comments]
		body += [f"#: {' '.join(entry.where)}", f"msgid {_quoted(entry.text)}", 'msgstr ""', ""]
	return "\n".join(head + body)


def sources():
	found = []
	for folder, folders, files in os.walk(ADDON):
		folders[:] = sorted(name for name in folders if name not in ("__pycache__", "data", "engine", "native"))
		found += [os.path.join(folder, name) for name in sorted(files) if name.endswith(".py")]
	return found


def main(argv):
	out = argv[1] if len(argv) > 1 else DEFAULT
	entries = collect(sources(), ADDON)
	os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
	with open(out, "w", encoding="utf-8", newline="\n") as f:
		f.write(render(entries))
	print(f"Wrote {len(entries)} strings for translators to {out}.")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
