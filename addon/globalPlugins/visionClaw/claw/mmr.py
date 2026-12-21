# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - lines that say the same thing do not take each other's place. A small model is given two or three
# lines; when two of them are nearly the same text, the second is a line wasted, and the line that would have said
# something else was left out. So, among the lines that were found, one that repeats a line already chosen gives
# way to the next line that says something else. Nothing is taken away: where there is room, the line that
# repeats still comes, after the others.
#
# This is maximal marginal relevance (MMR): each line is taken in turn by how well it fits, less what it repeats of
# those taken before it. The idea is ported from SmallClaw (XposeMarket, MIT: src/tools/memory-mmr.ts), written
# anew in Python. What is different here: a line counts as a repeat only from a floor on, and below it nothing is
# taken off. Two lines about the same question always share words, and VisionClaw's ranking (claw/ranking.py,
# claw/scratchpad.py) was measured as it is, so lines that merely share words keep their order.
#
# The floor was set by measuring, on 2026-11-20, what look_up gives for the 703 requests of the evaluation sets
# with the sources of the live test, among them NVDA's own user guide (no model): at 0.6 and 0.7 six results
# changed, and in three of them a passage gave way that only shared a table of keys with another, twice to the
# key table of a braille display; at 0.8 three changed, all of them sections NVDA's user guide has twice in
# nearly the same words; at 0.9 two. So 0.8: only what is nearly the same text. Measure again before moving it.
# Python's standard library only. No NVDA dependencies.

import re

# Two lines are compared by their words of three letters or more, as sets: what they share over what they have
# together (Jaccard). From FLOOR on, the second is a repeat of the first.
FLOOR = 0.8
# How much a repeat loses of its fit, where the best line's fit is 1. More than half: the scratchpads keep lines
# that fit at least half as well as the best (scratchpad.RELATIVE), so there a repeat comes after every line that
# says something else.
WEIGHT = 0.6
_WORD = re.compile(r"[a-z0-9]{3,}")


def words(text):
	"""The words a text is compared by: letters and digits, three or more, in small letters."""
	return frozenset(_WORD.findall(str(text or "").lower()))


def alike(first, second):
	"""How much two sets of words are the same, from 0 to 1: what they share over what they have together."""
	if not first or not second:
		return 0.0
	shared = len(first & second)
	return shared / (len(first) + len(second) - shared)


def repeats(first, second, floor=None):
	"""Whether two sets of words are nearly the same text. floor: FLOOR as it is when this is called, unless
	given; with the floor above 1 nothing is a repeat, which is how this is turned off for measuring."""
	floor = FLOOR if floor is None else floor
	return floor <= 1 and alike(first, second) >= floor


def order(scores, texts, limit=None, weight=None, floor=None):
	"""The places of the items in the order they are to be given, at most limit.
	scores: how well each item fits, the larger the better; texts: what each says. The best comes first, as
	before; each one after it is the one that fits best once a repeat of one taken before it has lost `weight`
	of its fit. Among equals the earlier item comes first, so items that repeat nothing keep the order of their
	scores."""
	weight = WEIGHT if weight is None else weight
	count = min(len(scores), len(texts))
	if not count:
		return []
	limit = count if limit is None else max(0, min(limit, count))
	best = max(scores[:count])
	fits = [(score / best if best > 0 else 0.0) for score in scores[:count]]
	said = [words(text) for text in texts[:count]]
	left = sorted(range(count), key=lambda at: (-fits[at], at))
	chosen = []
	# Which items repeat one taken before them: held only against the item just taken, so that a long document's thousand
	# passages are compared pair by pair once. Compared anew with every item taken, as until 2026-12-21, one question
	# about a document of 450,000 characters took more than 100 seconds here before any model was asked.
	repeated = [False] * count
	while left and len(chosen) < limit:
		pick, top = None, None
		for at in left:
			value = fits[at] - (weight if repeated[at] else 0.0)
			# Strictly better only: among equals the one that came first in the order of the scores stays first.
			if top is None or value > top + 1e-12:
				pick, top = at, value
		chosen.append(pick)
		left.remove(pick)
		for at in left:
			if not repeated[at] and repeats(said[at], said[pick], floor):
				repeated[at] = True
	return chosen


def spread(texts, limit=None, floor=None):
	"""For items that come in an order and have no score: the places of the items with those that repeat an
	earlier one moved behind the rest, at most limit. The others keep their order."""
	said = [words(text) for text in texts]
	first, after = [], []
	for at in range(len(texts)):
		if any(repeats(said[at], said[taken], floor) for taken in first):
			after.append(at)
		else:
			first.append(at)
	found = first + after
	return found if limit is None else found[:max(0, limit)]
