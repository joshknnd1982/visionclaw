# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - words typed in a hurry, spelled the way they sound, or written down wrongly by the speech model, read
# as the words that were meant, by plain code. The owner said on 2026-11-25: "visionclaw must be much more flexible.
# If user misspells words or mistypes a prompt, visionclaw should compensate for that. some users will have bad
# speling or mistype due to typing quickly. sometimes the whisper model may misunderstand, visionclaw must
# compensate", and then: "let visionclaw models, skills, memory, scratchpad, assist with understanding typos."
#
# How it works, in the order it is done (correct):
#   - Words VisionClaw knows come from its own text (understanding.md, the jobs' own words, the skills, the notes, the
#     guides; builtIn), from what the add-on adds (NVDA's own user guide on this computer, the user's skills), and for
#     one request from where the user is and what is remembered (the names of the window and its controls, the
#     program's learning scratchpad, the user's memories, the words the user taught). Words of request-like text are
#     the words a mistake may be corrected to; every word of every text counts as a real word that is never changed.
#   - A word that is a real word is never changed by itself: VisionClaw's own text says so, the words where the user
#     is say so, or Windows' own spell checker on this computer says so (oracle, winspell.py). Nothing goes online.
#   - A name spelled out in letters ("N V D A") is joined; two pieces that make one known word where the pair is
#     never written apart ("note pad", "re cycle") are joined; a word run together ("turnoff") is split.
#   - A word that is no real word is compared with the words it may be: a letter missing, one too many, two letters
#     the wrong way round, a key next to the right one, a letter doubled or not, a vowel for a vowel, or the same
#     sound (cost, sound). The closest is taken only when it is clearly closer than every other; where two are as
#     close, nothing is decided here: the request carries a doubt, which a model may settle by choosing among them
#     (the orchestrator, doubtQuestion), and else the word stays as it was typed.
#   - Two words in a row that are no pair VisionClaw knows, where one of them sounds like or is one letter from the
#     word of a pair it does know ("system tree", "typing eco", "write click"), are read as that pair. A short word of
#     the language's own (the, of, from) is never changed this way.
# What is never changed: what the grammar puts aside (words in quotes, text to be typed, a name given, a search, an
# address, a file name, keys), a word of two letters or fewer, a word with a digit, a name written with a capital
# in the middle of a sentence unless it is close to a name VisionClaw knows, and every word of a request to remember,
# to make a skill or to teach a word (claw/understand.py). What was changed is said: the answer begins "Understood as".
# No model is asked here, nothing is learned here, and nothing goes online. No NVDA dependencies.

import math
import os
import re
import threading
from collections import Counter

from . import debuglog, host

HERE = os.path.dirname(os.path.abspath(__file__))

# How the change was found, for VisionClaw's log and the tests.
TYPO, SOUND, JOINED, SPLIT, LETTERS, PAIR = "typo", "sound", "joined", "split", "letters", "pair"

# The cost of each kind of slip, out of 1 for any other letter. Measured on nothing: these are the usual weights of
# a typing model, set before the sets in tests/eval/typos*.json were run.
NEAR_KEY = 0.6      # a key next to the right one
VOWEL = 0.8         # a vowel for another vowel: spelled the way it sounds
SAME_SOUND = 0.8    # c for k, s for z and the like
SWAPPED = 0.6       # two letters the wrong way round
DOUBLED = 0.5       # a letter doubled, or a double letter typed once
MISSED_VOWEL = 0.8  # a vowel left out
SOUND_BONUS = 0.3   # the word sounds the same as the one it may be
# How far a word may be from what it is corrected to, by its length in letters. A short word has many neighbours.
LIMITS = ((3, 0.6), (4, 1.0), (5, 1.2), (7, 1.6))
LONG_LIMIT = 2.0
# To a word that is only in the guides and the notes, and not in what people ask, a word may be at most this far.
PLAIN_LIMIT = 1.0
# How much closer the best word must be than the next one to be taken without a doubt.
MARGIN = 0.3
# How much how often a word is written, and whether it is in what people ask, weigh beside the cost of the slip.
FREQUENT = 0.06
ASKED_BONUS = 0.2
# At most this many words a doubt offers, and at most this many doubts a request carries.
MAX_CHOICES = 4
MAX_DOUBTS = 2
# A word of fewer letters is never changed by itself.
MIN_LETTERS = 3
# Without Windows' spell checker to say which words are real, plain code changes a word by itself only where its slip
# costs at most this much strictly (cost(strict=True): two letters the wrong way round, a doubled letter), or a known
# pair with a neighbour says which word it is. Any other closest word is left as a doubt for a model.
UNVOUCHED = 0.6
# A known pair or three counts as the words around a word only where it is written at least this often.
PAIR_LEAST = 2
# A three of two short words (up a ___) offers at most this many words, or it says nothing.
SHORT_THREES = 8

_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
_VOWELS = frozenset("aeiou")
_CLASSES = ("ck", "sz", "fv", "bp", "dt", "gj", "mn")
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
# Words of the language itself, which are never changed into another word because of the words around them.
FUNCTION = frozenset((
	"a an the and or but nor so yet if then than as at by for from in into of off on onto out over to up down with "
	"without about above after before under is am are was were be been being do does did done have has had can could "
	"will would shall should may might must i me my mine you your yours he him his she her it its we us our they them "
	"their this that these those what which who whom whose when where why how not no yes all any some each every both "
	"there here just also too very more most less much many few other another such own only even still again ever "
	"never always now get got gets go goes went gone come came put let lets take took make made give gave say said see "
	"saw know knew think tell told use used want need like").split()) - {"been"}
# A pair of words is a term (system tray, typing echo, recycle bin) where it is written this often in what people ask,
# or this often and this much of the time its rarer word is written.
TERM_COUNT = 4
TERM_SOME = 2
TERM_SHARE = 0.3
# How far a real word may be from the word of a term it sounds like.
ALIKE_LIMIT = 2.6
# In prose (NVDA's help, the user's skills), a word one slip from a word the same texts write at least this many times
# as often, and at least PROSE_SLIP_LEAST times, is a slip of the texts themselves: NVDA's list of what is new writes
# "brows mode" three times and "speek" once (read in NVDA 2026.3.1's changes.md on 2026-12-01). Such a word, written
# at most PROSE_SLIP_MOST times, is no known word there, and makes no known pair.
PROSE_SLIP_RATIO = 20
PROSE_SLIP_LEAST = 20
PROSE_SLIP_MOST = 3


def _neighbours():
	place = {}
	for row, keys in enumerate(_ROWS):
		for column, key in enumerate(keys):
			place[key] = (row, column)
	near = {key: set() for key in place}
	for key, (row, column) in place.items():
		for other, (otherRow, otherColumn) in place.items():
			# A row of the keyboard is offset by about half a key from the next, so two keys are neighbours on the
			# same row next to each other, or on the next row one key to the left or right.
			if other != key and abs(row - otherRow) <= 1 and -1 <= (otherColumn - column) + (0 if row == otherRow else (0.5 if otherRow > row else -0.5)) <= 1:
				if row == otherRow and abs(otherColumn - column) != 1:
					continue
				near[key].add(other)
	return near


NEAR = _neighbours()


def _sub(typed, meant, strict=False):
	if typed == meant:
		return 0.0
	if strict:
		return 1.0
	if meant in NEAR.get(typed, ()):
		return NEAR_KEY
	if typed in _VOWELS and meant in _VOWELS:
		return VOWEL
	if any(typed in pair and meant in pair for pair in _CLASSES):
		return SAME_SOUND
	return 1.0


def cost(typed, word, strict=False):
	"""How far what was typed is from a word: the cheapest way of slips that makes the one of the other (the optimal
	string alignment distance, with the weights above). 0.0 where they are the same. strict: only two letters the wrong
	way round and a doubled letter are cheaper than any other slip, which is how sure plain code may be without Windows'
	spell checker: a key next to the right one or a vowel for a vowel as often makes another real word (spider, slider)."""
	a, b = typed.lower(), word.lower()
	n, m = len(a), len(b)
	if not n or not m:
		return float(n or m)
	row0 = [0.0] * (m + 1)
	for j in range(1, m + 1):
		row0[j] = row0[j - 1] + _missed(b, j - 1, strict)
	rows = [row0]
	for i in range(1, n + 1):
		row = [rows[i - 1][0] + _extra(a, i - 1)] + [0.0] * m
		for j in range(1, m + 1):
			best = min(rows[i - 1][j] + _extra(a, i - 1), row[j - 1] + _missed(b, j - 1, strict),
				rows[i - 1][j - 1] + _sub(a[i - 1], b[j - 1], strict))
			if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1] and a[i - 1] != a[i - 2]:
				best = min(best, rows[i - 2][j - 2] + SWAPPED)
			row[j] = best
		rows.append(row)
	return rows[n][m]


def _extra(text, at):
	"""The cost of a letter that was typed and is not in the word."""
	letter = text[at]
	if (at > 0 and text[at - 1] == letter) or (at + 1 < len(text) and text[at + 1] == letter):
		return DOUBLED
	return 1.0


def _missed(word, at, strict=False):
	"""The cost of a letter of the word that was not typed."""
	letter = word[at]
	if (at > 0 and word[at - 1] == letter) or (at + 1 < len(word) and word[at + 1] == letter):
		return DOUBLED
	return MISSED_VOWEL if letter in _VOWELS and not strict else 1.0


def sound(word):
	"""A rough key of how an English word sounds, so that words a speech model hears alike match: "tray" and "tree",
	"right" and "write", "screen" and "scream", "browse" and "brows". Plain rules, no table of words. "sh" keeps a
	sound of its own (the capital X, which no other rule makes or changes): Josh's "What's in the ship menu?" was read
	as "sub menu" on 2026-12-01, because "ship" and "sub" had one key."""
	w = re.sub(r"[^a-z]", "", str(word or "").lower())
	if not w:
		return ""
	w = re.sub(r"^(?:kn|gn|pn|wr|ps)", lambda m: m.group(0)[1], w)
	w = w.replace("ph", "f").replace("ck", "k").replace("sch", "sk").replace("tion", "sn").replace("wh", "w")
	w = re.sub(r"ch(?=[rlo]|$)", "k", w)
	w = w.replace("ch", "j").replace("sh", "X").replace("th", "t").replace("gh", "").replace("dg", "j")
	w = re.sub(r"c(?=[eiy])", "s", w)
	w = w.replace("c", "k").replace("q", "k").replace("x", "ks")
	for letters, into in (("bp", "p"), ("dt", "t"), ("gk", "k"), ("vf", "f"), ("zs", "s"), ("mn", "n")):
		w = re.sub(f"[{letters}]", into, w)
	first = "a" if w[0] in "aeiouy" else ""
	w = re.sub(r"[aeiouy]", "", w)
	w = re.sub(r"[wh](?![aeiouy])", "", w) if not first else w
	w = re.sub(r"(?<=.)[wh]", "", w)
	w = re.sub(r"(.)\1+", r"\1", w)
	return first + w


def _soundApart(first, second):
	"""How many changes one sound key is from another: 0, 1, or 2 for more."""
	if first == second:
		return 0
	if abs(len(first) - len(second)) > 1:
		return 2
	if len(first) == len(second):
		return 1 if sum(x != y for x, y in zip(first, second)) == 1 else 2
	short, long_ = sorted((first, second), key=len)
	return 1 if any(long_[:i] + long_[i + 1:] == short for i in range(len(long_))) else 2


def limitFor(word):
	letters = len(word)
	for most, limit in LIMITS:
		if letters <= most:
			return limit
	return LONG_LIMIT


def _deletes(word):
	return {word[:i] + word[i + 1:] for i in range(len(word))} | {word}


def words(text):
	"""The words of a text, in lower case, with what is joined by an apostrophe kept: "what's", "nvda's"."""
	return [w.lower() for w in _WORD.findall(str(text or ""))]


class Lexicon:
	"""Words of some texts: how often each is written, which are in what people ask (the words a mistake may be
	corrected to), which pairs and threes of words are written together, and how names are written. add() more text
	before the first look-up: the index is made then. prose: long texts written to be read (NVDA's own help, the user's
	skills), where everyday pairs of words are written often ("first time", "text mode"); a pair is a term there only
	where it is a large share of its rarer word's uses. Found inside NVDA on 2026-12-01: with NVDA's user guide as a
	source, "the first ten lines" was read as "the first time lines", and "the text meet at noon" as "text mode"."""

	def __init__(self, prose=False):
		self.prose = prose
		self._slips = None
		self.counts = Counter()
		self.asked = Counter()
		self.pairs = Counter()
		self._askedPairs = {}
		self._askedThrees = {}
		self._askedHeads = {}
		self._askedTails = {}
		self._capital = Counter()
		self._forms = {}
		self._names = set()
		self._index = None
		self._sounds = None
		self._lock = threading.RLock()

	def add(self, text, asked=False):
		"""Take in a text. asked: it is the kind of thing people ask (a job's own words, a skill, a line of words),
		so its words are words a mistake may be corrected to, and its pairs are pairs a pair may be read as."""
		text = str(text or "")
		for line in re.split(r"[\n.;:!?,()\[\]{}\"|]+", text):
			found = list(_WORD.finditer(line))
			tokens = [m.group(0) for m in found]
			lower = [t.lower() for t in tokens]
			for at, (token, word) in enumerate(zip(tokens, lower)):
				for part in self._parts(word):
					self.counts[part] += 1
					if asked:
						self.asked[part] += 1
				if token[:1].isupper() and at > 0:
					self._capital[word] += 1
					self._forms.setdefault(word, Counter())[token] += 1
			for at in range(len(lower) - 1):
				# Two words count as a pair only where nothing but spaces stands between them.
				between = line[found[at].end():found[at + 1].start()]
				if between.strip(" +-/"):
					continue
				pair = (lower[at], lower[at + 1])
				self.pairs[pair] += 1
				if asked:
					self._askedPairs.setdefault(pair[0], Counter())[pair[1]] += 1
					self._askedPairs.setdefault("\0" + pair[1], Counter())[pair[0]] += 1
					if at + 2 < len(lower):
						three = (lower[at], lower[at + 1], lower[at + 2])
						self._askedThrees.setdefault((three[0], three[2]), Counter())[three[1]] += 1
						self._askedHeads.setdefault((three[1], three[2]), Counter())[three[0]] += 1
						self._askedTails.setdefault((three[0], three[1]), Counter())[three[2]] += 1
		self._index = None
		self._sounds = None
		self._slips = None

	@staticmethod
	def _parts(word):
		base = word.split("'")[0]
		return (word, base) if base != word else (word,)

	def addNames(self, names):
		"""Names written as they are written (a program, a control, a voice): known, and words a mistake may be
		corrected to."""
		for name in names or ():
			name = " ".join(str(name or "").split())
			if not name:
				continue
			self.add(name, asked=True)
			tokens = _WORD.findall(name)
			if len(tokens) == 1 and (tokens[0][:1].isupper() or tokens[0].isupper()):
				self._names.add(tokens[0].lower())
			for token in tokens:
				if token[:1].isupper() or token.isupper():
					self._capital[token.lower()] += 2
					self._forms.setdefault(token.lower(), Counter())[token] += 4

	def known(self, word):
		return word in self.counts and not self.ownSlip(word)

	def pairKnown(self, first, second):
		return bool(self.pairs.get((first, second), 0)) and not (self.ownSlip(first) or self.ownSlip(second))

	def ownSlip(self, word):
		"""For prose: whether a word is a slip of the texts themselves (PROSE_SLIP_RATIO). Always False for other texts."""
		if not self.prose:
			return False
		if self._slips is None:
			self._findSlips()
		return word in self._slips

	def _findSlips(self):
		with self._lock:
			if self._slips is not None:
				return
			frequent = {word: count for word, count in self.counts.items() if count >= PROSE_SLIP_LEAST and len(word) >= MIN_LETTERS}
			index = {}
			for word in frequent:
				for key in _deletes(word):
					index.setdefault(key, []).append(word)
			slips = set()
			for word, count in self.counts.items():
				if len(word) < MIN_LETTERS or "'" in word or count > PROSE_SLIP_MOST:
					continue
				others = set()
				for key in _deletes(word):
					others.update(index.get(key, ()))
				for other in others:
					if other != word and frequent[other] >= count * PROSE_SLIP_RATIO and not variant(word, other) and cost(word, other) <= VOWEL:
						slips.add(word)
						break
			self._slips = slips

	def isName(self, word):
		"""Whether a word is mostly written with a capital in the middle of a sentence."""
		if word in self._names:
			return True
		count = self.counts.get(word, 0)
		return count > 0 and self._capital.get(word, 0) * 2 >= count

	def form(self, word):
		"""How a name is written ("NVDA", "VisionClaw"), or the word itself."""
		forms = self._forms.get(word)
		return forms.most_common(1)[0][0] if forms and self.isName(word) else word

	def target(self, word):
		"""Whether a mistake may be corrected to this word: it is in what people ask, or it is written often."""
		return (self.asked.get(word, 0) > 0 or self.counts.get(word, 0) >= 3) and not self.ownSlip(word)

	def _build(self):
		with self._lock:
			if self._index is not None:
				return
			index, sounds = {}, {}
			for word in self.counts:
				if len(word) < 2 or "'" in word or not self.target(word):
					continue
				for key in _deletes(word):
					index.setdefault(key, []).append(word)
				key = sound(word)
				if len(key) >= 2:
					sounds.setdefault(key, []).append(word)
			self._sounds = sounds
			self._index = index

	def near(self, typed):
		"""The words a mistake may be corrected to that are one slip or a sound away from what was typed."""
		if self._index is None:
			self._build()
		found = set()
		for key in _deletes(typed):
			found.update(self._index.get(key, ()))
		key = sound(typed)
		if len(key) >= 2:
			found.update(self._sounds.get(key, ()))
		found.discard(typed)
		return found

	def askedAfter(self, first):
		return self._askedPairs.get(first, {})

	def askedBefore(self, second):
		return self._askedPairs.get("\0" + second, {})

	def isTerm(self, first, second):
		"""Whether two words in a row are a term of what people ask (system tray, typing echo)."""
		count = self._askedPairs.get(first, {}).get(second, 0)
		if not count or first in FUNCTION or second in FUNCTION:
			return False
		if count >= TERM_COUNT and not self.prose:
			return True
		rarer = min(self.counts.get(first, 0), self.counts.get(second, 0)) or 1
		return count >= TERM_SOME and count / rarer >= TERM_SHARE

	def askedBetween(self, first, third):
		return self._askedThrees.get((first, third), {})

	def askedHead(self, second, third):
		return self._askedHeads.get((second, third), {})

	def askedTail(self, first, second):
		return self._askedTails.get((first, second), {})


class Words:
	"""Several lexicons looked up as one (VisionClaw's own, what the add-on added, where the user is now), and Windows'
	own judgement of which of the words of one request are real words (oracle: a list of words in, the set of those
	spelled right out; or None)."""

	def __init__(self, layers, oracle=None):
		self.layers = [layer for layer in layers if layer is not None]
		self.oracle = oracle
		self._real = set()
		# Whether Windows' spell checker said which words of this request are real words.
		self.vouched = False

	def ask(self, candidates):
		"""Ask the oracle once about the words of a request that no lexicon knows. Never a fault: without an answer,
		only the lexicons count."""
		unknown = sorted({w for w in candidates if not any(layer.known(w) for layer in self.layers)})
		if self.oracle is None:
			return
		if not unknown:
			self.vouched = True
			return
		try:
			self._real |= {str(w).lower() for w in (self.oracle(unknown) or ())}
			self.vouched = not getattr(getattr(self.oracle, "__self__", None), "broken", "")
		except Exception as e:
			debuglog.error("spelling", "Windows' spell checker could not be asked; only VisionClaw's own words count", e)

	def known(self, word):
		return word in self._real or any(layer.known(word) for layer in self.layers)

	def count(self, word):
		return sum(layer.counts.get(word, 0) for layer in self.layers)

	def asked(self, word):
		return sum(layer.asked.get(word, 0) for layer in self.layers)

	def target(self, word):
		return any(layer.target(word) for layer in self.layers)

	def isName(self, word):
		return any(layer.isName(word) for layer in self.layers)

	def form(self, word):
		for layer in self.layers:
			if layer.isName(word):
				return layer.form(word)
		return word

	def near(self, typed):
		found = set()
		for layer in self.layers:
			found |= layer.near(typed)
		return found

	def pairKnown(self, first, second):
		return any(layer.pairKnown(first, second) for layer in self.layers)

	def isTerm(self, first, second):
		return any(layer.isTerm(first, second) for layer in self.layers)

	def after(self, first):
		merged = Counter()
		for layer in self.layers:
			merged.update(layer.askedAfter(first))
		return merged

	def before(self, second):
		merged = Counter()
		for layer in self.layers:
			merged.update(layer.askedBefore(second))
		return merged

	def between(self, first, third):
		merged = Counter()
		for layer in self.layers:
			merged.update(layer.askedBetween(first, third))
		return merged

	def head(self, second, third):
		merged = Counter()
		for layer in self.layers:
			merged.update(layer.askedHead(second, third))
		return merged

	def tail(self, first, second):
		merged = Counter()
		for layer in self.layers:
			merged.update(layer.askedTail(first, second))
		return merged


class Doubt:
	"""A word plain code could not settle: what was typed, where it stands in the text, and the words it may be, the
	likeliest first."""

	def __init__(self, typed, start, end, choices):
		self.typed, self.start, self.end, self.choices = typed, start, end, list(choices)

	def __repr__(self):
		return f"Doubt({self.typed!r} -> {self.choices!r})"


class Fixed:
	"""What correct made of a text: the text, the changes as (what was typed, what it was read as, how), and the
	doubts left for a model or for nobody."""

	def __init__(self, text, changes, doubts):
		self.text, self.changes, self.doubts = text, changes, doubts


def _cased(typed, word, words):
	"""A word written the way the user wrote what it replaces: all small, a capital first, or as a name is written."""
	if typed.isupper() and len(typed) > 1:
		return words.form(word) if words.isName(word) else word.upper()
	if typed[:1].isupper():
		form = words.form(word)
		return form if form != word else word[:1].upper() + word[1:]
	return word


def _score(typed, word, words):
	slip = cost(typed, word)
	if sound(typed) == sound(word) and len(sound(word)) >= 2:
		slip = max(0.25, slip - SOUND_BONUS)
	return slip, slip - FREQUENT * math.log1p(words.count(word)) - (ASKED_BONUS if words.asked(word) else 0.0)


def candidates(typed, words, names=False):
	"""The words a word that is no real word may be, as (word, slip, score), the likeliest first. names: only words
	that are names (a capitalised word in the middle of a sentence)."""
	limit = limitFor(typed)
	found = []
	for word in words.near(typed):
		if len(word) < 2 or (names and not words.isName(word)):
			continue
		if len(typed) == 3 and len(word) == 3 and sum(x != y for x, y in zip(typed, word)) == 1:
			continue
		slip, score = _score(typed, word, words)
		if cost(typed, word) > (limit if words.asked(word) else min(limit, PLAIN_LIMIT)):
			continue
		found.append((word, slip, score))
	return sorted(found, key=lambda item: (item[2], item[1], item[0]))


def _startOfSentence(text, at):
	before = text[:at].rstrip()
	return not before or before[-1] in ".!?:;\"(⟧"


def _split(typed, words):
	"""A word run together, as two known words, at least one of them in what people ask: "turnoff", "recyclebin"."""
	best = None
	for at in range(2, len(typed) - 1):
		first, second = typed[:at], typed[at:]
		if len(second) < 2 or not (words.known(first) and words.known(second)):
			continue
		if not (words.asked(first) or words.asked(second)):
			continue
		# Two words that nobody writes side by side are no word run together: "dropbox" is a name, not "drop box".
		if not words.after(first).get(second, 0):
			continue
		weight = words.count(first) + words.count(second)
		if best is None or weight > best[0]:
			best = (weight, f"{first} {second}")
	return best[1] if best else None


_VARIANTS = (("isation", "ization"), ("ise", "ize"), ("ised", "ized"), ("ises", "izes"), ("ising", "izing"),
	("yse", "yze"), ("our", "or"), ("ours", "ors"), ("lled", "led"), ("lling", "ling"))


def looksReal(word, words):
	"""Whether a word no lexicon has is still a real word: a regular form of a word that is known (computers, reopen,
	colour, summarise), so that it is never changed. Plain rules; a form that drops a letter the regular form keeps
	("useing") is no regular form."""
	if words.known(word):
		return True
	for prefix in ("re", "un", "pre", "dis", "non", "mis", "over", "under", "sub", "auto"):
		if word.startswith(prefix) and len(word) - len(prefix) >= 3 and words.known(word[len(prefix):]):
			return True
	for ending, add in (("ies", "y"), ("es", ""), ("s", ""), ("ied", "y"), ("ed", ""), ("ed", "e"), ("ing", ""),
			("ing", "e"), ("ers", ""), ("er", ""), ("er", "e"), ("ly", ""), ("ily", "y"), ("ness", ""), ("ment", ""),
			("able", ""), ("ful", "")):
		if not word.endswith(ending) or len(word) - len(ending) < 3:
			continue
		stem = word[:-len(ending)] + add
		if ending in ("ing", "ed", "er", "ers") and not add and stem.endswith("e") and not stem.endswith(("ee", "ye", "oe")):
			continue
		if words.known(stem):
			return True
		if ending in ("ing", "ed", "er") and not add and len(stem) >= 4 and stem[-1] == stem[-2] and words.known(stem[:-1]):
			return True
	if len(word) >= 4:
		forms = [word + "s", word + "es", word + "ed", word + "d", word + "ing", word + "er", word + "ers"]
		if word.endswith("e"):
			forms.append(word[:-1] + "ing")
		if word.endswith("y"):
			forms += [word[:-1] + "ies", word[:-1] + "ied"]
		if any(words.known(form) for form in forms):
			return True
	for british, american in _VARIANTS:
		at = word.rfind(british)
		if at > 0 and words.known(word[:at] + american + word[at + len(british):]):
			return True
	return False


def correct(text, words, protect=None):
	"""Read a text's mistakes as the words that were meant. text: what the grammar left to change (what is never
	changed stands as marks of its own, which hold no letters). words: Words. protect: a pattern whose matches are
	not changed. Returns Fixed. Never raises: a fault leaves the text as it was."""
	try:
		return _Pass(text, words, protect).run()
	except Exception as e:
		debuglog.error("spelling", f"The mistakes of {text!r} could not be read", e)
		return Fixed(text, [], [])


class _Pass:
	"""One reading of one text, in the order the passes are made."""

	def __init__(self, text, words, protect):
		self.text, self.words = text, words
		shielded = [(m.start(), m.end()) for m in protect.finditer(text)] if protect is not None else []
		self.tokens = [m for m in _WORD.finditer(text) if not any(s <= m.start() < e for s, e in shielded)]
		self.shielded = shielded
		self.current = [m.group(0).lower() for m in self.tokens]
		self.edits, self.used, self.doubts = [], set(), []

	def take(self, start, end, new, typed, how, members):
		self.edits.append((start, end, new, typed, new, how))
		self.used.update(members)
		if len(members) == 1 and " " not in new:
			self.current[members[0]] = new.lower()

	def run(self):
		words = self.words
		words.ask([word.split("'")[0] for word in self.current])
		self._letters()
		self._joins()
		self._unknown()
		self._real()
		if not self.edits:
			return Fixed(self.text, [], self.doubts)
		self.edits.sort(key=lambda edit: edit[0])
		out, at, changes = [], 0, []
		for start, end, new, typed, meant, how in self.edits:
			if start < at:
				continue
			out.append(self.text[at:start])
			out.append(new)
			at = end
			changes.append((typed, meant, how))
		out.append(self.text[at:])
		return Fixed("".join(out), changes, self.doubts)

	def _adjacent(self, at):
		"""Whether token at and the one after it stand next to each other with only a space between."""
		return self.text[self.tokens[at].end():self.tokens[at + 1].start()] == " "

	def _letters(self):
		"""Letters spelled out: "N V D A", "N.V.D.A.". All must be single letters, and what they make a known word."""
		for found in re.finditer(r"(?<![A-Za-z'])((?:[A-Za-z][. ]\s*){1,7}[A-Za-z])\.?(?![A-Za-z'])", self.text):
			letters = re.sub(r"[^A-Za-z]", "", found.group(1))
			if len(letters) < 3 or any(s <= found.start() < e for s, e in self.shielded):
				continue
			joined = letters.lower()
			if not self.words.known(joined) or not self.words.asked(joined):
				continue
			members = [i for i, m in enumerate(self.tokens) if found.start() <= m.start() < found.end(1)]
			if len(members) != len(letters) or any(i in self.used for i in members):
				continue
			new = self.words.form(joined) if self.words.isName(joined) else letters
			self.take(found.start(), found.end(1), new, found.group(1), LETTERS, members)

	def _joins(self):
		"""Pieces of one word: "note pad", "re cycle"; and, at the end of what is said, two short words a speech model
		heard where one was said ("but in" for button)."""
		words, tokens = self.words, self.tokens
		for at in range(len(tokens) - 1):
			if at in self.used or at + 1 in self.used or not self._adjacent(at):
				continue
			first, second = tokens[at], tokens[at + 1]
			a, b = self.current[at], self.current[at + 1]
			if "'" in a or "'" in b:
				continue
			joined = a + b
			if len(joined) < 5:
				continue
			rest = self.text[second.end():]
			ends = not rest.strip() or rest.lstrip()[:1] in ".,;!?"
			target, how = None, JOINED
			piecesReal = looksReal(a, words) and looksReal(b, words)
			before = self.current[at - 1] if at > 0 and self._adjacent(at - 1) else None
			if (words.known(joined) and words.asked(joined) and not words.pairKnown(a, b)
					and a not in FUNCTION and b not in FUNCTION
					and (not piecesReal or min(len(a), len(b)) <= 2 or words.isName(joined))):
				target = joined
			elif ends and before and len(a) <= 4 and len(b) <= 4 and not words.pairKnown(a, b):
				heard = [w for w in words.near(joined) if words.asked(w) and len(w) >= 5 and sound(w) == sound(joined)
					and cost(joined, w) <= limitFor(w) and words.after(before).get(w)]
				if len(heard) == 1:
					target, how = heard[0], SOUND
			if target:
				typed = f"{first.group(0)} {second.group(0)}"
				new = _cased(first.group(0), target, words)
				self.take(first.start(), second.end(), new, typed, how, (at, at + 1))

	def _anchors(self, at, real):
		"""The words a word may be, by the known pairs and threes its neighbours stand in: Counter of word -> how often.
		A neighbour that is a short word of the language, or is no real word itself, is no anchor. For a real word,
		nothing where it makes a known pair with a neighbour already."""
		words, tokens, current = self.words, self.tokens, self.current
		left = current[at - 1] if at > 0 and self._adjacent(at - 1) else None
		right = current[at + 1] if at + 1 < len(tokens) and self._adjacent(at) else None
		said = current[at]
		if real and ((left and words.pairKnown(left, said)) or (right and words.pairKnown(said, right))):
			return Counter()
		good = lambda word: word and word not in FUNCTION and looksReal(word.split("'")[0], words)
		found = Counter()
		if good(left):
			found.update(words.after(left))
		if good(right):
			found.update(words.before(right))
		# A word that is no real word may take its place from a three of short words too ("up a bet").
		good3 = (lambda word: bool(word)) if not real else good
		def three(offered, first, second):
			if not (good(first) or good(second)) and len(offered) > SHORT_THREES:
				return
			for word, count in offered.items():
				found[word] += 2 * count

		if left and right and (good3(left) or good3(right)):
			three(words.between(left, right), left, right)
		before = current[at - 2] if at > 1 and left and self._adjacent(at - 2) else None
		if before and (good3(before) or good3(left)) and not (real and words.pairKnown(before, left) and words.pairKnown(left, said)):
			three(words.tail(before, left), before, left)
		after = current[at + 2] if right and at + 2 < len(tokens) and self._adjacent(at + 1) else None
		if after and (good3(right) or good3(after)):
			three(words.head(right, after), right, after)
		return found

	def _unknown(self):
		"""Words that are no real word: a known pair with a neighbour first, then the word alone; where two are as close
		and no neighbour settles it, a doubt."""
		words, tokens = self.words, self.tokens
		for at, found in enumerate(tokens):
			if at in self.used:
				continue
			token = found.group(0)
			typed = token.lower()
			base, _sep, tail = typed.partition("'")
			if len(base) < MIN_LETTERS or looksReal(base, words) or words.known(typed) or any(ch.isdigit() for ch in base):
				continue
			capital = token[:1].isupper() and not _startOfSentence(self.text, found.start())
			names = capital or (token.isupper() and len(token) > 1)
			ending = ("'" + tail) if tail else ""
			if not names:
				paired = _pairWord(base, self._anchors(at, real=False), words, real=False)
				if paired:
					self.take(found.start(), found.end(), _cased(token, paired, words) + ending, token, PAIR, (at,))
					continue
			choices = candidates(base, words, names=names)
			if not choices:
				split = None if names else _split(base, words)
				if split:
					self.take(found.start(), found.end(), _cased(token, split, words) + ending, token, SPLIT, (at,))
				continue
			best = choices[0]
			rivals = [choice for choice in choices[1:] if choice[2] - best[2] < MARGIN]
			if rivals:
				near = self._anchors(at, real=False)
				settled = [choice for choice in [best] + rivals if near.get(choice[0])]
				if len(settled) != 1:
					if len(self.doubts) < MAX_DOUBTS:
						options = [best[0]] + [choice[0] for choice in rivals][:MAX_CHOICES - 1]
						self.doubts.append(Doubt(token, found.start(), found.end(), [_cased(token, w, words) + ending for w in options]))
					continue
				best = settled[0]
			# Without Windows' spell checker a name is no surer than any other word: "the screenshot Dave posted" was read
			# as "Wave", a name of NVDA's user guide (2026-12-01).
			elif not words.vouched and cost(base, best[0], strict=True) > UNVOUCHED:
				if len(self.doubts) < MAX_DOUBTS:
					self.doubts.append(Doubt(token, found.start(), found.end(), [_cased(token, best[0], words) + ending]))
				continue
			how = SOUND if sound(base) == sound(best[0]) and best[1] > NEAR_KEY else TYPO
			self.take(found.start(), found.end(), _cased(token, best[0], words) + ending, token, how, (at,))

	def _terms(self, at):
		"""For a real word: the words that make a term with a neighbour, where the word itself makes no known pair with
		either neighbour. Counter of word -> how often."""
		words, current = self.words, self.current
		left = current[at - 1] if at > 0 and self._adjacent(at - 1) else None
		right = current[at + 1] if at + 1 < len(self.tokens) and self._adjacent(at) else None
		said = current[at]
		if (left and words.pairKnown(left, said)) or (right and words.pairKnown(said, right)):
			return Counter()
		found = Counter()
		if left and left not in FUNCTION:
			found.update({word: count for word, count in words.after(left).items() if words.isTerm(left, word)})
		if right and right not in FUNCTION:
			found.update({word: count for word, count in words.before(right).items() if words.isTerm(word, right)})
		return found

	def _real(self):
		"""Real words that make no pair VisionClaw knows with a neighbour, where the word of a pair it does know sounds
		the same or is one key away: "system tree", "write click", "recycle been". A short word of the language is never
		changed this way, and a name written with a capital in the middle of a sentence neither."""
		words, tokens = self.words, self.tokens
		for at, found in enumerate(tokens):
			if at in self.used:
				continue
			token = found.group(0)
			said = self.current[at].split("'")[0]
			if len(said) < MIN_LETTERS or said in FUNCTION or any(ch.isdigit() for ch in said):
				continue
			if token[:1].isupper() and not _startOfSentence(self.text, found.start()):
				continue
			paired = _pairWord(said, self._terms(at), words, real=True)
			if paired:
				tail = token.partition("'")[2]
				self.take(found.start(), found.end(), _cased(token, paired, words) + (("'" + tail) if tail else ""), token, PAIR, (at,))


def variant(first, second):
	"""Whether two words are one word spelled two ways: British and American spelling."""
	if first == second:
		return True
	for british, american in _VARIANTS:
		for one, other in ((first, second), (second, first)):
			at = one.rfind(british)
			if at > 0 and one[:at] + american + one[at + len(british):] == other:
				return True
	return False


def _pairWord(said, choose, words, real):
	"""The word of a known pair or three that a word is a slip or a sound away from, or None. said: the word as it
	stands; choose: the words that make a known pair or three with its neighbours, by how often; real: whether said is
	itself a real word, which then must sound the same as what it is read as, or be one key from it."""
	if not choose:
		return None
	heard = sound(said)
	found = []
	for word, count in choose.items():
		# A pair written once says little: it may be a chance of the text.
		if count < PAIR_LEAST:
			continue
		if word == said or word in FUNCTION or len(word) < 2 or "'" in word or variant(said, word):
			continue
		key = sound(word)
		slip = cost(said, word)
		alike = heard == key and len(key) >= 2
		if real:
			fits = (alike and slip <= ALIKE_LIMIT) or slip <= NEAR_KEY
		else:
			fits = alike or slip <= limitFor(said)
		if fits:
			found.append((slip - (SOUND_BONUS if alike else 0.0) - FREQUENT * math.log1p(count), word))
	if not found:
		return None
	found.sort()
	if len(found) > 1 and found[1][0] - found[0][0] < MARGIN:
		return None
	return found[0][1]


# --- VisionClaw's own words ---

_BUILT = [None]
_BUILT_LOCK = threading.Lock()


def _read(path):
	try:
		with open(path, encoding="utf-8") as f:
			return f.read()
	except (OSError, UnicodeDecodeError):
		return ""


def _filesIn(folder, name=None, ending=".md"):
	found = []
	for root, _dirs, files in os.walk(folder):
		for file in files:
			if (name and file == name) or (not name and file.endswith(ending)):
				found.append(os.path.join(root, file))
	return sorted(found)


# Everyday words people talk with and that VisionClaw's own text has no use for: real words, never what a mistake is read as. Without
# Windows' spell checker "how far is the moon" was read as another word (2026-12-22).
TALKED = (
	"moon sun star stars sky planet earth sea ocean river lake mountain forest tree trees flower flowers garden grass rain snow wind storm summer winter spring autumn tired sleepy happy sad angry bored lonely "
	"nervous proud scared worried sick ill well hungry thirsty love hate feel feeling feelings friend friends mother father mom dad mum sister brother son daughter wife husband baby child children kid kids aunt uncle "
	"nephew niece cousin grandma grandpa neighbor neighbour boss teacher doctor nurse landlord dog cat cats kitten puppy goat horse cow pig sheep bird fish mouse rabbit lion tiger bear food cook cooking bake dinner "
	"lunch breakfast supper chicken rice bread cheese milk egg eggs butter sugar salt soup cake cookies pizza pasta coffee tea water juice apple banana orange lemon potato tomato onion garlic kitchen bedroom bathroom "
	"house home school work job office shop store church hospital city town country world war peace king queen president history science math maths poem poems poetry limerick haiku riddle joke jokes story stories tale song songs lyrics "
	"guitar piano violin drum band singer actor movie movies film films football soccer baseball basketball tennis chess hangman dice quiz trivia birthday christmas easter holiday vacation wedding funeral party gift present "
	"money rent bill bills bank tax taxes price cheap expensive car bus train plane bike road street bridge walk run swim dance sing laugh cry smile dream dreams sleep wake born died invented invention inventor "
	"telephone calculator stopwatch timer converter tracker planner cleanup commit commits branch repository compile compiler terminal seven eight nine ten hundred thousand million prime sum product minus plus cutoff").split()


def builtIn():
	"""The words of VisionClaw's own text, made once: what people ask (the lines of words, the jobs' own words, the
	concepts, the skills, the chains, the notes, the lenses, the table of programs) and what is only read (the
	guides that come with it and the abilities, whose words count as real words but are no words a mistake is
	corrected to)."""
	if _BUILT[0] is not None:
		return _BUILT[0]
	with _BUILT_LOCK:
		if _BUILT[0] is not None:
			return _BUILT[0]
		lexicon = Lexicon()
		for path in [os.path.join(HERE, "understanding.md"), os.path.join(HERE, "lenses.md"), os.path.join(HERE, "apptypes.md")]:
			lexicon.add(_read(path), asked=True)
		for path in _filesIn(os.path.join(HERE, "skills"), "SKILL.md") + _filesIn(os.path.join(HERE, "chains"), "CHAIN.md"):
			lexicon.add(_read(path), asked=True)
		for path in _filesIn(os.path.join(HERE, "knowledge")) + (_filesIn(os.path.join(HERE, "..", "onlinux", "knowledge")) if host.LINUX else []):
			lexicon.add(_read(path), asked=True)
		for path in _filesIn(os.path.join(HERE, "shipped")) + _filesIn(os.path.join(HERE, "abilities"), "ABILITY.md"):
			lexicon.add(_read(path), asked=False)
		lexicon.add("\n".join(TALKED * 5), asked=False)
		try:
			from . import concepts, planner
			for name, (said, wants, _tools) in planner.RECIPES.items():
				lexicon.add(f"{said}\n{wants}", asked=True)
			for _name, phrases in concepts.GROUPS:
				lexicon.add("\n".join(phrases), asked=True)
			from . import psalike, toolpacks
			lexicon.add(str(psalike.FAMILIES), asked=False)
			lexicon.add(str(toolpacks.COMMANDS), asked=False)
		except Exception as e:
			debuglog.error("spelling", "The jobs' own words could not be read for the words VisionClaw knows", e)
		lexicon.add(EVERYDAY, asked=True)
		lexicon.addNames(NAMES)
		_BUILT[0] = lexicon
		return lexicon


# Everyday requests to a screen reader that VisionClaw's own text does not happen to hold whole, so that their words and
# pairs are known. Taken on 2026-11-25 from tests/eval/known.json, the requests VisionClaw handled rightly, and from the
# development set tests/eval/typos.json; never from a held-out set.
EVERYDAY = (
	"what time is it\nwhat is the date today\nwhat is on my screen\nhow much battery is left\nturn off the typing echo\n"
	"read the window title\nhow do I read the status bar of this window\nright-click the volume icon\ndouble click\n"
	"open the start menu\nempty the recycle bin\nis my recycle bin full\nwhat version of nvda do i have\n"
	"check for a new version of VisionClaw\ndescribe this picture\nlook at my screen\nundo that\nwhat did you change\n"
	"shut down the computer\nrestart my computer\nlock my computer\nminimize all windows\nclose this window\n"
	"how much disk space do I have left\nwhat are the headings on this page\nsummarize this page\n"
	"why won't this form submit\nspeak words as I type\nswitch my speech synthesizer\nwhich braille display do I have\n"
	"what control am I on right now\nread my notifications\nwhat is in my system tray\nset punctuation to all\n"
	"stop announcing capital letters\nturn the volume up a bit\nscroll down a page\nmake NVDA speak a little faster\n")
# Names written as they are written. From the same requests and VisionClaw's own help.
NAMES = ("NVDA", "VisionClaw", "Notepad", "Windows", "Firefox", "Chrome", "Steam", "Space Trader", "Recycle Bin",
	"eSpeak", "OneCore")


def triggers(text, words, wanted, protect=None):
	"""Only the words typed wrongly that are read as one of wanted: the words that decide what of a request is kept as
	the user said it (claw/understand.py, TRIGGERS), read before anything else. Returns Fixed, without doubts."""
	try:
		shielded = [(m.start(), m.end()) for m in protect.finditer(text)] if protect is not None else []
		found = [m for m in _WORD.finditer(text) if not any(s <= m.start() < e for s, e in shielded)]
		# Windows is asked first, so that a real word (tape) is never read as one of these (type).
		words.ask([m.group(0).lower() for m in found])
		edits = []
		for found in found:
			token = found.group(0)
			typed = token.lower()
			if len(typed) < MIN_LETTERS or "'" in typed or looksReal(typed, words):
				continue
			choices = candidates(typed, words)
			if not choices or choices[0][0] not in wanted:
				continue
			if len(choices) > 1 and choices[1][2] - choices[0][2] < MARGIN:
				continue
			if not words.vouched and cost(typed, choices[0][0], strict=True) > UNVOUCHED:
				continue
			edits.append((found.start(), found.end(), token, _cased(token, choices[0][0], words)))
		if not edits:
			return Fixed(text, [], [])
		out, at = [], 0
		for start, end, _typed, new in edits:
			out.append(text[at:start])
			out.append(new)
			at = end
		out.append(text[at:])
		return Fixed("".join(out), [(typed, new, TYPO) for _s, _e, typed, new in edits], [])
	except Exception as e:
		debuglog.error("spelling", f"The words of {text!r} that decide what is kept could not be read", e)
		return Fixed(text, [], [])


# --- A doubt put to a model ---

# The one small question a model is asked where plain code could not tell which word was meant. No example; the choices
# are words plain code found, and the last is always the word as it was written, so that a model is never made to
# change a real word. A model that is one of the very smallest is not asked (the orchestrator).
DOUBT_SYSTEM = (
	"A blind person typed or spoke a request to their screen reader assistant, maybe in a hurry, and a speech model may "
	"have written down a word wrongly. One word of the request may be a mistake. Choose the word they most likely meant, "
	"by what the whole request asks. Choose the word as it was written where it is right as it stands.")
DOUBT_TOKENS = 20


def doubtQuestion(request, doubt):
	"""The question and its form for one doubt: (user message, schema, the words by number). The last number is the
	word as it was written."""
	choices = [choice for choice in doubt.choices if choice.lower() != doubt.typed.lower()][:MAX_CHOICES]
	offered = choices + [doubt.typed]
	numbered = "\n".join(f"{number}. {word}" for number, word in enumerate(choices, 1))
	numbered += f"\n{len(offered)}. {doubt.typed}, as it was written"
	user = (
		f"The request: \"{request}\"\nThe word that may be a mistake: \"{doubt.typed}\".\nWhich word did they mean?\n"
		f"{numbered}\nGive its number.")
	schema = {
		"type": "object",
		"properties": {"meant": {"type": "integer", "enum": list(range(1, len(offered) + 1))}},
		"required": ["meant"],
	}
	return user, schema, offered


def settleDoubt(llm, role, system, request, doubt):
	"""The word a model chose for a doubt, or None where it chose the word as it was written or could not be asked.
	Plain code takes only a number it offered. A stop of the request is passed on."""
	user, schema, offered = doubtQuestion(request, doubt)
	if len(offered) < 2:
		return None
	try:
		chosen = int(llm.json(role, system, user, schema, maxTokens=DOUBT_TOKENS).get("meant") or 0)
	except Exception as e:
		if type(e).__name__ == "Cancelled":
			raise
		debuglog.log("spelling", f"No model settled {doubt.typed!r} ({type(e).__name__}); it stays as it was written.")
		return None
	if not 1 <= chosen <= len(offered):
		return None
	word = offered[chosen - 1]
	return None if word.lower() == doubt.typed.lower() else word
