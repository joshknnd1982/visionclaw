# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A request read against the window in front (claw/infront.py), by plain code, on the two sets written before the
code: tests/eval/infront.json, to write from, and infront-held.json, held out. Each request is first read by the grammar
(claw/understand.py, without Windows' spell checker), then against its stand-in window; the result must be the request
as it is meant.

  python tests/eval_infront.py [infront|infront-held] [--misses]

--misses lists what was not read rightly; never use it on the held-out set to write a rule from.
"""
import json
import os
import re
import sys

import harness  # noqa: F401
from visionClaw.claw import infront, understand

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def plain(text):
	return re.sub(r"[^a-z0-9'&+ -]+", " ", str(text or "").lower()).split()


def load(name):
	data = json.load(open(os.path.join(HERE, name + ".json"), encoding="utf-8"))
	windows = data["windows"]
	if isinstance(windows, str):
		windows = json.load(open(os.path.join(HERE, windows), encoding="utf-8"))["windows"]
	return windows, data["pairs"]


def readIn(grammar, said, window):
	text = grammar.read(said).text
	taken = infront.meant(text, window["things"], window["place"])
	return taken.text if taken else text


def score(name, misses=False):
	windows, pairs = load(name)
	grammar = understand.Grammar(None)
	right = kept = same = changed = 0
	for pair in pairs:
		window = windows[pair["window"]]
		got = readIn(grammar, pair["said"], window)
		wanted = grammar.read(pair["meant"]).text
		ok = plain(got) == plain(wanted)
		if pair["said"] == pair["meant"]:
			same += 1
			kept += ok
		else:
			changed += 1
			right += ok
		if misses and not ok:
			print(f"  [{pair['window']}] {pair['said']!r} -> {got!r}, meant {wanted!r}")
	print(f"{name}: read against the window {right} of {changed}; left alone {kept} of {same}")
	return right, changed, kept, same


def main():
	args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
	for name in (args or ["infront", "infront-held"]):
		score(name, "--misses" in sys.argv and not name.endswith("held"))


if __name__ == "__main__":
	main()
