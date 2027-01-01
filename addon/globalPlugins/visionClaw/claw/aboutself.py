# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what VisionClaw has, as small passages for a question (docs/skillschain.md, Part 08; Phase 8): its
# chains of steps, its abilities that work through a command, the tools it downloaded, and what it learned by itself.
# look_up (asktools.py) asks these beside NVDA, the program, the window and Windows, so that "how do I show file
# extensions" or "what chains are there" is answered from what is really on this computer, with the words to say.
#
# Plain code finds every passage, and each kind has a gate of its own, kept narrow: a question that names none of
# these gets none of them. What was learned is never given in a private place (claw/learnrules.py): whoever asks
# says so. Nothing here is asked of a model, nothing is run, and nothing is changed.
# No NVDA dependencies.

import re

from . import psabilities

CHAINS = "VisionClaw's chains"
ABILITIES = "VisionClaw's abilities"
TOOLS = "VisionClaw's list of tools"
LEARNED = "what VisionClaw learned by itself"
# How each passage's title begins; claw/prompts.py tells an answer made from them what they are by these words.
HEADS = {
	CHAINS: "From VisionClaw's chains", ABILITIES: "From VisionClaw's abilities", TOOLS: "From VisionClaw's list of tools",
	LEARNED: "From what VisionClaw learned by itself"}
MAX_CHAINS = 13
MAX_ABILITIES = 4
MAX_LEARNED = 6
ABOUT_CHARS = 320

_CHAIN = re.compile(r"\bchains?\b(?!\s+(?:saw|reaction|store|mail|letter|link fence))", re.IGNORECASE)
# A question that asks how something is done or whether VisionClaw can do it: only then an ability is named.
_HOW = re.compile(
	r"^\W*(?:how (?:do|can|could|would|should|to)\b|can (?:you|visionclaw|i)\b|could (?:you|visionclaw|i)\b|is there (?:a|any) way\b|"
	r"are you able\b|is it possible\b|what (?:can|could) (?:you|visionclaw) do\b|do you know how\b)", re.IGNORECASE)
_TOOL = re.compile(
	r"\btools? (?:did |have |has )?(?:you|visionclaw)\b|\b(?:you|visionclaw)(?:'s| has| have)? (?:downloaded|installed)\b.{0,30}\btools?\b"
	r"|\bcommand[- ]line tools?\b|\bcoreutils\b|\bdownloaded tools?\b", re.IGNORECASE)
_LEARN = re.compile(
	r"\b(?:you|visionclaw)\b.{0,30}\b(?:learn(?:ed|t|s|ing)?|noticed|picked up|worked out)\b"
	r"|\blearn(?:ed|t|ing)? by (?:yourself|itself)\b|\blearned (?:skills?|chains?|instructions?)\b", re.IGNORECASE)


def _sentences(text, most=ABOUT_CHARS):
	"""The first whole sentences of a text that fit; never a sentence cut in the middle."""
	out = ""
	for sentence in re.split(r"(?<=[.!?])\s+", " ".join(str(text or "").split())):
		if not sentence or len(out) + len(sentence) + 1 > most:
			break
		out += (" " if out else "") + sentence
	return out


def chainPassages(question, chains):
	"""A passage for each chain that can be used, where the question speaks of chains."""
	if chains is None or not _CHAIN.search(question or ""):
		return []
	found = []
	for chain in chains.all():
		if not chains.usable(chain):
			continue
		steps = "; then ".join(link.title or link.id for link in chain.links)
		starts = f" It starts when a request has words such as: {chain.when[0]}." if chain.when else ""
		found.append((
			f"{HEADS[CHAINS]}: {chain.name}",
			f"The chain {chain.name}: {chain.description} Its steps, in order: {steps}.{starts} To run it by name, say: run the chain {chain.name}.",
			CHAINS))
	return found[:MAX_CHAINS]


def abilityPassages(question, abilities, here=None):
	"""A passage for each ability whose own starting words are in a question that asks how something is done or
	whether VisionClaw can do it: what it does, whether it changes something, and the words that ask for it."""
	text = str(question or "")
	if abilities is None or not _HOW.search(text):
		return []
	words = psabilities._wordsOf(text)
	hits = []
	for ability in abilities.sources():
		if ability.linux == "windows":
			continue  # only there on Windows
		hit = max((len(psabilities._wordsOf(phrase)) for phrase in ability.when if len(psabilities._wordsOf(phrase)) >= 2 and psabilities.phraseIn(phrase, words)), default=0)
		if hit:
			hits.append((-hit, ability.name, ability))
	found = []
	for _hit, _name, ability in sorted(hits, key=lambda item: item[:2])[:MAX_ABILITIES]:
		does = (
			"It only looks and changes nothing." if ability.looks else
			"It changes something: VisionClaw says in plain words what it would change and asks first.")
		about = _sentences(ability.about)
		found.append((
			f"{HEADS[ABILITIES]}: {ability.name}",
			f"VisionClaw can do this itself: {ability.description} {does} Words that ask for it: {ability.when[0]}." + (f" {about}" if about else ""),
			ABILITIES))
	return found


def toolPassages(question, tools):
	"""What VisionClaw downloaded and what is on this computer, where the question speaks of its tools."""
	if tools is None or not _TOOL.search(question or ""):
		return []
	try:
		said = " ".join(str(tools.infoText(question) or "").split())
	except Exception:
		return []
	return [(f"{HEADS[TOOLS]}: what was downloaded and what is here", said, TOOLS)] if said else []


def learnedPassages(question, journal, kinds=None, said=None, private=False):
	"""What VisionClaw wrote down by itself, the newest first, where the question asks about learning; nothing in
	a private place. journal: claw/learned.Journal. kinds: the kinds that are told. said: {kind: words for it}."""
	if journal is None or private or not _LEARN.search(question or ""):
		return []
	found = []
	for item in journal.all():
		if item.get("aside") or (kinds is not None and item.get("kind") not in kinds):
			continue
		kind = (said or {}).get(item.get("kind"), "something it wrote down")
		where = f" It was learned in {item['program']}." if item.get("program") else ""
		found.append((
			f"{HEADS[LEARNED]}: {kind}", f"VisionClaw learned {kind}: {item.get('text', '')}{where} To take the newest away, say: undo that.", LEARNED))
		if len(found) >= MAX_LEARNED:
			break
	return found


def passages(question, chains=None, abilities=None, tools=None, journal=None, kinds=None, said=None, private=False, here=None):
	"""[(title, text, origin)] of everything above that a question opens. A fault in one kind leaves the others."""
	found = []
	for make in (
			lambda: chainPassages(question, chains), lambda: abilityPassages(question, abilities, here),
			lambda: toolPassages(question, tools), lambda: learnedPassages(question, journal, kinds, said, private)):
		try:
			found += make()
		except Exception:
			continue
	return found
