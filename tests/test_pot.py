# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The groundwork for translations (tools/write_pot.py, 2026-11-24): every string the add-on gives to _() is written to
a gettext template, with the "# Translators:" comment above it and where it is, so that a translator can begin. Plain
Python; the template is written to a folder of the test's own and removed.

  python tests/test_pot.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

import owntemp  # noqa: F401  (this test's temporary files go when it ends)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import write_pot  # noqa: E402

folder = tempfile.mkdtemp(prefix="vc-pot-")
try:
	# A small source with what the tool must read: a plain call, a call whose text is joined from parts, a comment for
	# translators over several lines, the same text twice, and texts that are no call of _().
	source = os.path.join(folder, "sample.py")
	with open(source, "w", encoding="utf-8") as f:
		f.write(
			'# Translators: Asked before a tool is removed.\n'
			'question = _("Remove a tool")\n'
			'# Translators: Said when the user answers no,\n'
			'# and nothing changes.\n'
			'said = _("Nothing was " "removed.")\n'
			'again = _("Remove a tool")\n'
			'plain = "not for translators"\n'
			'quoted = _("He said \\"hi\\"\\nthen {name}").format(name="x")\n'
			'number = _(f"no {plain}") if False else ""\n')
	entries = write_pot.collect([source], folder)
	byText = {entry.text: entry for entry in entries}
	assert set(byText) == {"Remove a tool", "Nothing was removed.", 'He said "hi"\nthen {name}'}, sorted(byText)
	assert byText["Remove a tool"].where == ["sample.py:2", "sample.py:6"] and byText["Remove a tool"].comments == ["Translators: Asked before a tool is removed."]
	assert byText["Nothing was removed."].comments == ["Translators: Said when the user answers no, and nothing changes."], byText["Nothing was removed."].comments
	text = write_pot.render(entries)
	assert '#. Translators: Asked before a tool is removed.\n#: sample.py:2 sample.py:6\nmsgid "Remove a tool"\nmsgstr ""' in text, text
	assert 'msgid "He said \\"hi\\"\\nthen {name}"' in text and 'Content-Type: text/plain; charset=UTF-8' in text, text
	# The whole add-on: written where it is told, every string of its own, nothing changed in the add-on itself.
	out = os.path.join(folder, "visionClaw.pot")
	done = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "write_pot.py"), out], capture_output=True, text=True, cwd=ROOT)
	assert done.returncode == 0 and os.path.isfile(out), done.stderr
	with open(out, encoding="utf-8") as f:
		pot = f.read()
	for known in ('msgid "Tools VisionClaw downloaded"', 'msgid "Choose {option} in {name}?"', "#: globalPlugins/visionClaw/toolsui.py:"):
		assert known in pot, known
	count = pot.count("\nmsgid ") - 1
	assert count > 300, count
	print(f"  {count} strings written, each with where it is and the comment for translators above it")
finally:
	shutil.rmtree(folder, ignore_errors=True)
print("OK")
