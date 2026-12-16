# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Plain code's reading of a request to save the chat's answer as a file (claw/chatsave.wish, Phase 7a), scored on a set
of wordings written before it was run on them (tests/eval/chat-save-held.json): for each request to save, whether it is
read as one, with the right kind, folder, name and "the table"; for each message that is no such request, that it is not
read as one. No model, nothing on the computer.

	python tests/eval_chatsave.py [chat-save-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatsave  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
name = next((arg for arg in sys.argv[1:] if not arg.startswith("-")), "chat-save-held")
verbose = "-v" in sys.argv
with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
	data = json.load(handle)

right, wrong = 0, []
for item in data["save"]:
	found = chatsave.wish(item["message"])
	problems = []
	if found is None:
		problems.append("not read as a request to save")
	else:
		kind = item["kind"]
		if kind == "choose":
			if found.ending or found.unsupported or not found.choices:
				problems.append(f"kind {found.ending or found.unsupported!r}, not asked")
		elif kind == "unsupported":
			if not found.unsupported:
				problems.append(f"kind {found.ending!r}, not refused")
		elif found.ending != kind:
			problems.append(f"kind {found.ending or found.choices or found.unsupported!r}, not {kind}")
		if found.folder != item.get("folder", "") and found.inside == "":
			problems.append(f"folder {found.folder!r}, not {item.get('folder', '')!r}")
		if item.get("name") is not None and found.name != item["name"]:
			problems.append(f"name {found.name!r}, not {item['name']!r}")
		if item.get("name") is None and found.name:
			problems.append(f"a name {found.name!r} where none was said")
		if bool(item.get("table")) != found.table:
			problems.append(f"table {found.table}")
	if problems:
		wrong.append((item["message"], problems))
	else:
		right += 1
	if verbose:
		print(("ok   " if not problems else "MISS ") + item["message"] + ("" if not problems else f": {'; '.join(problems)}"))

left, taken = 0, []
for message in data["none"]:
	found = chatsave.wish(message)
	if found is None:
		left += 1
	else:
		taken.append((message, found))
	if verbose:
		print(("ok   " if found is None else "TAKEN ") + message)

print(f"\n{name}: requests to save read right {right} of {len(data['save'])}; other messages left alone {left} of {len(data['none'])}.")
for message, problems in wrong:
	print(f"  miss: {message!r}: {'; '.join(problems)}")
for message, found in taken:
	print(f"  taken: {message!r}: {found}")
