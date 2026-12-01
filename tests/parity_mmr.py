# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Parity of VisionClaw's Python port with SmallClaw's own TypeScript (docs/skillschain.md, Part 10, section 2): the
order in which found lines are given (claw/mmr.py, ported from SmallClaw's src/tools/memory-mmr.ts).

Two things are held against each other on the cases of tools/parity/mmr-cases.json:

  1. always: VisionClaw's port against SmallClaw's algorithm written out here line for line in Python (reference),
     read from the TypeScript on 2026-11-21;
  2. only where Node.js and a tsx that is already installed are on the computer: SmallClaw's real function, run by
     tools/parity/mmr.ts, against both. Nothing is ever downloaded for this: without them that part is skipped,
     and the line "skipped: Node.js is not installed" says so. On the owner's computer it was skipped.

  python tests/parity_mmr.py
"""
import json
import math
import os
import re
import shutil
import subprocess

import harness  # noqa: F401
from visionClaw.claw import mmr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CASES = os.path.join(ROOT, "tools", "parity", "mmr-cases.json")
HARNESS = os.path.join(ROOT, "tools", "parity", "mmr.ts")
CLONE = os.path.join(ROOT, "SmallClaw")


def check(condition, message):
	if not condition:
		raise AssertionError(message)


# --- SmallClaw's mmrRerank, written out line for line (src/tools/memory-mmr.ts) ---

def tokenize(text):
	return {token for token in re.split(r"\s+", re.sub(r"[^a-z0-9\s]", " ", str(text or "").lower())) if len(token) >= 3}


def jaccard(a, b):
	if not a and not b:
		return 0.0
	intersection = len(a & b)
	union = len(a) + len(b) - intersection
	return intersection / union if union > 0 else 0.0


def reference(items, lam=0.7, most=None):
	"""The places of the items in the order SmallClaw's function gives them."""
	if len(items) <= 1:
		return list(range(len(items)))
	lam = max(0.0, min(1.0, lam))
	most = max(1, min(int(math.floor(most if most is not None else len(items))), len(items)))
	top = max(1e-9, *[item["score"] if math.isfinite(item["score"]) else 0 for item in items])
	pool = [(at, tokenize(item["text"]), max(0.0, min(1.0, (item["score"] if math.isfinite(item["score"]) else 0) / top))) for at, item in enumerate(items)]
	chosen = []
	while len(chosen) < most and pool:
		bestIndex, bestValue = 0, -math.inf
		for index, (_at, tokens, rel) in enumerate(pool):
			alike = max([jaccard(tokens, picked[1]) for picked in chosen] or [0.0])
			value = lam * rel - (1 - lam) * alike
			if value > bestValue:
				bestValue, bestIndex = value, index
		chosen.append(pool.pop(bestIndex))
	return [at for at, _tokens, _rel in chosen]


def port(items, most=None):
	"""The places of the items in the order VisionClaw's port gives them."""
	return mmr.order([item["score"] for item in items], [item["text"] for item in items], limit=most)


def node():
	"""(node, tsx) where both are on this computer already, else None. Nothing is downloaded: npx is never used."""
	found = shutil.which("node")
	if not found:
		return None
	for tsx in (os.path.join(CLONE, "node_modules", ".bin", "tsx.cmd"), os.path.join(ROOT, "node_modules", ".bin", "tsx.cmd")):
		if os.path.isfile(tsx):
			return found, tsx
	return None


def main():
	with open(CASES, encoding="utf-8") as f:
		cases = json.load(f)["cases"]
	check(len(cases) >= 8, "the cases are there")
	# The words two texts are compared by are the same in both.
	for text in ("Press NVDA+F12 to hear the time.", "go to it on up", "naïve café déjà-vu 123abc", "", "A_b-c d1e2f3 XYZ"):
		check(tokenize(text) == set(mmr.words(text)), f"the same words for {text!r}: {tokenize(text)} and {set(mmr.words(text))}")
	for first, second in (("alpha bravo charlie", "alpha bravo delta"), ("one two", "one two"), ("", "alpha bravo charlie"), ("", "")):
		check(abs(jaccard(tokenize(first), tokenize(second)) - mmr.alike(mmr.words(first), mmr.words(second))) < 1e-12, f"how alike {first!r} and {second!r} are")
	for one in cases:
		wanted = reference(one["items"], one.get("lambda", 0.7), one.get("max"))
		got = port(one["items"], one.get("max"))
		check(got == wanted, f"{one['name']}: SmallClaw's order {wanted}, the port's {got}")
	# A case where they differ on purpose: lines that share half their words. SmallClaw moves the second down;
	# VisionClaw's port leaves the order of the scores, because a line gives way only to nearly the same text.
	apart = [{"score": 1.0, "text": "alpha bravo charlie delta echo foxtrot"}, {"score": 0.9, "text": "alpha bravo charlie delta golf hotel"},
		{"score": 0.6, "text": "india juliet kilo lima mike november"}]
	check(port(apart) == [0, 1, 2], "the port keeps lines that merely share words in the order of their scores")
	said = f"{len(cases)} cases: VisionClaw's port gives the order of SmallClaw's algorithm as written out from its TypeScript."
	found = node() if os.path.isfile(os.path.join(CLONE, "src", "tools", "memory-mmr.ts")) else None
	if found is None:
		print(said)
		print("skipped: Node.js is not installed" if shutil.which("node") is None else "skipped: no tsx is installed beside Node.js, and nothing is downloaded for this")
	else:
		done = subprocess.run([found[1], HARNESS, CASES], capture_output=True, text=True, cwd=ROOT, timeout=120)
		check(done.returncode == 0, f"the TypeScript harness failed: {done.stderr[-500:]}")
		real = {answer["name"]: answer["order"] for answer in json.loads(done.stdout.strip().splitlines()[-1])}
		for one in cases:
			check(real[one["name"]] == reference(one["items"], one.get("lambda", 0.7), one.get("max")), f"{one['name']}: SmallClaw's real function gave {real[one['name']]}")
		print(said + " SmallClaw's real function, run with Node.js, gave the same.")
	print("OK")


if __name__ == "__main__":
	main()
