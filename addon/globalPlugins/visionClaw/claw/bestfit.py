# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - "set up Qwen 4 for this computer": which build of a model family with which engine to suggest here, and every
# other choice below it (docs/PLAN-janas-lookatmyquant.md, J5). The owner said on 2026-12-21: "visionclaw must scan and
# detect the user's hardware and decide which qwen and build and headless runner will work best". Plain code decides from
# what was read of the computer (claw/fitcheck.py, claw/scan.py) and from what was measured; no model is asked, nothing is
# hidden, and the user chooses. No NVDA dependencies.
#
# The ladder, from what was measured on 2026-12-21 on the owner's computer and on stand-ins for smaller ones (docs/STATUS.md,
# "Janas-LLM measured"):
#   1. The model fits the memory, with a graphics card's beside it: llama.cpp, in Unsloth's quant for this computer
#      (fitcheck.suggestQuant). Janas-LLM was slower there in everything.
#   2. Most of it fits (PARTLY) and the drive is fast: llama.cpp too, which reads the rest from the drive; with the memory of
#      a 24 GB computer it still was the faster one.
#   3. Less fits, there is no graphics card, and the drive is fast: Janas-LLM, with the experts it uses most in memory; with
#      the memory of a 16 GB computer it gave the first word of a long request after 35 seconds where llama.cpp took 78.
#   4. Anything else: a smaller Qwen model first, and Qwen 4 to be chosen all the same.
# What the test on this computer measured (janasupdate.py) takes the place of steps 1 to 3 for the same file.

import collections
import re

from . import backend, enginekinds, fitcheck, host, janas
from .catalog import CODER, VISION, _modelOf, displayName, expertsGb, isAbliterated, isJns, isMoe, quantOf, recommend, variants

FAMILY = re.compile(r"^qwen(\d+)")
LLAMA, JANAS = enginekinds.LLAMA_ID, enginekinds.JANAS_ID
# How much of a model must fit the memory for llama.cpp to read the rest from the drive while it answers.
PARTLY = 0.7
# How many megabytes a second a drive must read for a model that does not fit the memory, about half of a usual NVMe SSD; a
# SATA SSD reads about 550. Where it was not timed, the kind of drive decides.
FAST_DRIVE = 1500.0

# entry: the model's vision entry; engine: LLAMA or JANAS; suggested; why: a sentence, or ""; expect: what it is like here;
# heavy: whether the user is asked before it is tried.
Row = collections.namedtuple("Row", "entry engine suggested why expect heavy")


def fastDrive(here, scan):
	if here.diskKind == "hdd" or scan.bus in ("usb", "sd"):
		return False
	if scan.readMBps:
		return scan.readMBps >= FAST_DRIVE
	return scan.bus == "nvme"


def _turns(here, scan):
	return here.diskKind == "hdd" or scan.bus in ("usb", "sd")


def janasRuns(scan):
	"""Why Janas-LLM cannot run on this computer, in words, or "" where it can by what was read."""
	if host.LINUX:
		return "" if host.paths().get("janas") else "Janas-LLM did not come with this package of VisionClaw"
	if scan.arch not in janas.ARCHES:
		return "Janas-LLM is made for Windows on x64 and ARM processors only"
	if janas.windowsOk(scan.windows) is False:
		return "Janas-LLM needs Windows 10, version 1903, or later"
	return ""


def _held(entry, here):
	"""How much of a model the memory holds, with a graphics card's own beside it: 1.0 for all of it."""
	if not here.ramGb:
		return 1.0
	kind, device, _share = fitcheck.place(entry, here)
	card = max(0.0, device.totalMb / 1024 - fitcheck.CARD_SPARE_GB) if kind == "card" else 0.0
	return max(0.0, here.ramGb - fitcheck.MEMORY_SPARE_GB + card) / entry["memoryGb"]


def _hasCard(here):
	first = backend.plan(here.choice, here.devices)[0]
	return first.device is not None and first.device.dedicated


def _roomInJanas(entry, here, scan):
	free = scan.freeGb if scan.freeGb else here.ramGb
	return free is None or janas.cacheGb(free, *expertsGb(entry)) is not None


def _isFamily(entry, family):
	found = FAMILY.match(entry["dir"])
	return found is not None and found.group(1) == family


def suggest(entries, here, scan, tests=None, family="4"):
	"""(entry, engine, why) to suggest first for a family, whose Q4_K_M entry and its quants are among entries."""
	tests = tests or {}
	first = next(e for e in entries if e["role"] == VISION and quantOf(e) == "Q4_K_M" and not isAbliterated(e) and not isJns(e)
		and _isFamily(e, family))
	kinds = variants(entries, first)
	entry, _words = fitcheck.suggestQuant(kinds, here)
	best = next((e for e in kinds if quantOf(e) == "UD-Q4_K_XL"), first)
	fits = fitcheck.memoryOk(entry, here) is not False
	if not _turns(here, scan):
		if fits and quantOf(entry) != fitcheck.FLOOR:
			where = "your graphics card and memory together" if _hasCard(here) else "this computer's memory"
			found = entry, LLAMA, f"It fits {where}, and llama.cpp was the faster engine for that wherever it was measured."
			return _measured(found, tests)
		if _held(best, here) >= PARTLY and fastDrive(here, scan):
			return _measured((best, LLAMA, "Most of it fits this computer's memory, and your drive is fast enough for the rest. With "
				"the memory of a 24 GB computer llama.cpp was still the faster engine."), tests)
		if (not _hasCard(here) and fastDrive(here, scan) and not janasRuns(scan) and _roomInJanas(first, here, scan)):
			return _measured((first, JANAS, "It is larger than this computer's memory. Janas-LLM keeps the parts it uses most in "
				"memory and reads the others from your drive, which is fast: with the memory of a 16 GB computer it gave the first "
				"word of an answer to a long request after 35 seconds, where llama.cpp took 78. It is slow all the same: a "
				"smaller Qwen model answers much sooner."), tests)
	card = max((d.totalMb for d in here.devices if d.dedicated), default=0)
	name = recommend(VISION, here.ramGb, card)
	small = next((e for e in entries if e["id"] == name), None) or first
	small, _words = fitcheck.suggestQuant(variants(entries, small), here)
	if _turns(here, scan):
		why = "Qwen 4 reads parts of its file from the drive for every word, and this drive is too slow for that"
	else:
		why = "Qwen 4 is much larger than this computer's memory" + (
			"" if fastDrive(here, scan) else ", and the drive is too slow to read it from while it answers")
	return small, LLAMA, f"{why}. This smaller Qwen model fits and answers far sooner."


def _measured(found, tests):
	"""The suggestion after what the test on this computer measured of the same file with both engines."""
	entry, engine, why = found
	test = tests.get(fileOf(entry))
	faster = janas.faster(test)
	if faster is None or (faster and engine == JANAS) or (not faster and engine == LLAMA):
		return found
	return entry, (JANAS if faster else LLAMA), "Both engines were timed on this computer with this file. " + janas.timingText(test)


def fileOf(entry):
	"""The name a model's timing is kept under: its first file's."""
	return next(f["name"] for f in entry["files"] if f["kind"] == "model")


def janasExpect(entry, tests=None):
	"""What a model in Janas-LLM is like, in words: as timed on this computer, else a rough guess."""
	test = (tests or {}).get(fileOf(entry))
	if test and test.get("janas"):
		return (f"timed here: the first word of an answer to a long request after {test['janas']['wait']:.0f} seconds, then about "
			f"{test['janas']['wrote']:.0f} words a second")
	jns = isJns(entry)
	words, reads = (fitcheck.JNS_WORDS, fitcheck.JNS_READS) if jns else (fitcheck.JANAS_WORDS, fitcheck.JANAS_READS)
	return (f"here {fitcheck.speedText(words)}, a rough guess from one computer, {fitcheck.waitText(fitcheck.waitRange(reads))} "
		"before the first word of a long request")


def rows(entries, here, scan, tests=None, family="4"):
	"""Every choice of the set-up, the suggested one first: each quant of the family's model in llama.cpp, then in
	Janas-LLM where it can run here, then the models in Janas's own format."""
	entry, engine, why = suggest(entries, here, scan, tests, family)
	members = [e for e in entries if e["role"] == VISION and not isAbliterated(e) and _isFamily(e, family)]
	noJanas = janasRuns(scan)
	found = []
	chosen = [(entry, engine)] + [(e, LLAMA) for e in members if not isJns(e)] + (
		[] if noJanas else [(e, JANAS) for e in members if isMoe(e)])
	for one, kind in chosen:
		first = not found
		if not first and one["id"] == entry["id"] and kind == engine:
			continue
		if kind == LLAMA:
			fit = fitcheck.check(one, here)
			expect, heavy = fitcheck.label(fit, fitcheck.measuredHere(one, here) is not None), fit.heavy
		else:
			fits = _roomInJanas(one, here, scan)
			expect, heavy = janasExpect(one, tests) if fits else "too little memory is free for it now", True
		found.append(Row(one, kind, first, why if first else "", expect, heavy))
	return found


def rowText(row, missingBytes=0):
	"""One choice in the list, in words. missingBytes: what is left to download of it."""
	engine = {LLAMA: "llama.cpp", JANAS: janas.NAME}[row.engine]
	text = ("Suggested: " if row.suggested else "") + f"{displayName(row.entry)} in {engine}, {row.expect}, "
	text += "on this computer" if not missingBytes else f"{missingBytes / 2 ** 30:.1f} GB to download"
	if isJns(row.entry):
		text += ", text only, not measured with VisionClaw's own tests"
	elif row.engine == JANAS:
		text += ", pictures by another model"
	return text


def coderOf(entries, entry):
	"""The entry of the same file for the other job, so that one model does both."""
	return next((e for e in entries if e["role"] == CODER and _modelOf(e) == _modelOf(entry) and quantOf(e) == quantOf(entry)), None)


def headText(noJanas=""):
	"""What stands above the facts in the window."""
	return ("VisionClaw looked at this computer to find the build of Qwen 4 and the engine that fit it best. The suggestion is the "
		"first choice in the list; every other one is below it, and the choice is yours. Abliterated versions of Qwen 4 are in the "
		"models window, NVDA+Alt+M." + (f" {noJanas}, so only llama.cpp is offered here." if noJanas else ""))


def question(row, missingBytes, engineBytes, here):
	"""The question before a choice is carried out, whole: every download, its size, where it is from, its licence, and
	what changes. engineBytes: the size of the Janas download, 0 where it is here or not needed."""
	name = displayName(row.entry)
	engine = {LLAMA: "llama.cpp", JANAS: janas.NAME}[row.engine]
	source = row.entry["source"]
	lines = [f"Use {name} in {engine} for planning, answering and writing?"]
	if missingBytes:
		lines.append(f"It downloads {missingBytes / 2 ** 30:.1f} GB from {source} on Hugging Face, under the {row.entry['licence']} licence.")
	if engineBytes:
		lines.append(f"It also downloads the {janas.NAME} engine, {engineBytes / 2 ** 20:.0f} MB, from github.com/{janas.REPO}, under the "
			"GNU General Public License, version 3 or later; its source is on the same page. It is a young engine, which few "
			"Windows computers have run. VisionClaw tests it with this model before it is used.")
	if row.heavy:
		lines.append(f"It is heavy for this computer: {row.expect}.")
	if row.engine == JANAS:
		lines.append("Pictures go to another model, in llama.cpp.")
	lines.append("Your models of now stay on the disk, and you can change back in the models window or in words.")
	if missingBytes and fitcheck.diskOk(missingBytes, here) is False:
		return fitcheck.roomText(missingBytes, here)
	return " ".join(lines)


# --- What the user's words ask ---

JOB = "best_fit"
_HOW_WHY = re.compile(r"^\W*(?:please\s+)?(?:how|why)\b", re.IGNORECASE)
_NOT = re.compile(r"\b(?:don'?t|do not|never|remove|delete|uninstall|add-?on|skill|quiz|write)\b", re.IGNORECASE)
_QWEN4 = r"qwen[ -]?(?:4|four)(?!\.?\d)(?:[ -]?35b)?(?:[ -]?a3b)?"
_HERE = r"(?:this|my|the) (?:computer|pc|laptop|machine|hardware)"
_WISH = (
	re.compile(rf"\bset(?:ting)? ?up {_QWEN4}\b|\bset {_QWEN4} up\b", re.IGNORECASE),
	re.compile(rf"\b(?:which|what)\b.{{0,40}}\b{_QWEN4}\b.{{0,40}}\b(?:fits?|best|suits?|right|work|run|should i|good)\b", re.IGNORECASE),
	re.compile(rf"\b(?:best|right)\b.{{0,30}}\b{_QWEN4}\b.{{0,40}}\b{_HERE}\b", re.IGNORECASE),
	re.compile(rf"\bfind\b.{{0,20}}\bbest fit\b.{{0,30}}\b{_HERE}\b", re.IGNORECASE),
	re.compile(rf"\b(?:can|will|does|would)\b.{{0,20}}\b{_HERE}\b.{{0,15}}\brun {_QWEN4}\b", re.IGNORECASE),
)


def wish(part):
	"""Whether the user's words ask to find what of Qwen 4 fits this computer, or to set it up. Kept narrow: Qwen 4 named,
	or "the best fit for this computer"; which model is best for a job stays with claw/advice.py, and a how-question is
	answered and starts nothing."""
	text = " ".join(str(part or "").split())
	return bool(text and not _HOW_WHY.match(text) and not _NOT.search(text) and any(p.search(text) for p in _WISH))


def jobOf(part):
	return JOB if wish(part) else None
