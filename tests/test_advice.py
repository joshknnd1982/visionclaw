# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which model fits what the user wants to do, suggested by plain code (claw/advice.py), and how requests went with
each model on this computer (planning.Outcomes). Plain Python: no NVDA, no model.

  python tests/test_advice.py
"""
import json
import os
import re
import tempfile

import harness  # noqa: F401
from visionClaw.claw import advice, catalog, planner, planning
from visionClaw.claw.catalog import CODER, VISION

OWNER = {VISION: "qwen3.5-9b", CODER: "qwen3.5-9b-coder"}
STORED = {"qwen3.5-9b", "qwen3.5-9b-coder"}
CARD, RAM = 8151, 31  # the owner's GeForce RTX 5060 Laptop GPU and memory, 2026-11-19

# What is wanted, from the words.
assert advice.purposesOf("which model should I use for describing pictures") == [advice.SEE]
assert advice.purposesOf("which model is best for writing add-ons") == [advice.CODE]
assert advice.purposesOf("which model plans and carries out tasks best") == [advice.PLAN]
assert advice.purposesOf("the 9b is too slow, should I switch") == [advice.FAST]
assert advice.purposesOf("suggest a model for me") == [advice.PLAN, advice.SEE, advice.CODE]
# The jobs: asked for in words, and not where VisionClaw's installed models or a braille display are meant.
for said in ("which model should I use for describing pictures", "should I switch to a smaller model", "which model is best for writing add-ons",
		"recommend a model for planning", "is a different qwen better for coding", "which quant should I use"):
	assert planner.hint(said) == "model_advice", (said, planner.hint(said))
for said, job in (("Which AI model are you using?", "visionclaw_models"), ("What model is installed?", "visionclaw_models"),
		("what model of braille display do I have", "nvda_info")):
	assert planner.hint(said) == job, (said, planner.hint(said))

# On a computer that cannot hold the mixture of experts, with one model for both jobs: keep it, say why, what was
# measured, and how it went here.
said = advice.advise("which model should I use for planning and doing tasks", catalog.CATALOG, OWNER, STORED, CARD, 16,
	{"qwen3.5-9b": (31, 4)}, (), True)
assert said.startswith("This computer has 8 GB of graphics memory and 16 GB of memory. For planning and carrying out what you ask: "
	"keep Qwen3.5 9B, which you use now"), said
assert "58 of 65 requests in words it had never seen" in said and "went well 31 of 35 times" in said, said
assert said.endswith("VisionClaw only suggests and has changed nothing: to choose, press NVDA+Alt+M, the models window."), said
# On the owner's computer, which can hold it, the measured mixture of experts is suggested for planning (the owner,
# 2026-11-21: "Suggest it"), with what was measured word for word; pictures and add-ons are the same model, said not to be
# measured there, and the models window would choose it for both jobs.
said = advice.advise("which model should I use for planning and doing tasks", catalog.CATALOG, OWNER, STORED, CARD, RAM,
	{"qwen3.5-9b": (31, 4)}, (), True)
assert "For planning and carrying out what you ask: VisionClaw suggests Qwen3.5 35B A3B in place of Qwen3.5 9B" in said, said
assert "1143 of VisionClaw's 1220 test requests" in said and "asked the user 7 times" in said, said
# Qwen3.6 35B A3B was measured too, and is not suggested: the owner said yes to Qwen3.5 35B A3B only.
assert any(ident == "qwen3.6-35b-a3b" for ident, _purpose, _sentence in advice.MEASURED)
# What was measured is found for a model whatever its quant, for a model that sees used for coding, and for a model
# whose own name has "coder" in the middle (until 2026-11-23 Qwen2.5 Coder 1.5B was said to be not measured).
for ident, purpose in (("qwen2.5-coder-1.5b", advice.CODE), ("qwen2.5-coder-1.5b-q6k", advice.CODE), ("qwen3.5-9b-coder", advice.PLAN),
		("qwen3.5-9b-coder-q6k", advice.PLAN), ("qwen3.5-9b", advice.PLAN)):
	found = next(e for e in catalog.CATALOG if e["id"] == ident)
	assert advice._measured(found, purpose).startswith("Measured: "), (ident, purpose, advice._measured(found, purpose))
assert "Qwen3.6" not in said
# Qwen4 35B A3B was measured on every set on 2026-12-09 (docs/STATUS.md): said for it and for it used for coding, in both
# quants; until then it was said to be not measured.
for ident in ("qwen4-35b-a3b", "qwen4-35b-a3b-coder", "qwen4-35b-a3b-q6k", "qwen4-35b-a3b-coder-q6k"):
	found = next(e for e in catalog.CATALOG if e["id"] == ident)
	assert "1378 of VisionClaw's 1461" in advice._measured(found, advice.PLAN), (ident, advice._measured(found, advice.PLAN))
said = advice.advise("suggest a model", catalog.CATALOG, OWNER, STORED, CARD, RAM, {}, (), True)
assert "For describing pictures and the screen: the same model, Qwen3.5 35B A3B, which sees pictures too" in said, said
assert "For writing and fixing add-ons: the same model, Qwen3.5 35B A3B" in said and "not measured on writing add-ons" in said
found = advice.choices("suggest a model", catalog.CATALOG, CARD, RAM, OWNER, True)
assert (found[VISION]["id"], found[CODER]["id"]) == ("qwen3.5-35b-a3b", "qwen3.5-35b-a3b-coder"), found
# Asked only about pictures, add-ons, speed or stubborn programs, where it was not measured, the older suggestions stand.
assert advice.pick(advice.SEE, catalog.CATALOG, CARD, RAM, OWNER, True)[0]["id"] == "qwen3.5-9b"
assert advice.pick(advice.CODE, catalog.CATALOG, CARD, RAM, OWNER, True)[0]["id"] == "qwen3.5-9b-coder"
assert advice.pick(advice.ACCESS, catalog.CATALOG, CARD, RAM, OWNER, True)[0]["id"] == "qwen3.5-9b"
assert not catalog.isMoe(advice.pick(advice.FAST, catalog.CATALOG, CARD, RAM, OWNER, True)[0])
# Without a graphics card it is not suggested, however much memory: it was measured with one.
assert not catalog.isMoe(advice.pick(advice.PLAN, catalog.CATALOG, 0, 128, OWNER, True)[0])
# Faster: a smaller one in place of what is used, said to be less exact and not measured, and not on the disk.
said = advice.advise("should I switch to a smaller model", catalog.CATALOG, OWNER, STORED, CARD, RAM)
assert "VisionClaw suggests Qwen3.5 4B in place of Qwen3.5 9B" in said and "less exact" in said, said
assert "It is not on your disk yet" in said and "has not been measured" in said, said
# What the user asked to be remembered about a model is their review: a model they said is too slow brings speed in.
said = advice.advise("which model for pictures", catalog.CATALOG, OWNER, STORED, CARD, RAM, {}, ["The 9B model is too slow for me"], True)
assert "For answering faster" in said and "You asked VisionClaw to remember: The 9B model is too slow for me." in said, said
assert advice.remembers(["The 9B model is too slow", "My display is a Focus 40", "I prefer Qwen"]) == ["The 9B model is too slow", "I prefer Qwen"]
# Coding with one model for both jobs: it is kept, as it is loaded once; with two models, a coder that fits.
said = advice.advise("which model is best for writing add-ons", catalog.CATALOG, OWNER, STORED, CARD, RAM, {}, (), True)
assert "For writing and fixing add-ons: keep Qwen3.5 9B" in said, said
said = advice.advise("which model is best for writing add-ons", catalog.CATALOG, {VISION: "qwen3.5-4b", CODER: "qwen2.5-coder-1.5b"},
	{"qwen3.5-4b", "qwen2.5-coder-1.5b"}, CARD, RAM)
assert "VisionClaw suggests Qwen2.5 Coder 7B in place of Qwen2.5 Coder 1.5B" in said, said
# No graphics card: the largest that fits the memory, said to run slower; the very smallest are never suggested.
said = advice.advise("which model for pictures", catalog.CATALOG, {VISION: "qwen3.5-2b", CODER: "qwen2.5-coder-1.5b"}, set(), 0, 8)
assert said.startswith("This computer has no dedicated graphics card, and 8 GB of memory.") and "runs slower" in said, said
assert "0.8B" not in said and "0.5B" not in said
# Every suggestion only says what was measured, word for word from MEASURED, and is short enough to be a tool's answer.
for words in ("suggest a model", "which model for pictures", "smaller model please", "which model for code"):
	for card, ram in ((CARD, RAM), (0, 8), (24000, 64), (4096, 16)):
		said = advice.advise(words, catalog.CATALOG, OWNER, STORED, card, ram, {"qwen3.5-9b": (3, 1)}, (), True)
		assert len(said) <= 1400 and "NVDA+Alt+M" in said and "changed nothing" in said, said
		assert "went well" not in said  # fewer than LEAST_SEEN requests say nothing
		for claim in re.findall(r"Measured: (.*?)\.", said):
			assert any(claim == sentence for _ident, _purpose, sentence in advice.MEASURED), claim
		assert not re.search(r"\b(colou?r|look at|see the|as you can see)\b", said, re.IGNORECASE), said
# The suggested model is always one of the catalog's, in the suggested quant.
for purpose in (advice.PLAN, advice.SEE, advice.CODE, advice.FAST):
	for card, ram in ((CARD, RAM), (0, 8), (24000, 64)):
		entry, _why = advice.pick(purpose, catalog.CATALOG, card, ram, OWNER, True)
		assert entry is not None and catalog.quantOf(entry) == catalog.DEFAULT_QUANT, (purpose, card)
		assert entry.get("suggest", True) is not False or purpose == advice.FAST, entry["id"]

# By hardware and task (the owner, 2026-11-19): stubborn programs, hard cases, asking by voice, and the quant the card
# has room for. The model for hard cases is never suggested for an everyday job.
assert advice.purposesOf("which model is best for fixing stubborn inaccessible programs") == [advice.ACCESS, advice.HARD]
assert advice.purposesOf("should I get the 14b for hard cases") == [advice.HARD]
assert advice.purposesOf("which speech model should I use for dictation") == [advice.VOICE]
assert advice.purposesOf("suggest a bigger model") == [advice.PLAN, advice.SEE, advice.CODE]
said = advice.advise("which model is best for fixing stubborn inaccessible programs", catalog.CATALOG, OWNER, STORED, CARD, RAM, {}, (), True)
assert "For making stubborn programs, controls and web pages usable: keep Qwen3.5 9B" in said, said
assert "For hard cases, such as an add-on the everyday models could not write or a control they could not tell: Qwen3 14B" in said
assert "shared between the card and the processor" in said and "only after you say yes" in said and "not on your disk yet" in said
assert "The Q6_K of Qwen3.5 9B does not fit your graphics card whole" in said, said
# A computer that cannot hold it is told so, and the everyday models do every case.
said = advice.advise("should I get the 14b for hard cases", catalog.CATALOG, OWNER, STORED, 4096, 8)
assert "For hard cases: no larger model is suggested, as it needs about 10 GB" in said, said
# With no graphics card it runs on the processor alone, said to be slow; with a large card, whole.
assert "processor alone" in advice.advise("hard cases", catalog.CATALOG, OWNER, STORED, 0, 32)
assert "fits your graphics card whole" in advice.advise("hard cases", catalog.CATALOG, OWNER, STORED, 16384, 32)
# A small card has room for the Q6_K of what is suggested, and is told so without suggesting it.
said = advice.advise("suggest a model", catalog.CATALOG, OWNER, STORED, 4096, 8)
assert "Your graphics card also has room for the Q6_K of Qwen3.5 2B" in said and "so Q4_K_M is suggested" in said, said
# Asking by voice: the measured speech model, on the processor, and only in Q8_0.
said = advice.advise("which speech model should I use for dictation", catalog.CATALOG, OWNER, STORED, CARD, RAM)
assert "For asking by voice: Qwen3-ASR 0.6B" in said and "24 of 24" in said and "only as Q8_0" in said, said
assert "Each model comes as Q4_K_M" not in said
# Larger: the everyday models, and the model for hard cases named; however long, the last sentence is kept.
said = advice.advise("suggest a bigger model", catalog.CATALOG, OWNER, STORED, 0, 16)
assert "For hard cases" in said and said.endswith("to choose, press NVDA+Alt+M, the models window."), said
assert len(said) <= 1400
for words in ("which model for stubborn controls", "hard cases", "speech model", "bigger model", "suggest a model"):
	for card, ram in ((CARD, RAM), (0, 8), (24000, 64), (4096, 16), (0, 64)):
		said = advice.advise(words, catalog.CATALOG, OWNER, STORED, card, ram, {}, (), True)
		assert len(said) <= 1400 and said.endswith("press NVDA+Alt+M, the models window."), said
		for claim in re.findall(r"Measured: (.*?)\.", said):
			assert any(claim == sentence for _ident, _purpose, sentence in advice.MEASURED), claim
		for purpose in advice.purposesOf(words):
			entry, _why = advice.pick(purpose, catalog.CATALOG, card, ram, OWNER, True)
			assert purpose == advice.HARD or not catalog.isEdge(entry), (words, purpose, card)
# What the models window would choose for what the user wants to do: the everyday models and, for stubborn programs,
# the model for hard cases where the computer can hold it.
found = advice.choices("fix stubborn controls", catalog.CATALOG, CARD, RAM, OWNER, True)
assert found[VISION]["id"] == "qwen3.5-9b" and found[advice.HARD]["id"] == "qwen3-14b", found
assert advice.choices("fix stubborn controls", catalog.CATALOG, 4096, 8, OWNER, True)[advice.HARD] is None
found = advice.choices("writing add-ons", catalog.CATALOG, 4096, 8, {VISION: "qwen3.5-2b", CODER: "qwen2.5-coder-1.5b"})
assert found[CODER]["id"] == "qwen2.5-coder-1.5b" and found[advice.HARD] is None, found

# How requests went with each model on this computer: counted, kept in a file, read back.
folder = tempfile.mkdtemp()
path = os.path.join(folder, "models-went.json")
outcomes = planning.Outcomes(path)
for good in (True, True, False):
	outcomes.keep("qwen3.5-9b", good)
outcomes.keep("", True)  # no model, nothing kept
assert outcomes.counts() == {"qwen3.5-9b": (2, 1)}
assert planning.Outcomes(path).counts() == {"qwen3.5-9b": (2, 1)}
assert json.load(open(path, encoding="utf-8")) == {"qwen3.5-9b": [2, 1]}
open(path, "w", encoding="utf-8").write("not json")
assert planning.Outcomes(path).counts() == {}  # a file that cannot be read is no fault
print("OK")
