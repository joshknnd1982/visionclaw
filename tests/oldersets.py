# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every request of the known and evaluation sets, as texts: a new reading of the user's words must take none of them."""
import json
import os

SETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def _texts(found):
	if isinstance(found, str):
		yield found
	elif isinstance(found, (dict, list)):
		for value in found.values() if isinstance(found, dict) else found:
			yield from _texts(value)


def texts(leftOut=()):
	"""{text: the file it is in} of every set but the results and those whose name begins with one of leftOut."""
	found = {}
	for name in sorted(os.listdir(SETS)):
		if name.endswith(".json") and not name.startswith(("results",) + tuple(leftOut)):
			with open(os.path.join(SETS, name), encoding="utf-8") as f:
				for text in _texts(json.load(f)):
					if len(text) <= 400:
						found.setdefault(text, name)
	return found
