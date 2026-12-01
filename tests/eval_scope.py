# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which skills a request gets, by where the user is: measured by plain code, with no model.

  python tests/eval_scope.py            the development set, tests/eval/requests-scope.json
  VC_SET=requests-scope2 python tests/eval_scope.py     the held-out set
  python tests/eval_scope.py --misses   also says every row that was not right

Each row of a set has a request, a made-up place and what must come of it (want, first, never). Every row is
scored twice: with the place, as VisionClaw chooses skills from Phase 6 of docs/skillschain.md on, and without it,
as it chose them before. The place is made the way the add-on makes it: the kind of program from the table of
programs (claw/apptypes.md) and the router's facts, the kind of control from NVDA's role, and no place at all
where the request's own words go somewhere else first (claw/scope.py). The set's own skills stand in for skills
of the user's. Nothing is run and nothing is changed outside a temporary folder.
"""
import json
import os
import shutil
import sys
import tempfile

import harness  # noqa: F401
from visionClaw.claw import planner, scope, skills

HERE = os.path.dirname(os.path.abspath(__file__))


def place(row):
	"""Where the user is for a row, as the add-on would make it."""
	given = dict(row.get("where") or {})
	if not given:
		return {}
	facts = {name: given[name] for name in ("web", "shell", "direct") if name in given}
	known = {}
	for name, key in (("windowKind", "windowKind"), ("windowClass", "windowClass"), ("role", "controlRole"),
			("class", "controlClass")):
		if given.get(name):
			known[key] = given[name]
	return scope.where(given.get("app", ""), facts, **known)


def verdict(row, chosen):
	slugs = [skill.slug for skill in chosen]
	wrong = []
	for slug in row.get("want") or ():
		if slug not in slugs:
			wrong.append(f"{slug} was not chosen")
	if row.get("first") and slugs[:1] != [row["first"]]:
		wrong.append(f"{row['first']} was not first")
	for slug in row.get("never") or ():
		if slug in slugs:
			wrong.append(f"{slug} was chosen")
	return wrong


def measure(name, misses=False, out=print):
	"""(right with the place, right without it, rows) for one set."""
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		data = json.load(f)
	folder = tempfile.mkdtemp(prefix="vcscope-")
	try:
		lib = skills.Skills(folder, recipes=set(planner.RECIPES))
		for text in data.get("skills") or ():
			saved = lib.importText(text)
			assert saved is not None and not lib.problems(saved), (text[:60], lib.problems(saved))
		withPlace = without = 0
		for row in data["rows"]:
			here = place(row)
			# Where the words go somewhere else first, the place they end in is not known: nothing is left out.
			scoped = None if scope.goesElsewhere(row["request"]) else here
			wrong = verdict(row, lib.choose(row["request"], where=scoped))
			plain = verdict(row, lib.choose(row["request"]))
			withPlace += not wrong
			without += not plain
			if misses and wrong:
				out(f"  not right: {row['request']!r} at {row.get('where')}: {'; '.join(wrong)}; chosen: "
					f"{[skill.slug for skill in lib.choose(row['request'], where=scoped)]}")
		return withPlace, without, len(data["rows"])
	finally:
		shutil.rmtree(folder, ignore_errors=True)


def main():
	name = os.environ.get("VC_SET") or "requests-scope"
	withPlace, without, rows = measure(name, "--misses" in sys.argv)
	print(f"{name}: {withPlace} of {rows} right with the place, {without} of {rows} without it.")


if __name__ == "__main__":
	main()
