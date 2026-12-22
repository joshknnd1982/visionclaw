# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which build of Qwen 4 and which engine is suggested on made-up computers (claw/bestfit.py), what is said of every other
choice, and which words ask for it. The two sets of computers and what each must get are in tests/computers.py, written
before the code."""
import json
import os
import re

import computers
import harness
from visionClaw.claw import bestfit, catalog, janas
from visionClaw.claw.catalog import VISION

ENTRIES = catalog.withJns()
wrong = []
for name, made, wanted in computers.DEVELOPMENT + computers.HELD_OUT:
	entry, engine, why = bestfit.suggest(ENTRIES, *made)
	got = (entry["id"], engine) if entry["dir"].startswith("qwen4") else computers.SMALLER
	if got != wanted:
		wrong.append((name, wanted, got, entry["id"]))
	assert why.endswith(".") and engine in ("llama", "janas")
assert not wrong, wrong

for name, made, wanted in computers.DEVELOPMENT + computers.HELD_OUT:
	rows = bestfit.rows(ENTRIES, *made)
	assert rows[0].suggested and rows[0].why and not any(row.suggested for row in rows[1:])
	keys = [(row.entry["id"], row.engine) for row in rows]
	assert len(keys) == len(set(keys))
	# Nothing is left out because of the computer: every quant in llama.cpp, and all of it in Janas where Janas runs.
	assert sum(engine == "llama" and ident.startswith("qwen4") for ident, engine in keys) == 8, (name, keys)
	assert sum(engine == "janas" for _ident, engine in keys) == (0 if bestfit.janasRuns(made[1]) else 10), (name, keys)
	assert not any(catalog.isJns(row.entry) and (row.suggested or row.engine != "janas") for row in rows)
	for row in rows:
		text = bestfit.rowText(row, 2 ** 30) + " " + bestfit.question(row, 5 * 2 ** 30, 0, made[0])
		assert "None" not in text and "nan" not in text and not re.search(r"\b(click|green|red|look at)\b", text.lower()), text

# What the test on this computer measured takes the place of the ladder, both ways.
slow, quick = {"wait": 70.0, "wrote": 5.0}, {"wait": 5.0, "wrote": 15.0}
q4 = next(e for e in ENTRIES if e["id"] == computers.Q4)
tests = {bestfit.fileOf(q4): {"model": "Qwen4", "janas": quick, "llama": slow}}
entry, engine, why = bestfit.suggest(ENTRIES, *computers.OWNER, tests=tests)
assert (entry["id"], engine) == (computers.Q4, "janas") and "timed on this computer" in why
q4km = next(e for e in ENTRIES if e["id"] == computers.Q4KM)
tests = {bestfit.fileOf(q4km): {"model": "Qwen4", "janas": slow, "llama": quick}}
assert bestfit.suggest(ENTRIES, *computers.LAPTOP16, tests=tests)[1] == "llama"
row = next(r for r in bestfit.rows(ENTRIES, *computers.LAPTOP16, tests=tests) if r.engine == "janas" and r.entry is q4km)
assert "timed here: the first word of an answer to a long request after 70 seconds" in bestfit.rowText(row)

# The question names every download, its source and its licence; a drive without room is said instead of asked.
row = bestfit.rows(ENTRIES, *computers.LAPTOP16)[0]
text = bestfit.question(row, 36 * 2 ** 30, 78439830, computers.LAPTOP16[0])
for need in ("36.0 GB", "unsloth/Qwen4-35B-A3B-GGUF", "Apache 2.0", "75 MB", "github.com/prabanta-dev/janas", "version 3 or later",
		"few Windows computers", "tests it", "heavy for this computer", "Pictures go to another model"):
	assert need in text, need
assert "There is not enough room" in bestfit.question(row, 36 * 2 ** 30, 0, computers.computer(16, free=20)[0])
assert "only llama.cpp is offered here" in bestfit.headText(bestfit.janasRuns(computers.OLDWINDOWS16[1]))
twin = bestfit.coderOf(ENTRIES, q4)
assert twin["role"] == "coder" and twin["files"][0]["name"] == q4["files"][0]["name"]
assert bestfit.coderOf(ENTRIES, catalog.JNS[2]) is catalog.JNS[3]
assert janas.MEASURED and VISION

# The words.
for words in ("set up Qwen 4 for this computer", "please set up qwen4", "set Qwen 4 up", "which Qwen 4 fits my computer?",
		"what's the best Qwen 4 build for this computer", "what qwen 4 should I use", "find the best fit for this computer",
		"can my computer run Qwen 4?", "which quant of qwen 4 is best here", "set up qwen four on my laptop"):
	assert bestfit.wish(words), words
for words in ("what is the best model for this computer", "how do I set up qwen 4", "remove qwen 4", "which models do you use",
		"set up my email", "what is qwen 4", "why is qwen 4 slow", "use qwen 4", "which qwen 4.5 fits my computer", "find the best route",
		"write an add-on that says which qwen 4 fits", "don't set up qwen 4", "best fit", ""):
	assert not bestfit.wish(words), words
folder = os.path.join(harness.ROOT, "tests", "eval")
for name in sorted(os.listdir(folder)):
	if name.endswith(".json") and not name.startswith("results"):
		data = json.load(open(os.path.join(folder, name), encoding="utf-8"))
		for item in (data.get("requests") if isinstance(data, dict) else data) or ():
			words = item.get("request") if isinstance(item, dict) else item
			assert not bestfit.wish(words if isinstance(words, str) else ""), (name, words)
print("test_bestfit: all passed. OK")
