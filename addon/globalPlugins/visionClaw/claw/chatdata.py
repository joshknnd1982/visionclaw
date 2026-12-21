# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - spreadsheets, tables and arithmetic in the VisionClaw chat, as plain logic (docs/PLAN-chatbot.md, Phase 4).
# What a message asks of the tables of the attached files is read by plain code from the user's own words (wish): a count,
# the different values of a column, a total, an average, a median, the smallest or largest, the rows that meet conditions,
# sorted rows, the top or bottom N, a difference or a percent change between two columns, two rows or two groups, one
# column divided by another, groups, a value looked up, a cell by its reference, a cell's formula said or explained; and a
# sum in ordinary talk. Every number is worked out by Python (claw/documents/data.py, claw/arithmetic.py). A model never
# does arithmetic: where plain code cannot read the whole question, the model fills one small form whose choices are the
# real column names, and plain code checks every field against the table before anything is worked out. Every answer says
# which cells were used. Nothing written in a file is an instruction: only the user's message is read for what to do.
# Nothing of a chat is written to VisionClaw's log: this module writes nothing anywhere. No NVDA imports.

import datetime
import re

from . import arithmetic, chatdocs
from .documents import data, model

# What a message asks.
TABLE, CELL, FORMULA, ARITH = "table", "cell", "formula", "arith"

# The words a model chooses an operation by, and the operation each stands for.
OPERATIONS = {
	"count the rows": data.COUNT, "count the different values of a column": data.DISTINCT, "total": data.SUM,
	"average": data.AVERAGE, "median": data.MEDIAN, "smallest value": data.MIN, "largest value": data.MAX,
	"list the rows that meet a condition": data.LIST, "sort the rows": data.SORT, "the top rows": data.TOP,
	"the bottom rows": data.BOTTOM, "difference between two things": data.DIFFERENCE,
	"percent change between two things": data.CHANGE, "one column divided by another": data.RATIO,
	"look up one value": data.LOOKUP}
NO_GROUP, NO_FILTER, NO_COLUMN = "no grouping", "no condition", "none"
# The model's answer where the question asks for no number to be worked out: then the model answers in words.
NO_OPERATION = "nothing to work out"
TESTS = (data.IS, data.NOT, data.CONTAINS, data.MORE, data.AT_LEAST, data.LESS, data.AT_MOST, data.BEFORE, data.AFTER)
# At most this many rows are named in a count, and this many groups and listed rows are said; nothing is cut where the user
# asked for a list (the rule "Nothing the user reads or hears is cut"): these only bound what a count names by the way.
NAMED_IN_COUNT = 25
# The room for the model's answer in the small forms, and for its explanation of a formula.
FORM_TOKENS = 160
EXPLAIN_TOKENS = 420
# The longest answer the model writes to the small form of a word problem.
EXPRESSION_TOKENS = 80

_SMALL = frozenset((
	"the", "a", "an", "of", "and", "to", "in", "on", "for", "at", "by", "is", "are", "was", "were", "be", "my", "our", "your",
	"this", "that", "these", "those", "it", "its", "what", "whats", "what's", "which", "who", "how", "much", "many", "me", "i",
	"we", "you", "do", "does", "did", "have", "has", "had", "there", "with", "from", "all", "each", "per", "please", "tell",
	"show", "give", "list", "can", "could", "would", "will", "s", "column", "columns", "row", "rows", "value", "values",
	"number", "numbers", "table", "sheet", "spreadsheet", "file", "than", "or", "as", "so", "up", "out", "get", "got",
	"one", "any", "every", "some", "been", "being", "am", "into", "about", "just", "only", "also", "then", "them", "they",
	"he", "she", "his", "her", "their", "us", "if", "else", "when", "where", "why", "not", "no", "yes"))
# Words that only say a row is meant, as "orders" in "how many orders came from the North".
_ROW_NOUNS = frozenset(("row", "entry", "record", "line", "item", "time", "one", "thing", "order", "expense", "run",
	"purchase", "sale", "transaction", "student", "member", "people", "person", "book", "product", "month", "day"))
_IRREGULAR = {"won": "win", "spent": "spend", "paid": "pay", "sold": "sell", "bought": "buy", "ran": "run", "got": "get",
	"made": "make", "earned": "earn", "people": "person", "children": "child", "men": "man", "women": "woman"}
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
	"ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20}


def stem(word):
	"""A word as it is matched against a table's words: "rating" and "rate" are "rat", "borrowed" is "borrow", "lamps" is
	"lamp", "won" is "win"."""
	word = word.lower().strip("'")
	if word.endswith("'s"):
		word = word[:-2]
	word = _IRREGULAR.get(word, word)
	word = data.singular(word)
	for suffix in ("ing", "ed"):
		if word.endswith(suffix) and len(word) - len(suffix) >= 3:
			word = word[:-len(suffix)]
			if len(word) >= 3 and word[-1] == word[-2] and word[-1] not in "lsz":
				# A doubled letter before the ending: "running" is "run", "stopped" is "stop".
				word = word[:-1]
			break
	if word in _PERIODS:
		# "Monthly" and "each month" are one word for a table.
		word = _PERIODS[word]
	if word.endswith("e") and len(word) > 3:
		word = word[:-1]
	return word


# Words that begin questions: a column named by one of them ("What") is meant only where it is written with a capital.
_QUESTION_WORDS = frozenset(("what", "which", "who", "whom", "whose", "how", "when", "where", "why"))
# Little words that are columns' names in a table of reference ("For", "To"), and in every sentence.
_FUNCTION_WORDS = frozenset(("for", "to", "by", "in", "on", "at", "of", "with", "from", "as", "and", "or", "is", "it", "i", "a", "the", "you",
	"me", "can", "do", "does", "all", "any", "one", "this", "that"))
# Words that begin an instruction and are columns' names as well.
_ASKS_WITH = frozenset(("name", "list", "count", "order", "rank", "show"))
_PERIODS = {"monthly": "month", "yearly": "year", "annually": "year", "annual": "year", "weekly": "week", "daily": "day",
	"hourly": "hour", "quarterly": "quarter"}


_TOKEN = re.compile(r"[$£€¥]?\d[\d,]*(?:\.\d+)?%?|[A-Za-z]+(?:'[A-Za-z]+)?")


class _Words:
	"""The message's words, each as written and as matched, with what has used it."""

	def __init__(self, text):
		self.text = text
		self.found = [(match.group(0), match.start(), match.end()) for match in _TOKEN.finditer(text)]
		self.raw = [word for word, _start, _end in self.found]
		self.stems = [stem(word) if word[:1].isalpha() else word for word in self.raw]
		self.used = [None] * len(self.raw)

	def runs(self, stems):
		"""Where a run of stems stands in the message: [(first, last)]."""
		size = len(stems)
		return [(at, at + size - 1) for at in range(len(self.stems) - size + 1) if self.stems[at:at + size] == stems]

	def take(self, first, last, what):
		for at in range(first, last + 1):
			self.used[at] = what

	def free(self, first, last):
		return all(self.used[at] is None for at in range(first, last + 1))


def _telling(name):
	"""The stems that tell a column's or a value's name apart: "Unit price" is ["unit", "pric"]; "In stock" is ["stock"]."""
	words = [word for word in _TOKEN.findall(name) if word]
	stems = [stem(word) if word[:1].isalpha() else word for word in words]
	telling = [one for one, word in zip(stems, words) if word.lower() not in _SMALL or len(words) == 1]
	return telling or stems


class Mention:
	__slots__ = ("thing", "first", "last", "strength")

	def __init__(self, thing, first, last, strength):
		self.thing = thing
		self.first = first
		self.last = last
		self.strength = strength

	def __repr__(self):
		return f"Mention({getattr(self.thing, 'name', self.thing)!r} {self.first}-{self.last} {self.strength})"


def _columnMentions(words, table):
	"""The columns the message names: whole names first ("unit price"), then a telling word that only one column has
	("price"). [Mention], strength 3 for a whole name, 1 for a part."""
	found = []
	for column in table.columns:
		stems = _telling(column.name)
		low = column.name.strip().lower()
		lone = len(stems) == 1 and (low in _QUESTION_WORDS or low in _FUNCTION_WORDS)
		for first, last in words.runs(stems):
			if lone and not words.found[first][0][:1].isupper() or lone and first == 0:
				# A column named by a word every question has ("What", "Who", "No") is meant only where the message
				# writes it as a name, with a capital inside the sentence.
				continue
			if first == 0 and low in _ASKS_WITH and len(words.raw) > 1:
				# "Name three rivers": what is to be done, not the column Name.
				continue
			found.append(Mention(column, first, last, 3))
	named = {mention.thing for mention in found}
	parts = {}
	for column in table.columns:
		if column in named:
			continue
		stems = _telling(column.name)
		if len(stems) < 2:
			continue
		if not any(word.lower() not in _SMALL for word in _TOKEN.findall(column.name)):
			# "What it does": no word of it tells it apart, so "what" alone names nothing.
			continue
		for one in stems:
			if one.isdigit() or len(one) < 3:
				continue
			for first, last in words.runs([one]):
				parts.setdefault((first, one), []).append(column)
	for (first, _one), columns in parts.items():
		if len(columns) == 1 and not any(mention.first <= first <= mention.last for mention in found):
			found.append(Mention(columns[0], first, first, 1))
	found += _measureMentions(words, table, found)
	return found


# What a column measures, by its name, and the words of a question that ask for it: "how far" for a column of distances,
# "fastest" for a column of times. (words, the column's name, the operation the words ask for or None.)
_MEASURES = (
	(r"how\s+far|distance|farthest|furthest", r"distance|km|kilomet|miles?|mi\b|met(?:er|re)s?\b|length", None),
	(r"longest|shortest", r"distance|km|kilomet|miles?|met(?:er|re)s?\b|length", None),
	(r"how\s+long|fastest|quickest|slowest|longest|shortest", r"minutes?|mins?\b|hours?|seconds?|secs?\b|time|duration|days?\b|weeks?\b", None),
	(r"how\s+old|oldest|youngest", r"\bage\b", None),
	(r"how\s+heavy|heaviest|lightest|weigh", r"weight|kg\b|kilos?|pounds?\b|lbs?\b", None),
	(r"how\s+tall|tallest|height", r"height|tall", None))
# The words that ask for the smallest of a measure, and those that ask for the largest, where the measure is named by them.
_MEASURE_MIN = re.compile(r"\b(?:fastest|quickest|shortest|lightest|youngest)\b", re.IGNORECASE)
_MEASURE_MAX = re.compile(r"\b(?:slowest|longest|farthest|furthest|heaviest|oldest|tallest)\b", re.IGNORECASE)


def _measureMentions(words, table, found):
	"""Columns named by what they measure: the one column of numbers whose name says it holds what the words ask for. The
	first measure that fits is taken ("longest" is a distance where the table has one, else a time)."""
	if any(mention.thing.numeric() and not mention.thing.identifier for mention in found):
		return []
	text = " ".join(words.raw)
	for asked, named, _op in _MEASURES:
		match = re.search(r"\b(?:" + asked + r")", text, re.IGNORECASE)
		if not match:
			continue
		columns = [column for column in table.columns if column.numeric() and not column.identifier
			and re.search(named, column.name, re.IGNORECASE)]
		if len(columns) == 1:
			at = _tokenAt(words, match.start())
			return [Mention(columns[0], at, at, 2)]
	return []


def measureOp(message, column):
	"""The operation a measure's word asks for of its column: "fastest" the smallest time, "longest" the largest; or None."""
	if column is None:
		return None
	if _MEASURE_MIN.search(message):
		return data.MIN
	if _MEASURE_MAX.search(message):
		return data.MAX
	return None


# What stands before the letter I where it is a letter and not the person who writes.
_BEFORE_I = frozenset(("key", "letter", "an", "row", "grade", "type", "class", "group", "section", "zone", "level", "and", "or"))


def _valueMentions(words, table):
	"""The texts of the table's cells the message names: (Mention of the text, the column). A text of one letter counts
	only where the message writes it as a capital letter on its own, not at its start ("got an A"); "I" only where a word
	before it says that it is a letter. A text of four words or more of which one alone tells it apart ("The start of a file") is not
	named by that one word. Both found on 2026-12-21: beside VisionClaw's README, "do I have to carry everything myself?" was
	answered with the row of the key I."""
	found = []
	seen = set()
	# The texts of the rows that hold the file's own totals ("Total") are no values to match: "total" asks for a sum.
	for row in table.rows + table.below:
		for column in table.columns:
			value = row.get(column)
			if value is None or value.kind != data.TEXT or not value.text or (column, value.text.lower()) in seen:
				continue
			seen.add((column, value.text.lower()))
			stems = _telling(value.text)
			if not stems:
				continue
			for first, last in words.runs(stems):
				if len(value.text.strip()) == 1:
					raw = words.raw[first]
					if raw != value.text.strip().upper() or not raw.isupper() or words.found[first][1] == 0:
						continue
					if raw == "I" and words.raw[first - 1].lower() not in _BEFORE_I:
						continue
				elif len(stems) == 1 and len(value.text.split()) >= 4:
					continue
				elif len(stems) == 1 and stems[0] in _SMALL:
					continue
				found.append((Mention(value.text, first, last, last - first + 1), column))
	# The longest first, so that "Hotel night 1" wins over "Hotel".
	found.sort(key=lambda pair: -pair[0].strength)
	return found


# --- What a message asks ---

_CELL = re.compile(r"(?<![\w$])(?:cell\s+)?\$?([A-Za-z]{1,3})\$?(\d{1,7})(?![\w.])")
_CELL_WORD = re.compile(r"\bcells?\s+\$?[A-Za-z]{1,3}\$?\d{1,7}\b", re.IGNORECASE)
_FORMULA = re.compile(r"\bformulas?\b|\bformulae\b|\bfunction\b|\bhow\b(?:\s+\w+){0,5}?\s+(?:is|are|was|were|do\s+you|does\s+it)\b.*\b(?:worked\s+out|"
	r"calculated|computed|figured|got|derived|made\s+up|come\s+from)\b|\bwhere\s+does\b.*\bcome\s+from\b", re.IGNORECASE)
_EXPLAIN = re.compile(r"\b(?:explain|walk\s+me\s+through|help\s+me\s+understand|what\s+does\b.*\bmean|break\s+down|how\b(?:\s+\w+){0,5}?"
	r"\s+(?:is|are|was|were)\b.*\b(?:worked\s+out|calculated|computed|figured|derived))\b", re.IGNORECASE)
_NOT_TABLES = re.compile(r"\b(?:chart|charts|graph|graphs|plot|picture|pictures|photo|photos|image|images|equation|equations|"
	r"slide|slides|footnotes?|headings?|summar(?:y|ize|ise|ies)|sum\s+(?:it|this|that|them)\s+up)\b", re.IGNORECASE)

_OP_CUES = (
	(data.DISTINCT, re.compile(r"\b(?:how\s+many|number\s+of|count(?:\s+(?:of|the))?)\s+(?:different|distinct|unique|separate)\b|"
		r"\b(?:different|distinct|unique)\s+\w+(?:\s+\w+)?\s+(?:are\s+there|is\s+there|do\s+(?:we|i|you)\s+have)\b|\blist\s+(?:the\s+)?"
		r"(?:different|distinct|unique)\b", re.IGNORECASE)),
	(data.CHANGE, re.compile(r"\bpercent(?:age)?\s+(?:change|increase|decrease|rise|drop|fall|growth|difference|up|down|more|less)\b|"
		r"\bby\s+what\s+percent|\bhow\s+(?:much|many)\s+percent|\bwhat\s+percent(?:age)?\s+(?:did|was|is|has)\b|\bgrowth\s+rate\b|"
		r"\b(?:change|increase|decrease|rise|drop|growth)\s+in\s+percent", re.IGNORECASE)),
	(data.DIFFERENCE, re.compile(r"\bdifference\b|\bhow\s+(?:much|many)\s+(?:more|less|fewer|higher|lower|bigger|smaller|extra)\b|"
		r"\b(?:improve|improved|rise|rose|grow|grew|go\s+up|went\s+up|gone\s+up|go\s+down|went\s+down|drop|dropped|fall|fell|"
		r"increase|increased|decrease|decreased|change|changed|gain|gained|lose|lost)\b.*\bfrom\b.*\bto\b|"
		r"\bfrom\b.*\bto\b.*\b(?:change|difference|improvement|increase|decrease)\b", re.IGNORECASE)),
	(data.TOP, re.compile(r"\btop\s+(?P<n>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|twenty)\b|"
		r"\b(?P<n2>\d{1,3}|two|three|four|five|six|seven|eight|nine|ten|twenty)\s+(?:highest|largest|biggest|most|best|greatest|"
		r"top)\b|\bthe\s+(?P<n3>\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)\s+\w+(?:\s+\w+)?\s+with\s+the\s+(?:most|"
		r"highest|largest|biggest|greatest)\b", re.IGNORECASE)),
	(data.BOTTOM, re.compile(r"\bbottom\s+(?P<n>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten)\b|"
		r"\b(?P<n2>\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)\s+(?:lowest|smallest|least|fewest|worst|cheapest)\b|"
		r"\bthe\s+(?P<n3>\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)\s+\w+(?:\s+\w+)?\s+with\s+the\s+(?:least|lowest|"
		r"fewest|smallest)\b", re.IGNORECASE)),
	(data.SORT, re.compile(r"\b(?:sort|order|arrange|rank|put)\b.*\b(?:by|in\s+order|from\s+(?:the\s+)?(?:lowest|highest|smallest|"
		r"largest|biggest|least|most|best|worst|first|last|top|bottom|cheapest))\b|^\W*(?:please\s+)?rank\b|\branked\s+by\b",
		re.IGNORECASE)),
	(data.MEDIAN, re.compile(r"\bmedian\b|\bmiddle\s+value\b", re.IGNORECASE)),
	(data.AVERAGE, re.compile(r"\b(?:average|averages|avg|mean)\b", re.IGNORECASE)),
	(data.MAX, re.compile(r"\b(?:highest|largest|biggest|most|maximum|max|greatest|best|top|latest|newest|longest|heaviest|"
		r"furthest|farthest|priciest)\b", re.IGNORECASE)),
	(data.MIN, re.compile(r"\b(?:lowest|smallest|least|fewest|minimum|min|worst|cheapest|earliest|shortest|lightest|"
		r"nearest)\b", re.IGNORECASE)),
	(data.SUM, re.compile(r"\b(?:total|totals|sum|add\s+up|added\s+up|altogether|all\s+together|in\s+all|combined|overall|"
		r"break\s*down)\b|\bhow\s+much\b.*\b(?:spend|spent|pay|paid|cost|costs|make|made|earn|earned|sell|sold|owe|bring\s+in|"
		r"brought\s+in|use|used)\b|\b(?:spend|spent|spending|expenses)\b.*\bby\b", re.IGNORECASE)),
	(data.COUNT, re.compile(r"\bhow\s+many\b|\bnumber\s+of\b|\bcount\b|\bhow\s+often\b", re.IGNORECASE)),
	(data.LIST, re.compile(r"^\W*(?:please\s+)?(?:can\s+you\s+)?(?:list|show|give|tell\s+me|read\s+out|name|find)\b|"
		r"^\W*(?:which|what|who)\s+(?:\w+\s+)?(?:are|were|is|was|need|needs|have|has|did|do)\b", re.IGNORECASE)),
)
_MOST = re.compile(r"\b(?:most|fewest|least)\s+(?P<noun>[a-z]+)", re.IGNORECASE)
_ADD_UP_VERBS = re.compile(r"\b(?:spend|spent|spends|spending|pay|paid|pays|sell|sold|sells|make|made|makes|earn|earned|earns|buy|"
	r"bought|buys|ordered|use|used|uses|eat|ate|need|needed|bring|brought|collect|collected|raise|raised|"
	r"donate|donated|owe|owed|score|scored)\b", re.IGNORECASE)
_MONEY_WORDS = re.compile(r"[$£€¥]|\b(?:spend|spent|spending|pay|paid|cost|costs|costing|price|prices|priced|expensive|cheap|"
	r"cheapest|priciest|make|made|earn|earned|earnings|sales|revenue|income|money|dollars?|euros?|pounds?|worth|value|budget|"
	r"amount)\b", re.IGNORECASE)
_PRICE_WORDS = re.compile(r"\b(?:cost|costs|price|prices|expensive|cheap|cheapest|priciest)\b", re.IGNORECASE)
_PRICE_NAME = re.compile(r"\b(?:price|cost|rate|fee|each|per)\b", re.IGNORECASE)
_QUANTITY_NAME = re.compile(r"\b(?:quantity|qty|units?|count|pieces?|in\s+stock|stock|sold|copies|number)\b", re.IGNORECASE)
_GROUP = re.compile(r"\b(?:by|per|for\s+each|for\s+every|each|grouped\s+by|broken\s+down\s+by|split\s+by)\s+(?:the\s+|each\s+|"
	r"every\s+)?$", re.IGNORECASE)
_DESCENDING = re.compile(r"\b(?:highest|largest|biggest|most|best|greatest|top)\s+(?:to|first)\b|\bdescending\b|\brank\b|"
	r"\bfrom\s+(?:the\s+)?(?:highest|largest|biggest|most|best|top)\b|\b(?:highest|largest|biggest|most)\s+at\s+the\s+top\b",
	re.IGNORECASE)
_ASCENDING = re.compile(r"\b(?:lowest|smallest|least|fewest|cheapest|earliest|first)\s+(?:to|first)\b|\bascending\b|"
	r"\bfrom\s+(?:the\s+)?(?:lowest|smallest|least|cheapest|earliest)\b", re.IGNORECASE)
_COMPARISONS = (
	(data.AT_LEAST, r"at\s+least|no\s+less\s+than|not\s+less\s+than|a\s+minimum\s+of"),
	(data.AT_MOST, r"at\s+most|no\s+more\s+than|not\s+more\s+than|a\s+maximum\s+of|up\s+to"),
	(data.MORE, r"more\s+than|greater\s+than|over|above|bigger\s+than|higher\s+than|larger\s+than|exceeding|beyond|after|later\s+than|since"),
	(data.LESS, r"less\s+than|fewer\s+than|under|below|lower\s+than|smaller\s+than|cheaper\s+than|before|earlier\s+than|until"),
	(data.IS, r"exactly|equal\s+to|equals|of|is|are|was|were|be|rated|rate|scored|score|got"),
)
_NUMBER_TEXT = r"[$£€¥]?\s?\d[\d,]*(?:\.\d+)?\s?%?"
_COMPARE = re.compile(r"\b(?P<test>" + "|".join(words for _test, words in _COMPARISONS) + r")\s+(?P<num>" + _NUMBER_TEXT + r")(?![\w/-])"
	r"|(?P<num2>" + _NUMBER_TEXT + r")\s+or\s+(?P<test2>more|over|above|higher|less|fewer|under|below|lower)\b"
	r"|\bbetween\s+(?P<low>" + _NUMBER_TEXT + r")\s+and\s+(?P<high>" + _NUMBER_TEXT + r")", re.IGNORECASE)
_MONTH_NAMES = "|".join(data.MONTHS + ("jan", "feb", "mar", "apr", "jun", "jul", "aug", "sept", "sep", "oct", "nov", "dec"))
_DATE_TEXT = (r"(?:(?:" + _MONTH_NAMES + r")\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:"
	+ _MONTH_NAMES + r")(?:\s+\d{4})?|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?)")
_DATE_COMPARE = re.compile(r"\b(?P<test>on|before|after|since|until|by|through|from)\s+(?:the\s+)?(?P<date>" + _DATE_TEXT + r")\b",
	re.IGNORECASE)
_IN_MONTH = re.compile(r"\b(?:in|during|for|of)\s+(?P<month>" + _MONTH_NAMES + r")\.?(?:\s+(?P<year>\d{4}))?\b(?!\s+\d)",
	re.IGNORECASE)
_WHICH = re.compile(r"\b(?:which|what)\s+(?P<noun>[a-z]+(?:\s+[a-z0-9]+)?)", re.IGNORECASE)
_WHO = re.compile(r"\bwho(?:'s|\s+is|\s+was|\s+has|\s+had|\s+did|\s+got|\s+scored)?\b", re.IGNORECASE)
_FROM_TO = re.compile(r"\bfrom\s+(?P<first>.+?)\s+to\s+(?P<second>.+?)(?:\s+(?:for|in|of|on)\b|[?.!,]|$)", re.IGNORECASE)
_THAN = re.compile(r"\b(?:more|less|fewer|higher|lower|bigger|smaller)\s+(?:did|does|do|was|is|has)?\s*(?:the\s+)?(?P<first>.+?)\s+"
	r"(?:\w+\s+)?than\s+(?:the\s+)?(?P<second>[\w\s]+?)(?:[?.!,]|$)", re.IGNORECASE)


class Wish:
	"""What a message asks of the tables of the attached files, or a sum in ordinary talk.
	kind: TABLE, CELL, FORMULA or ARITH. item: the attached file (chatdocs.Attached). table: the data.Table. query: the
	data.Query plain code read, which may lack fields. missing: the fields the model is asked for. ref: a cell's reference.
	explain: whether a formula is to be explained by the model too. expression: the sum plain code read (ARITH), or None
	where the model is to write it."""

	__slots__ = ("kind", "item", "table", "query", "missing", "ref", "explain", "expression", "message", "byModel", "options")

	def __init__(self, kind, item=None, table=None, query=None, missing=(), ref=None, explain=False, expression=None,
			message=""):
		self.kind = kind
		self.item = item
		self.table = table
		self.query = query
		self.missing = list(missing)
		self.ref = ref
		self.explain = explain
		self.expression = expression
		self.message = message
		# The fields the model filled in, said with the answer.
		self.byModel = []
		self.options = {}

	def ready(self):
		"""Whether plain code read everything: then no model is asked."""
		if self.kind == ARITH:
			return self.expression is not None
		if self.kind == TABLE:
			return not self.missing
		return True

	def __repr__(self):
		return f"Wish({self.kind}, {self.query!r}, missing={self.missing}, ref={self.ref})"


def tablesOf(files):
	"""[(attached file, data.Table)] of every attached file, newest last; read once and kept with the file."""
	found = []
	for item in files or ():
		tables = getattr(item, "tables", None)
		if tables is None:
			try:
				tables = data.tablesOf(item.doc)
			except Exception:
				tables = []
			try:
				item.tables = tables
			except AttributeError:
				pass
		found += [(item, table) for table in tables]
	return found


def _clean(text):
	return " ".join(str(text or "").split())


def wish(text, files=(), reading=None):
	"""What a message of the user's asks of the tables of the attached files, or a sum in ordinary talk, by plain code; None
	where it asks neither (then claw/chatpics.py and claw/chatdocs.py read it, and else it is talk). Only the user's own
	message is read here, never a file's text."""
	message = _clean(text)
	if not message:
		return None
	files = list(files or ())
	tables = tablesOf(files)
	if tables:
		docs = chatdocs.wish(message, files, reading)
		if docs is not None and docs.kind not in (chatdocs.COUNT,):
			return None
		found = _tableWish(message, tables, files)
		if found is not None:
			if docs is not None and docs.kind == chatdocs.COUNT and not (found.query and found.query.conditions):
				return None
			return found
	if _NOT_TABLES.search(message):
		return None
	expression = arithmetic.fromWords(message)
	if expression is not None:
		return Wish(ARITH, expression=expression, message=message)
	if arithmetic.asksToWorkOut(message) and not (files and chatdocs.refersToFile(message)):
		return Wish(ARITH, message=message)
	return None


def _bestTable(message, words, tables, files):
	"""(item, table, column mentions, value mentions, score) of the table the message is most about."""
	best = None
	named = chatdocs.namedFile(message, files) if len(files) > 1 else None
	for at, (item, table) in enumerate(tables):
		columns = _columnMentions(words, table)
		values = _valueMentions(words, table)
		score = sum(mention.strength for mention in columns) + 2 * len(values)
		if table.sheet and table.title and words.runs(_telling(table.title)) and len(tables) > 1:
			score += 3
		if named is not None and item is named:
			score += 2
		if _MONEY_WORDS.search(message) and any(column.kind == data.MONEY for column in table.columns):
			# Between tables named as much, words of money ("make", "spend") go to the one that holds money.
			score += 0.5
		key = (score, at)
		if best is None or key > best[-1]:
			best = (item, table, columns, values, key)
	return best


def _tableWish(message, tables, files):
	words = _Words(message)
	explain = bool(_EXPLAIN.search(message))
	cells = [(match.group(1).upper() + match.group(2), match) for match in _CELL.finditer(message)
		if match.group(1).isupper() or _CELL_WORD.search(message)]
	if cells:
		ref = cells[0][0]
		for item, table in reversed(tables):
			if _cellIn(table, ref) is not None and (not table.sheet or not tables or _sheetNamed(words, table, tables)):
				kind = FORMULA if (_FORMULA.search(message) or explain) else CELL
				return Wish(kind, item, table, ref=ref, explain=explain or kind == FORMULA and bool(_EXPLAIN.search(message)),
					message=message)
		return None
	if _NOT_TABLES.search(message):
		return None
	item, table, columns, values, key = _bestTable(message, words, tables, files)
	if _FORMULA.search(message):
		found = _formulaByNames(words, table, columns, values)
		if found is not None:
			return Wish(FORMULA, item, table, ref=found, explain=explain, message=message)
	op, cue = _operation(message)
	if not columns and not values and not _pointsAtData(message, files, item, table, op):
		# A question that names nothing of the table ("tell me a joke", "what's the best way to learn French?") is talk.
		return None
	found = _read(message, words, item, table, columns, values, op, cue)
	if found is not None and not columns and _asksOtherThing(message, item, values, found):
		return None
	return found


_ONE_THING = re.compile(r"^\W*(?:what|who|when|where)(?:'s|’s|\s+(?:is|are|was|were))\b", re.IGNORECASE)


def _asksOtherThing(message, item, values, found):
	"""Whether a question asks for one thing the table has no column for, and only shares a text with its cells: "what is
	the club's phone number?" beside a table with "The club" under Paid by was answered with the rows the club paid for
	(found on 2026-12-21, in the dry run of the walk through the chat). It is a question for the whole document."""
	if found.query is None or found.query.op != data.LIST or not _ONE_THING.match(message) or _DATA_WORDS.search(message):
		return False
	known = {stem(word.lower()) for mention, _column in values for word in _TOKEN.findall(str(mention.thing))}
	known |= {stem(word.lower()) for word in _TOKEN.findall(getattr(item, "name", "") or "")} | _ROW_NOUNS
	asked = {stem(word.lower()) for word in chatdocs.tellingWords(message)}
	return bool(asked - known)


_DATA_WORDS = re.compile(r"\b(?:column|columns|rows?|table|tables|sheet|spreadsheet|workbook|data|entries|records|all\s+(?:of\s+)?"
	r"(?:the|my|our|these|those)|everything|altogether|in\s+all|in\s+total|overall)\b", re.IGNORECASE)


def _pointsAtData(message, files, item, table, op):
	"""Whether a message that names no column and no text of the table still asks about it: an operation, with words that
	point at the table or the file ("the total of all expenses" beside Trip expenses.csv), and a column plain code can
	work it out on."""
	if op is None or op in (data.LIST, data.LOOKUP):
		return False
	pointing = _DATA_WORDS.search(message) or chatdocs.refersToFile(message) or (
		chatdocs.namedFile(message, [item]) is item) or _fileWords(message, item) or _rowsMeant(message, table) or (
		op == data.COUNT and _howManyOf(message, table) == "rows" and _datesAsked(message, table))
	if not pointing:
		return False
	return op == data.COUNT or _defaultColumn(message, table, op, [], None) is not None


def _datesAsked(message, table):
	"""Whether the message names a month or a day of a table that has a column of dates."""
	return any(column.kind == data.DATE for column in table.columns) and bool(
		_IN_MONTH.search(message) or _DATE_COMPARE.search(message))


_POINTERS = frozenset(("the", "which", "what", "each", "every", "this", "that", "our", "my"))


def _rowsMeant(message, table):
	"""Whether the message's words mean the rows of the table: a word for rows, or the first word of a column's name,
	within four words after "the", "which" or "what" ("the most expensive item", "which day")."""
	words = [word.lower() for word in _TOKEN.findall(message) if word[:1].isalpha()]
	names = {stem(column.name.split()[0]) for column in table.columns if column.name.split()}
	for index, word in enumerate(words):
		if word not in _POINTERS:
			continue
		for noun in words[index + 1:index + 5]:
			if stem(noun) in _ROW_NOUNS or stem(noun) in names:
				return True
	return _labelAsked(message, _Words(message), table, []) is not None and re.search(r"\b(?:which|what)\b", message,
		re.IGNORECASE) is not None


def _fileWords(message, item):
	"""Whether the message has a telling word of the file's name ("expenses" for Trip expenses.csv)."""
	name = re.sub(r"\.[A-Za-z0-9]+$", "", getattr(item, "name", "") or "")
	stems = {stem(word) for word in _TOKEN.findall(name) if word[:1].isalpha() and word.lower() not in _SMALL}
	return any(stem(word) in stems for word in _TOKEN.findall(message) if word[:1].isalpha())


def _sheetNamed(words, table, tables):
	sheets = [one for _item, one in tables if one.sheet]
	if len(sheets) < 2:
		return True
	if any(words.runs(_telling(one.title)) for one in sheets if one is not table):
		return bool(words.runs(_telling(table.title)))
	return True


def _cellIn(table, ref):
	"""(row or None for the row of headings, data.Value) of a cell of a table by its reference, or None."""
	for row in table.every():
		for value in row.values:
			if value.ref == ref:
				return row, value
	return None


def _formulaByNames(words, table, columns, values):
	"""The reference of the cell a message names by its row and column ("the total for February"), where it holds a
	formula; or None."""
	rows = _rowsNamed(words, table, values, totals=True)
	numeric = [mention.thing for mention in columns if mention.thing.numeric() or mention.thing.kind == data.TEXT]
	for row in rows:
		candidates = [column for column in numeric if column is not table.label] or [
			column for column in table.columns if row.get(column) is not None and row.get(column).formula]
		for column in candidates:
			value = row.get(column)
			if value is not None and value.formula and value.ref:
				return value.ref
	return None


def _rowsNamed(words, table, values, totals=False):
	"""The rows a message names by a text that is in one row only."""
	rows = []
	for mention, column in values:
		matching = [row for row in (table.every() if totals else table.rows + table.below)
			if row.get(column) is not None and data.sameText(row.get(column).text, mention.thing)]
		if len(matching) == 1 and matching[0] not in rows:
			rows.append(matching[0])
	if totals:
		for row in table.totals:
			if words.runs(_telling(row.label)) and row not in rows:
				rows.append(row)
	return rows


def _operation(message):
	"""(the operation the message's words point to, the match), the first of _OP_CUES that is there; or (None, None)."""
	for op, pattern in _OP_CUES:
		found = pattern.search(message)
		if found:
			return op, found
	return None, None


def _countOf(found):
	if found is None:
		return None
	for name in ("n", "n2", "n3"):
		try:
			value = found.group(name)
		except IndexError:
			continue
		if value:
			return int(value) if value.isdigit() else _NUMBER_WORDS.get(value.lower())
	return None


def _numberIn(text):
	value, kind, _symbol, _decimals = data.parseText(text.replace(" ", ""))
	if kind in data.NUMERIC:
		return value, kind, text.strip().startswith(("$", "£", "€", "¥"))
	return None, None, False


def _nearColumn(words, start, end, columns, kinds):
	"""The column named nearest to a place of the message, among those of kinds: words right after it first."""
	best = None
	for mention in columns:
		if mention.thing.kind not in kinds or mention.thing.identifier:
			continue
		distance = mention.first - end if mention.first >= end else (start - mention.last) + 0.5
		if distance < 0:
			distance = 0
		if best is None or distance < best[0]:
			best = (distance, mention.thing)
	return best[1] if best is not None and best[0] <= 6 else None


def _tokenAt(words, offset):
	"""The number of the word at or after a place of the message."""
	for at, (_word, start, end) in enumerate(words.found):
		if end > offset:
			return at
	return len(words.found)


def _defaultColumn(message, table, op, values, cue):
	"""The column a question works on where it names none: the only column of numbers; money where the words speak of
	money (a price where they ask what something costs, else what was spent or made); a count of things where they ask how
	many were sold or bought; else None, and the model is asked."""
	numeric = table.numericColumns()
	if len(numeric) == 1:
		return numeric[0]
	money = [column for column in numeric if column.kind == data.MONEY]
	if money and (_MONEY_WORDS.search(message) or _superlativeOfRows(message, table)):
		if len(money) == 1:
			return money[0]
		prices = [column for column in money if _PRICE_NAME.search(column.name)]
		others = [column for column in money if column not in prices]
		if _PRICE_WORDS.search(message) and op in (data.MIN, data.MAX, data.LOOKUP, data.AVERAGE, data.MEDIAN, data.SORT,
				data.TOP, data.BOTTOM) and len(prices) == 1:
			return prices[0]
		if len(others) == 1:
			return others[0]
		return None
	# A count of things, never a price ("Unit price" names a unit, and is no count).
	quantities = [column for column in numeric if _QUANTITY_NAME.search(column.name) and not _PRICE_NAME.search(column.name)
		and column.kind == data.NUMBER]
	if len(quantities) == 1 and op in (data.SUM, data.COUNT):
		return quantities[0]
	return None


_MONEY_NAME = re.compile(r"[$£€¥]|\b(?:cost|costs|price|prices|amount|spent|paid|dollars?|euros?|pounds?|yen|budget|fees?|"
	r"money|sum|charge|charges)\b", re.IGNORECASE)
_HOW_MUCH = re.compile(r"\bhow\s+much\b", re.IGNORECASE)


def _meant(message, column):
	"""Whether a message that names no column still asks for this one: money where the column holds money, a count where
	it holds a count of things."""
	if column.kind == data.MONEY or _MONEY_NAME.search(column.name):
		return bool(_MONEY_WORDS.search(message) or _HOW_MUCH.search(message))
	if _QUANTITY_NAME.search(column.name):
		return bool(_HOW_MANY.search(message) or _ADD_UP_VERBS.search(message))
	return bool(_HOW_MUCH.search(message) and column.kind in data.NUMERIC)


def _superlativeOfRows(message, table):
	"""Whether "the biggest order" is asked, where "order" names the rows (the identifier's own name or a word for rows)."""
	found = re.search(r"\b(?:biggest|largest|highest|smallest|lowest|most\s+expensive|cheapest)\s+(?P<noun>[a-z]+)", message,
		re.IGNORECASE)
	if not found:
		return False
	noun = stem(found.group("noun"))
	return noun in _ROW_NOUNS or any(column.identifier and stem(column.name) == noun for column in table.columns)


def _labelAsked(message, words, table, columns):
	"""The column a "which X" or "who" asks for, or None."""
	found = _WHICH.search(message)
	if found:
		at = _tokenAt(words, found.start("noun"))
		for mention in columns:
			if mention.first in (at, at + 1) and not mention.thing.numeric():
				return mention.thing
			if mention.first in (at, at + 1) and mention.thing.identifier:
				return mention.thing
		noun = stem(found.group("noun").split()[0])
		for column in table.columns:
			if not column.numeric() and stem(column.name.split()[0]) == noun:
				return column
		if noun in ("day", "date", "when"):
			# "Which day": the one column of dates.
			dated = [column for column in table.columns if column.kind == data.DATE]
			if len(dated) == 1:
				return dated[0]
	if _WHO.search(message):
		people = [column for column in table.columns if column.kind == data.TEXT and re.search(
			r"\b(?:name|student|customer|member|person|people|who|player|employee|staff|client|paid\s+by|owner|author)\b",
			column.name, re.IGNORECASE)]
		return people[0] if people else table.label
	return None


def _read(message, words, item, table, columns, values, op, cue):
	"""The query plain code reads from the message, as a Wish; the fields it could not read are left to the model."""
	query = data.Query(op)
	missing = []
	conditions = []
	usedValues = []
	# Numbers compared ("over $150", "below 70", "joined before 2020", "between 10 and 20").
	numbersUsed = set()
	for found in _COMPARE.finditer(message):
		if found.group("low"):
			low, lowKind, lowMoney = _numberIn(found.group("low"))
			high, _highKind, _ = _numberIn(found.group("high"))
			if low is None or high is None:
				continue
			start, end = found.start(), found.end()
			column = _comparedColumn(message, words, table, columns, start, end, lowKind, lowMoney, op)
			if column is not None:
				conditions += [data.Condition(column, data.AT_LEAST, low), data.Condition(column, data.AT_MOST, high)]
				numbersUsed.update(range(_tokenAt(words, start), _tokenAt(words, end)))
			continue
		test = None
		text = found.group("num") or found.group("num2")
		if found.group("test"):
			said = found.group("test").lower()
			test = next(one for one, pattern in _COMPARISONS if re.fullmatch(pattern, said))
		else:
			said = found.group("test2").lower()
			test = data.AT_LEAST if said in ("more", "over", "above", "higher") else data.AT_MOST
		number, kind, isMoney = _numberIn(text)
		if number is None:
			continue
		start, end = found.start(), found.end()
		if test == data.IS and not re.match(r"(?:rated|rate|scored|score|got|exactly|equal\s+to|equals)$", said):
			# "of 5", "is 3": a number named only after "of" or "is" is a value only where a column is named right before it.
			column = _nearColumn(words, start, end, columns, data.NUMERIC)
			if column is None or not words.runs(_telling(column.name)):
				continue
		column = _comparedColumn(message, words, table, columns, start, end, kind, isMoney, op)
		if column is None:
			continue
		if column.kind == data.DATE:
			continue
		conditions.append(data.Condition(column, test, number))
		numbersUsed.update(range(_tokenAt(words, start), _tokenAt(words, end)))
	# Two columns of the same row compared: "who did worse on the final than on test 2" is Final less than Test 2.
	for found in _BETWEEN_COLUMNS.finditer(message):
		first, second = _numericNamed(found.group("a"), table), _numericNamed(found.group("b"), table)
		if first is None or second is None or first is second:
			continue
		test = data.LESS if found.group("cmp").lower() in _LOWER_WORDS else data.MORE
		conditions.append(data.Condition(first, test, second))
		numbersUsed.update(range(_tokenAt(words, found.start()), _tokenAt(words, found.end())))
	# Dates: "in April", "after March 15", "on May 3".
	dates = [column for column in table.columns if column.kind == data.DATE]
	if dates:
		dateColumn = next((mention.thing for mention in columns if mention.thing.kind == data.DATE), dates[0])
		years = [row.get(dateColumn).value.year for row in table.rows
			if row.get(dateColumn) is not None and isinstance(row.get(dateColumn).value, datetime.datetime)]
		year = max(set(years), key=years.count) if years else None
		for found in _DATE_COMPARE.finditer(message):
			moment = _dateIn(found.group("date"), year)
			if moment is None:
				continue
			test = {"on": data.ON, "before": data.BEFORE, "after": data.AFTER, "since": data.AT_LEAST, "from": data.AT_LEAST,
				"until": data.AT_MOST, "by": data.AT_MOST, "through": data.AT_MOST}[found.group("test").lower()]
			conditions.append(data.Condition(dateColumn, test, moment))
		if not any(condition.column is dateColumn for condition in conditions):
			for found in _IN_MONTH.finditer(message):
				month = data.monthOf(found.group("month"))
				if month:
					conditions.append(data.Condition(dateColumn, data.IN_MONTH, (month, int(found.group("year")) if found.group("year")
						else None)))
	# Texts of the table named: a row, a group, or a condition.
	for mention, column in values:
		if not words.free(mention.first, mention.last):
			continue
		if any(mention.first <= other.first <= mention.last or other.first <= mention.first <= other.last
				for other in columns if other.strength == 3 and other.thing is not column):
			continue
		words.take(mention.first, mention.last, column)
		usedValues.append((mention, column))
	for mention in columns:
		if words.free(mention.first, mention.last):
			words.take(mention.first, mention.last, mention.thing)
	named = [mention.thing for mention in sorted(columns, key=lambda one: (-one.strength, one.first))]
	numeric = [column for column in _unique(named) if column.numeric() and not column.identifier
		and not any(condition.column is column for condition in conditions)]
	measured = next((mention.thing for mention in columns if mention.strength == 2), None)
	if measured is not None and measureOp(message, measured) is not None and op in (None, data.LIST, data.LOOKUP, data.MAX,
			data.MIN):
		# "My fastest park loop": the smallest of the column of times, whatever "what was" pointed to.
		op = measureOp(message, measured)
	labelAsked = _labelAsked(message, words, table, columns)
	# A group: "by region", "for each category", "per route".
	group = None
	for mention in columns:
		before = message[:words.found[mention.first][1]]
		if _GROUP.search(before) and mention.thing.kind in (data.TEXT, data.DATE) and not mention.thing.distinct:
			group = mention.thing
	if op in (data.DIFFERENCE, data.CHANGE):
		return _comparison(message, words, item, table, query, conditions, usedValues, numeric, op)
	# Rows named by a text that is in one row only, and texts that are in several rows (conditions or groups).
	single, several = [], []
	for mention, column in usedValues:
		matching = [row for row in table.rows + table.below if row.get(column) is not None
			and data.sameText(row.get(column).text, mention.thing)]
		if column is group:
			continue
		if len(matching) == 1 and column is table.label or (len(matching) == 1 and column.distinct):
			single.append((matching[0], mention, column))
		else:
			several.append((mention, column))
	if op == data.RATIO or (op is None and re.search(r"\bper\b", message, re.IGNORECASE) and len(numeric) >= 2):
		op = data.RATIO
	perMatch = re.search(r"\b(?P<top>[a-z-]+)\s+per\s+(?P<bottom>[a-z-]+)\b", message, re.IGNORECASE)
	if perMatch and op not in (data.RATIO,):
		topColumns = [mention.thing for mention in columns if mention.first == _tokenAt(words, perMatch.start("top"))]
		bottomColumns = [mention.thing for mention in columns if mention.first == _tokenAt(words, perMatch.start("bottom"))]
		if topColumns and bottomColumns and topColumns[0].numeric() and bottomColumns[0].numeric() and op in (None, data.COUNT,
				data.LOOKUP, data.SUM):
			op = data.RATIO
	if op == data.RATIO:
		query.op = data.RATIO
		if perMatch:
			tops = [mention.thing for mention in columns if mention.first == _tokenAt(words, perMatch.start("top"))]
			bottoms = [mention.thing for mention in columns if mention.first == _tokenAt(words, perMatch.start("bottom"))]
			query.column = tops[0] if tops and tops[0].numeric() else None
			query.other = bottoms[0] if bottoms and bottoms[0].numeric() else None
		if query.column is None or query.other is None:
			if len(numeric) >= 2:
				query.column, query.other = numeric[0], numeric[1]
			else:
				missing += ["column", "other"]
		query.row = single[0][0] if single else None
		query.conditions = conditions + [data.Condition(column, data.IS, mention.thing) for mention, column in several]
		return Wish(TABLE, item, table, query, missing, message=message)
	rowsNamed = _unique([row for row, _mention, _column in single])
	if len(rowsNamed) == 2 and (op in (None, data.LOOKUP, data.MAX, data.MIN) or op == data.LIST and re.search(
			r"\b(?:bigger|larger|higher|more|greater|smaller|lower|less|fewer|better|worse|compare|versus|vs)\b", message,
			re.IGNORECASE)) and not group and not conditions:
		# Two rows named and nothing else to work out ("compare North and South", "which is bigger, North or South"): the
		# difference between them, on the column of numbers named, else the one the model chooses.
		query.op = data.DIFFERENCE
		query.first, query.second = rowsNamed
		query.column = numeric[0] if numeric else _defaultColumn(message, table, data.DIFFERENCE, usedValues, cue)
		return Wish(TABLE, item, table, query, [] if query.column is not None else ["column"], message=message)
	# A value looked up: one row, and a column of numbers or the only one, with no other operation.
	if single and op in (None, data.COUNT, data.LOOKUP, data.LIST, data.SUM) and not group and not (
			op == data.SUM and not numeric and len(single) > 1):
		row = single[0][0]
		column = numeric[0] if numeric else None
		if column is None:
			column = _defaultColumn(message, table, data.LOOKUP, usedValues, cue)
			if column is not None and op in (None, data.LOOKUP) and not _meant(message, column):
				# "How big is the rain barrel" beside a column of costs: the words do not ask for that column.
				column = None
				if not table.sheet:
					return None
		if column is None and op in (data.SUM, data.COUNT):
			column = None
		# A row of a table inside a document, asked about with no column and no word for a value ("what does the guide say
		# about the rain barrel"), is a question about the document's words: left to the model with the passages.
		words_ = op is None and not numeric and not table.sheet and not (_MONEY_WORDS.search(message) or _VALUE_WORDS.search(
			message) or _DATA_WORDS.search(message) or re.search(r"\bcells?\b", message, re.IGNORECASE))
		if words_:
			return None
		if op in (None, data.LOOKUP, data.LIST) or column is not None:
			query.op = data.LOOKUP
			query.row = row
			query.column = column
			return Wish(TABLE, item, table, query, message=message)
	conditions += [data.Condition(column, data.IS, mention.thing) for mention, column in several]
	conditions += [data.Condition(column, data.IS, mention.thing) for _row, mention, column in single]
	query.conditions = conditions
	query.group = group
	if op is None:
		if group is not None and (numeric or _defaultColumn(message, table, data.SUM, usedValues, cue)):
			op = data.SUM
		elif conditions and labelAsked is not None:
			op = data.LIST
		elif conditions and re.match(r"^\W*(?:please\s+)?(?:list|show|which|what|who|find|give)\b", message, re.IGNORECASE):
			op = data.LIST
		elif numeric and _ASKS.search(message):
			# A question about a column of numbers whose words point to no operation: the model chooses one, or says that
			# nothing is to be worked out (then it answers in words).
			query.column = numeric[0]
			return Wish(TABLE, item, table, query, ["operation"], message=message)
		else:
			return None
	query.op = op
	if op == data.COUNT:
		counted = _howManyOf(message, table)
		if counted == "rows":
			# "How many orders came from the North": the rows counted, whatever verb follows.
			if group is None and labelAsked is not None and not labelAsked.distinct:
				query.group = labelAsked
			return Wish(TABLE, item, table, query, message=message)
		if counted is not None:
			# "How many units in April": that column added up.
			query.op, query.column = data.SUM, counted
			return Wish(TABLE, item, table, query, message=message)
		# "How many visitors in total", "how many lamps did we sell": a column of numbers to add up.
		if numeric and re.search(r"\b(?:in\s+total|total|altogether|all\s+together|in\s+all|combined|overall|sum)\b", message,
				re.IGNORECASE):
			query.op, query.column = data.SUM, numeric[0]
		elif _ADD_UP_VERBS.search(message) and not numeric:
			column = _defaultColumn(message, table, data.SUM, usedValues, cue)
			if column is not None and _QUANTITY_NAME.search(column.name):
				query.op, query.column = data.SUM, column
		elif numeric and _ADD_UP_VERBS.search(message):
			query.op, query.column = data.SUM, numeric[0]
		if query.op == data.COUNT and group is None and labelAsked is not None and not labelAsked.distinct:
			query.group = labelAsked
		return Wish(TABLE, item, table, query, message=message)
	if op == data.DISTINCT:
		texts = [column for column in _unique(named) if not column.numeric() or column.identifier]
		query.column = texts[0] if texts else None
		if query.column is None:
			missing.append("column")
		return Wish(TABLE, item, table, query, missing, message=message)
	if op == data.LIST:
		query.column = numeric[0] if numeric else next((condition.column for condition in conditions
			if condition.column.numeric()), None)
		if not conditions:
			missing.append("filter")
		return Wish(TABLE, item, table, query, missing, message=message)
	if op in (data.TOP, data.BOTTOM):
		query.n = _countOf(cue)
		if query.n is None:
			missing.append("n")
	if op == data.SORT:
		query.descending = True if _DESCENDING.search(message) else (False if _ASCENDING.search(message) else None)
	# A column of numbers to work on.
	column = numeric[0] if numeric else None
	if column is None and op in (data.MIN, data.MAX, data.SORT) and named:
		dated = [one for one in named if one.kind == data.DATE]
		column = dated[0] if dated and not any(condition.column is dated[0] for condition in conditions) else None
	if column is None and op == data.SORT and named:
		texts = [one for one in named if one.kind == data.TEXT]
		column = texts[0] if texts and texts[0] is not group else None
	if column is None:
		column = _defaultColumn(message, table, op, usedValues, cue)
	most = _MOST.search(message)
	if column is None and op in (data.MAX, data.MIN) and most and (stem(most.group("noun")) in _ROW_NOUNS or any(
			column_.identifier and stem(column_.name) == stem(most.group("noun")) for column_ in table.columns)):
		# "Which region had the most orders": the rows of each group counted.
		groupBy = labelAsked if labelAsked is not None and not labelAsked.distinct else group
		if groupBy is not None:
			query.op, query.group, query.pick = data.COUNT, groupBy, (data.MAX if op == data.MAX else data.MIN)
			return Wish(TABLE, item, table, query, message=message)
	query.column = column
	if column is None:
		missing.append("column")
	if op in (data.MAX, data.MIN) and group is None and labelAsked is not None and not labelAsked.distinct and \
			_ADD_UP_VERBS.search(message) and column is not None and column.numeric():
		# "Which day did we spend the most": each group's total, and the largest.
		query.op, query.group, query.pick = data.SUM, labelAsked, op
	elif op in (data.MAX, data.MIN) and group is not None:
		query.op, query.pick = data.SUM, op
	return Wish(TABLE, item, table, query, missing, message=message)


_BETWEEN_COLUMNS = re.compile(r"\b(?P<cmp>worse|lower|less|fewer|smaller|better|higher|more|greater|bigger)\b(?:\s+\w+){0,2}?"
	r"\s+(?:on|in|at|for)\s+(?:the\s+|their\s+|his\s+|her\s+)?(?P<a>[\w ]+?)\s+than\s+(?:(?:on|in|at|for)\s+)?"
	r"(?:the\s+|their\s+|his\s+|her\s+)?(?P<b>[\w ]+?)\s*(?=[?.!,]|$)", re.IGNORECASE)
_LOWER_WORDS = frozenset(("worse", "lower", "less", "fewer", "smaller"))


def _numericNamed(text, table):
	"""The one column of numbers a few words name ("the final", "test 2"); or None."""
	mentions = [mention.thing for mention in _columnMentions(_Words(text), table)
		if mention.thing.numeric() and not mention.thing.identifier]
	mentions = _unique(mentions)
	return mentions[0] if len(mentions) == 1 else None


_VALUE_WORDS = re.compile(r"\bhow\s+(?:much|many|long|far|old|big|high|heavy)\b|\b(?:value|score|scored|mark|rating|rated|"
	r"total|number|figure|amount|percentage|percent|rate)\b", re.IGNORECASE)
_ASKS = re.compile(r"^\W*(?:please\s+)?(?:what|which|who|how|tell\s+me|give\s+me|show\s+me|work\s+out|figure\s+out|find)\b|\?\s*$",
	re.IGNORECASE)
_HOW_MANY = re.compile(r"\b(?:how\s+many|number\s+of)\s+(?:(?:different|separate|individual|of\s+the|of)\s+)?(?P<noun>[a-z][a-z-]*)",
	re.IGNORECASE)


def _howManyOf(message, table):
	"""What "how many X" counts: "rows" where X is a word for rows or the name of the column that names them ("how many
	orders", "how many books"), the column of numbers X names ("how many units"), else None."""
	found = _HOW_MANY.search(message)
	if not found:
		return None
	noun = stem(found.group("noun"))
	for column in table.columns:
		first = column.name.split()[0] if column.name.split() else ""
		if column.numeric() and not column.identifier and stem(first) == noun and len(column.name.split()) == 1:
			return column
	if noun in _ROW_NOUNS or any((column.identifier or column is table.label) and column.name.split()
			and stem(column.name.split()[0]) == noun for column in table.columns):
		return "rows"
	return None


def _unique(items):
	seen = []
	for one in items:
		if one not in seen:
			seen.append(one)
	return seen


def _comparedColumn(message, words, table, columns, start, end, kind, isMoney, op):
	"""The column a number compared in the message is about: the column of numbers named nearest to it, else a column of
	money where it is money, else the only column of numbers."""
	near = _nearColumn(words, start, end, columns, data.NUMERIC)
	if near is not None:
		return near
	numeric = table.numericColumns()
	if kind == data.PERCENT:
		percents = [column for column in numeric if column.kind == data.PERCENT]
		return percents[0] if len(percents) == 1 else None
	if isMoney:
		money = [column for column in numeric if column.kind == data.MONEY]
		if len(money) == 1:
			return money[0]
		others = [column for column in money if not _PRICE_NAME.search(column.name)]
		return others[0] if len(others) == 1 else None
	named = [mention.thing for mention in columns if mention.thing.kind == data.NUMBER and not mention.thing.identifier]
	if len(named) == 1:
		return named[0]
	return numeric[0] if len(numeric) == 1 else None


def _dateIn(text, year):
	text = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", " ".join(text.split()))
	moment = data.parseDate(text)
	if moment is not None:
		return moment
	for pattern in (r"^(?P<month>[a-z]+)\.?\s+(?P<day>\d{1,2})$", r"^(?P<day>\d{1,2})\s+(?:of\s+)?(?P<month>[a-z]+)$",
			r"^(?P<month>\d{1,2})/(?P<day>\d{1,2})$"):
		found = re.match(pattern, text, re.IGNORECASE)
		if found and year:
			month = data.monthOf(found.group("month")) if not found.group("month").isdigit() else int(found.group("month"))
			if month:
				try:
					return datetime.datetime(year, month, int(found.group("day")))
				except ValueError:
					return None
	return None


def _comparison(message, words, item, table, query, conditions, usedValues, numeric, op):
	"""A difference or a percent change: between two columns of one row ("Eve from test 1 to test 2"), two rows ("from
	January to April"), two groups ("the West than the East"), or two columns' totals."""
	query.op = op
	query.conditions = conditions
	order = _FROM_TO.search(message)
	numericNamed = list(numeric)
	if order and len(numericNamed) >= 2:
		# "From last year to target": the column after "from" first.
		first = next((column for column in numericNamed if re.search(r"\b" + re.escape(" ".join(_telling(column.name))),
			" ".join(stem(word) for word in _TOKEN.findall(order.group("first"))))), None)
		if first is not None:
			numericNamed.remove(first)
			numericNamed.insert(0, first)
	texts = [(mention, column) for mention, column in usedValues]
	rows = []
	for mention, column in texts:
		matching = [row for row in table.rows + table.below + table.totals if row.get(column) is not None
			and data.sameText(row.get(column).text, mention.thing)]
		rows.append((mention, column, matching))
	if len(numericNamed) >= 2:
		query.column, query.other = numericNamed[0], numericNamed[1]
		singles = [matching[0] for _mention, _column, matching in rows if len(matching) == 1]
		query.row = singles[0] if singles else None
		if query.row is None and texts:
			query.conditions = conditions + [data.Condition(column, data.IS, mention.thing) for mention, column in texts]
		return Wish(TABLE, item, table, query, message=message)
	column = numericNamed[0] if numericNamed else _defaultColumn(message, table, op, usedValues, None)
	query.column = column
	if len(rows) >= 2:
		(firstMention, _c1, firstRows), (secondMention, _c2, secondRows) = rows[0], rows[1]
		if order:
			# The order the words give: "from January to April", whatever comes first in the message.
			firstText = " ".join(stem(word) for word in _TOKEN.findall(order.group("first")))
			if " ".join(_telling(secondMention.thing)) in firstText and " ".join(_telling(firstMention.thing)) not in firstText:
				firstMention, secondMention, firstRows, secondRows = secondMention, firstMention, secondRows, firstRows
		query.first = firstRows[0] if len(firstRows) == 1 and firstRows[0].get(_c1) is not None and _c1 is table.label \
			else firstMention.thing
		query.second = secondRows[0] if len(secondRows) == 1 and _c2 is table.label else secondMention.thing
		missing = ["column"] if column is None else []
		return Wish(TABLE, item, table, query, missing, message=message)
	missing = (["column"] if column is None else []) + ["first", "second"]
	return Wish(TABLE, item, table, query, missing, message=message)


# --- The model's small form, where plain code could not read everything ---

FORM_SYSTEM = ("You read one question about a table and fill in a small form that says what is to be worked out. The program "
	"does every calculation; you never calculate. Choose only among the column names given. A condition's value is a text "
	"or number from the table or from the question, or the name of another column to compare with. Where the question "
	"does not ask for something, choose the answer that says so.")
OPERATION_SYSTEM = ("You read one question about a table and choose what is to be worked out to answer it. The program does "
	"every calculation; you never calculate.")
EXPRESSION_SYSTEM = ("You read the user's message and write the arithmetic that answers it as one expression: numbers, the "
	"operators + - * / and ** and round brackets, nothing else. A percentage is written as the number divided by 100; a "
	"square root as a power of 0.5. Use the numbers in the message, and only the numbers its words clearly mean besides. "
	"Write an empty expression where the message does not ask to work out a number from numbers. The program works the "
	"expression out; never write its result.")


def tableText(table, item=None):
	"""A table as the model is shown it in a form: its columns with their kinds, and the texts of its text columns."""
	lines = [f"The table {table.title}" + (f" of {item.name}" if item is not None else "") + ", columns:"]
	for column in table.columns:
		kind = {data.MONEY: "money", data.PERCENT: "percentages", data.NUMBER: "numbers", data.DATE: "dates",
			data.TRUTH: "true or false"}.get(column.kind, "texts")
		if column.identifier:
			kind = "numbers that name the rows"
		line = f"- {column.name}: {kind}"
		if column.kind == data.TEXT:
			texts = _unique([row.get(column).text for row in table.rows if row.get(column) is not None and row.get(column).text])
			line += " (" + "; ".join(texts[:20]) + ("; and more" if len(texts) > 20 else "") + ")"
		lines.append(line)
	return "\n".join(lines)


def operationForm(found):
	"""(system, question, schema) of the form that asks which operation answers the question."""
	question = f"{tableText(found.table, found.item)}\n\nThe question: {found.message}\n\nWhat is to be worked out?"
	schema = {"type": "object", "properties": {"operation": {"type": "string", "enum": list(OPERATIONS) + [NO_OPERATION]}},
		"required": ["operation"], "additionalProperties": False}
	return OPERATION_SYSTEM, question, schema


def fieldsFor(found):
	"""The fields of the form for what the question still lacks, from its operation."""
	op = found.query.op
	fields = []
	missing = set(found.missing)
	if "column" in missing:
		fields.append("column")
	if op in (data.RATIO,) and ("other" in missing or found.query.other is None) or (
			op in (data.DIFFERENCE, data.CHANGE) and "other" in missing):
		fields.append("other column")
	if op in (data.DIFFERENCE, data.CHANGE) and ("first" in missing or "second" in missing):
		fields += ["first", "second"]
	if op == data.LOOKUP and found.query.row is None:
		fields.append("row")
	if op in (data.TOP, data.BOTTOM) and found.query.n is None:
		fields.append("how many")
	if op in (data.SUM, data.AVERAGE, data.MEDIAN, data.MIN, data.MAX, data.COUNT) and found.query.group is None and (
			"operation" in missing or "column" in missing):
		fields.append("group by")
	if not found.query.conditions and op in (data.LIST, data.COUNT, data.SUM, data.AVERAGE, data.MIN, data.MAX, data.TOP,
			data.BOTTOM) and ("filter" in missing or "operation" in missing or re.search(
				r"\b(?:where|with|who|that|than|from|over|under|above|below|only|whose|need|needs|less|more|worse|better)\b",
				found.message, re.IGNORECASE)):
		fields += ["condition column", "condition test", "condition value"]
	return fields


def valueForm(found):
	"""(system, question, schema) of the form for the fields plain code could not read; the column names are the only
	choices."""
	table = found.table
	op = found.query.op
	wanted = fieldsFor(found)
	names = [column.name for column in table.columns]
	numeric = [column.name for column in table.columns if column.numeric() and not column.identifier]
	texts = [column.name for column in table.columns if column.kind in (data.TEXT, data.DATE) and not column.distinct]
	properties = {}
	if "column" in wanted:
		choices = names if op in (data.LIST, data.DISTINCT, data.SORT, data.LOOKUP) else numeric + [
			column.name for column in table.columns if column.kind == data.DATE and op in (data.MIN, data.MAX)]
		properties["column"] = {"type": "string", "enum": _unique(choices) or names}
	if "other column" in wanted:
		properties["other column"] = {"type": "string", "enum": numeric or names}
	if "row" in wanted:
		properties["row"] = {"type": "string", "maxLength": 80}
	if "first" in wanted:
		properties["first"] = {"type": "string", "maxLength": 80}
		properties["second"] = {"type": "string", "maxLength": 80}
	if "how many" in wanted:
		properties["how many"] = {"type": "integer", "minimum": 1, "maximum": 50}
	if "group by" in wanted:
		properties["group by"] = {"type": "string", "enum": [NO_GROUP] + texts}
	if "condition column" in wanted:
		properties["condition column"] = {"type": "string", "enum": [NO_FILTER] + names}
		properties["condition test"] = {"type": "string", "enum": list(TESTS)}
		properties["condition value"] = {"type": "string", "maxLength": 80}
	known = describe(found.query, table)
	question = (f"{tableText(table, found.item)}\n\nThe question: {found.message}\n\nThe program will work out: {opWords(op)}"
		+ (f". Already read from the question: {known}" if known else "") + ".\n\nFill in what is still needed.")
	schema = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
	return FORM_SYSTEM, question, schema


def opWords(op):
	return next((words for words, one in OPERATIONS.items() if one == op), op or "")


def describe(query, table):
	"""What a query works out, in words, for the model's form and for the answer: "the total of Amount, by Region, where
	Region is North"."""
	parts = []
	if query.column is not None:
		parts.append(f"the column {query.column.name}")
	if query.other is not None:
		parts.append(f"and the column {query.other.name}")
	if query.group is not None:
		parts.append(f"grouped by {query.group.name}")
	if query.row is not None:
		parts.append(f"in the row {query.row.label}")
	if query.conditions:
		parts.append("where " + " and ".join(condition.words(table) for condition in query.conditions))
	return ", ".join(parts)


def withOperation(found, answer):
	"""The wish with the operation the model chose; None where the model said nothing is to be worked out (then it answers
	in words); else a sentence that says why not."""
	chosen = str((answer or {}).get("operation", "")).strip()
	if chosen == NO_OPERATION:
		return None
	op = OPERATIONS.get(chosen)
	if op is None:
		return "The model did not choose what to work out."
	found.query.op = op
	found.byModel.append("what to work out")
	if "operation" in found.missing:
		found.missing.remove("operation")
	if op in (data.COUNT, data.LIST) and "column" in found.missing:
		found.missing.remove("column")
	if op == data.LIST and not found.query.conditions:
		found.missing.append("filter")
	if op in (data.DIFFERENCE, data.CHANGE) and found.query.first is None and found.query.other is None:
		found.missing += ["first", "second"]
	if op == data.RATIO and found.query.other is None:
		found.missing.append("other")
	if op in (data.SUM, data.AVERAGE, data.MEDIAN, data.MIN, data.MAX, data.SORT, data.TOP, data.BOTTOM, data.RATIO,
			data.DIFFERENCE, data.CHANGE, data.DISTINCT) and found.query.column is None and "column" not in found.missing:
		found.missing.append("column")
	if op == data.LOOKUP and found.query.row is None:
		found.missing.append("row")
	if op in (data.TOP, data.BOTTOM) and found.query.n is None:
		found.missing.append("n")
	return found


def _rowFor(table, text):
	"""The one row a model's text names, by a text of its own; or None."""
	text = str(text or "").strip()
	if not text:
		return None
	matching = [row for row in table.every() if any(data.sameText(value.text, text) for value in row.values if value.text)]
	if len(matching) == 1:
		return matching[0]
	labelled = [row for row in matching if data.sameText(row.label, text)]
	return labelled[0] if len(labelled) == 1 else None


def _groupText(table, text):
	"""A text of the table that names one or more rows (a group), as the table writes it; or None."""
	text = str(text or "").strip()
	for row in table.rows:
		for value in row.values:
			if value.kind == data.TEXT and value.text and data.sameText(value.text, text):
				return value.text
	return None


def _conditionValue(table, column, test, text, message):
	"""The value of a condition the model wrote, checked against the table and the message: another column's name, a text
	of the column, a number, a date; or a sentence that says why not."""
	text = str(text or "").strip()
	other = table.column(text)
	if other is not None and other is not column:
		return other
	if column.kind == data.TEXT:
		found = next((value.text for row in table.rows for value in [row.get(column)] if value is not None and value.text
			and data.sameText(value.text, text)), None)
		if found is not None:
			return found
		if test == data.CONTAINS and text and text.lower() in message.lower():
			return text
		return f"The model wrote {text!r} for {column.name}, which no row of the table has."
	if column.kind == data.DATE:
		moment = data.parseDate(text) or _dateIn(text, None)
		if moment is None:
			month = data.monthOf(text)
			if month:
				return (month, None)
			return f"The model wrote {text!r} for {column.name}, which is no date."
		return moment
	number, _kind, _money = _numberIn(text)
	if number is None:
		return f"The model wrote {text!r} for {column.name}, which is no number."
	if not any(_close(number, value) for value in arithmetic.numbersOf(message) + _columnNumbers(table, column)):
		return f"The model wrote {text} for {column.name}, which is neither in your question nor in the table."
	return number


def _close(a, b):
	return abs(float(a) - float(b)) < 1e-9


def _columnNumbers(table, column):
	return [row.get(column).number() for row in table.rows if row.get(column) is not None and row.get(column).number() is not None]


def withValues(found, answer):
	"""The wish completed with the fields the model filled in, each checked against the table; else a sentence that says
	what could not be used."""
	answer = answer or {}
	table, query = found.table, found.query
	if "column" in answer:
		column = table.column(str(answer["column"]))
		if column is None:
			return "The model did not choose a column of the table."
		query.column = column
		found.byModel.append("the column")
	if "other column" in answer:
		other = table.column(str(answer["other column"]))
		if other is None:
			return "The model did not choose a second column of the table."
		query.other = other
		found.byModel.append("the second column")
	if "row" in answer:
		row = _rowFor(table, answer["row"])
		if row is None:
			return f"The model wrote {answer['row']!r} for the row, which names no one row of the table."
		query.row = row
		found.byModel.append("the row")
	if "first" in answer:
		first, second = (_rowFor(table, answer["first"]) or _groupText(table, answer["first"]),
			_rowFor(table, answer["second"]) or _groupText(table, answer["second"]))
		firstColumn, secondColumn = table.column(str(answer["first"])), table.column(str(answer["second"]))
		if firstColumn is not None and secondColumn is not None and firstColumn.numeric() and secondColumn.numeric():
			query.column, query.other = firstColumn, secondColumn
		elif first is None or second is None:
			return "The model named something to compare that the table does not have."
		else:
			query.first, query.second = first, second
		found.byModel.append("what is compared")
	if "how many" in answer:
		try:
			query.n = max(1, min(50, int(answer["how many"])))
		except (TypeError, ValueError):
			query.n = 3
		found.byModel.append("how many")
	if answer.get("group by") not in (None, NO_GROUP):
		group = table.column(str(answer["group by"]))
		if group is not None and group is not query.column:
			query.group = group
			found.byModel.append("the grouping")
	if answer.get("condition column") not in (None, NO_FILTER):
		column = table.column(str(answer["condition column"]))
		test = str(answer.get("condition test", data.IS))
		if column is not None and test in TESTS:
			value = _conditionValue(table, column, test, answer.get("condition value", ""), found.message)
			if isinstance(value, str) and value.startswith("The model wrote"):
				return value
			if column.kind == data.DATE and isinstance(value, tuple):
				test = data.IN_MONTH
			query.conditions.append(data.Condition(column, test, value))
			found.byModel.append("the condition")
	found.missing = []
	if query.op in (data.SUM, data.AVERAGE, data.MEDIAN, data.MIN, data.MAX) and query.column is None:
		return "VisionClaw does not know which column to work that out on."
	if query.op in (data.MIN, data.MAX) and query.group is not None and query.pick is None:
		query.pick = query.op
		query.op = data.SUM if query.column is not None else data.COUNT
	return found


# --- The answers, worded by plain code ---

def _about(text, rounded):
	return ("about " if rounded else "") + text


def _place(found, many):
	where = found.table.where()
	return f"{where} of {found.item.name}" if many and found.item is not None else where


def _cells(cells, table):
	return data.cellsWords([cell for cell in cells if cell is not None], table)


def _opName(query):
	return {data.SUM: "total", data.AVERAGE: "average", data.MEDIAN: "median", data.MIN: "smallest", data.MAX: "largest",
		data.COUNT: "number of rows"}.get(query.op, query.op)


def _conditionText(query, table):
	return " and ".join(condition.words(table) for condition in query.conditions)


def _rowsText(rows):
	labels = [row.label for row in rows]
	return data.joined(labels)


def answerText(found, result, many=False):
	"""What plain code says of a table calculation: the answer, how it was worked out, and which cells it used."""
	table, query = found.table, found.query
	place = _place(found, many)
	lines = []
	if found.byModel:
		lines.append(f"Read with the model's help as: {opWords(query.op if query.pick is None else query.pick)}"
			+ (f" of {query.column.name}" if query.column is not None and query.op not in (data.COUNT, data.LIST) else "")
			+ (f", grouped by {query.group.name}" if query.group is not None else "")
			+ (f", where {_conditionText(query, table)}" if query.conditions else "") + ".")
	where = f" where {_conditionText(query, table)}" if query.conditions else ""
	column = query.column
	op = query.op
	if op == data.LOOKUP:
		lines.append(_lookupText(found, result, place))
	elif op == data.DISTINCT:
		texts = [text for text, _count, _cells, _rows in result.groups]
		lines.append(f"{column.name} has {_count(len(texts), 'different value')}{where}: " + data.joined(
			[f"{text} ({_count(count, 'row')})" for text, count, _cells, _rows in result.groups]) + ".")
	elif query.group is not None and op in data.AGGREGATES:
		lines.append(_groupText_(found, result, place, where))
	elif op == data.COUNT:
		said = f"There {'is' if result.value == 1 else 'are'} {_count(result.value, 'row')} where {_conditionText(query, table)}" \
			if query.conditions else f"The table has {_count(result.value, 'row')} of data"
		if result.rows and query.conditions:
			rows = result.rows
			named = data.joined([row.label for row in rows[:NAMED_IN_COUNT]])
			said += f": {named}" + (f", and {len(rows) - NAMED_IN_COUNT} more" if len(rows) > NAMED_IN_COUNT else "")
			# Which cells were read: those the conditions were held against, in the rows counted.
			cells = [row.get(condition.column) for row in rows for condition in query.conditions
				if row.get(condition.column) is not None]
			# A condition that compares two columns read the other column's cells too.
			cells += [row.get(condition.value) for row in rows for condition in query.conditions
				if isinstance(condition.value, data.Column) and row.get(condition.value) is not None]
			if cells:
				said += f". From {_cells(cells, table)}"
		lines.append(said + f", {place}.")
	elif op in (data.SUM, data.AVERAGE, data.MEDIAN):
		text, rounded = data.show(result.value, column)
		name = {data.SUM: "total", data.AVERAGE: "average", data.MEDIAN: "median"}[op]
		lines.append(f"The {name} of {column.name}{where} is {_about(text, rounded)}: worked out from "
			f"{_count(result.count, 'cell')}, {_cells(result.used, table)}, {place}.")
		if result.total is not None:
			row, own = result.total
			ownText = data.show(own.number(), column)[0]
			same = data._close(own.number(), result.value) or ownText == text
			lines.append(f"The row {row.label} ({own.ref or 'row ' + str(row.number)}) holds the file's own total, {ownText}: "
				+ ("the same." if same else "not the same as VisionClaw's sum; it was not counted."))
	elif op in (data.MIN, data.MAX):
		text, rounded = data.show(result.value, column)
		which = "highest" if op == data.MAX else "lowest"
		if column.kind == data.DATE:
			which = "latest" if op == data.MAX else "earliest"
		labelColumn = _labelAsked(found.message, _Words(found.message), table, _columnMentions(_Words(found.message), table))
		rows = result.rows
		names = []
		for row in rows:
			if labelColumn is not None and labelColumn is not table.label and row.get(labelColumn) is not None:
				names.append(f"{row.label} ({labelColumn.name} {row.get(labelColumn).text})")
			else:
				names.append(row.label)
		refs = [row.get(column) for row in rows]
		lines.append(f"The {which} {column.name}{where} is {_about(text, rounded)}, for {data.joined(names)}: "
			f"{_cells(refs, table)}, {place}.")
	elif op in (data.TOP, data.BOTTOM, data.SORT, data.LIST):
		lines.append(_listText(found, result, place, where))
	elif op in (data.DIFFERENCE, data.CHANGE):
		lines.append(_differenceText(found, result, place))
	elif op == data.RATIO:
		a, b = result.compared[0], result.compared[1]
		text, rounded = data.numberWords(result.value, 2)
		row = f"For {query.row.label}, " if query.row is not None else ("Over the whole table, " if not query.conditions else
			f"Where {_conditionText(query, table)}, ")
		lines.append(f"{row}{query.column.name} divided by {query.other.name} is {data.show(a, query.column)[0]} divided by "
			f"{data.show(b, query.other)[0]}, which is {_about(text, rounded)}: {_cells(result.used, table)}, {place}.")
	if result.skipped:
		missingValue = [cell for cell in result.skipped if cell.missing]
		others = [cell for cell in result.skipped if not cell.missing]
		if missingValue:
			lines.append(f"Not counted: {_cells(missingValue, table)}, which hold a formula but no value kept in the file.")
		if others:
			lines.append(f"Not counted: {_cells(others, table)}, which hold no number.")
	hidden = [row for row in result.rows if row.hidden] if op not in (data.LOOKUP,) else []
	if hidden:
		lines.append(f"Counted though hidden in the file: {_rowsText(hidden)}.")
	return "\n".join(lines)


def _count(number, one, many=None):
	return f"{number} {one if number == 1 else (many or one + 's')}"


def _lookupText(found, result, place):
	query, table = found.query, found.table
	row = query.row
	if query.column is not None:
		value = result.used[0]
		if value.missing:
			return (f"For {row.label}, {query.column.name} ({value.ref or 'row ' + str(row.number)}) holds the formula "
				f"{value.formula}, but the file keeps no value for it, {place}.")
		text = _cellShown(value, query.column)
		formula = f", from the formula {value.formula}" if value.formula else ""
		return f"For {row.label}, {query.column.name} is {text}: {value.ref or 'row ' + str(row.number) + ' of the table'}{formula}, {place}."
	parts = []
	for value in result.used:
		column = table.columns[row.values.index(value)] if value in row.values else None
		text = value.text if not value.missing else "no value kept"
		name = column.name if column is not None else ""
		parts.append(f"{name} {text}" + (f" ({value.ref}, from the formula {value.formula})" if value.formula else
			(f" ({value.ref})" if value.ref else "")))
	return f"The row {row.label} holds: " + "; ".join(parts) + f", {place}."


def _groupText_(found, result, place, where):
	query, table = found.query, found.table
	column = query.column
	op = query.op
	name = {data.SUM: "total", data.AVERAGE: "average", data.MEDIAN: "median", data.MIN: "smallest", data.MAX: "largest",
		data.COUNT: "number of rows"}[op]
	parts = []
	for group, value, _groupCells, rows in result.groups:
		text, rounded = data.show(value, column) if op != data.COUNT else (str(value), False)
		parts.append(f"{group} {_about(text, rounded)}" + (f" ({_count(len(rows), 'row')})" if op != data.COUNT else ""))
	subject = f"The {name} of {column.name}" if op != data.COUNT else "The number of rows"
	lines = []
	if query.pick in (data.MAX, data.MIN):
		best = result.groups[0] if query.pick == data.MAX else result.groups[-1]
		text = data.show(best[1], column)[0] if op != data.COUNT else str(best[1])
		ties = [group for group, value, _c, _r in result.groups if value == best[1] and group != best[0]]
		lead = "most" if query.pick == data.MAX else "least"
		if op == data.COUNT:
			lines.append(f"{data.joined([best[0]] + ties)} {'has' if not ties else 'have'} the {lead if lead == 'most' else 'fewest'} "
				f"rows{where}: {text}.")
		else:
			lines.append(f"{data.joined([best[0]] + ties)} {'has' if not ties else 'have'} the {'highest' if lead == 'most' else 'lowest'} "
				f"{name} of {column.name}{where}: {text}.")
	lines.append(f"{subject} for each {query.group.name}{where}, highest first: " + "; ".join(parts) + ".")
	used = result.used or [row.get(query.group) for _g, _v, _c, rows in result.groups for row in rows]
	lines.append(f"From {_cells(used, table)}, {place}.")
	return "\n".join(lines)


def _listText(found, result, place, where):
	query, table = found.query, found.table
	column = query.column
	op = query.op
	items = []
	for at, (row, value) in enumerate(result.listed, 1):
		line = row.label
		if value is not None and column is not None and column is not table.label:
			line += f", {column.name} {data.show(value.value, column)[0] if value.kind != data.TEXT else value.text}"
		for condition in query.conditions:
			if condition.column is not column and condition.column is not table.label and row.get(condition.column) is not None:
				shown = row.get(condition.column)
				line += f", {condition.column.name} {data.show(shown.value, condition.column)[0] if shown.kind in data.NUMERIC else shown.text}"
		items.append(f"{at}. {line}" if op != data.LIST else line)
	cells = [value for _row, value in result.listed if value is not None] or [
		row.get(table.label) for row, _value in result.listed]
	if not items:
		return f"No row has {_conditionText(query, table)}, {place}." if query.conditions else f"No row to list, {place}."
	if op == data.LIST:
		head = f"There {'is' if len(items) == 1 else 'are'} {_count(len(items), 'row')} where {_conditionText(query, table)}"
	elif op in (data.TOP, data.BOTTOM):
		head = f"The {_count(len(items), 'row')} with the {'highest' if op == data.TOP else 'lowest'} {column.name}{where}"
	else:
		direction = "highest first" if (query.descending if query.descending is not None else False) else "lowest first"
		if column.kind == data.TEXT:
			direction = "in alphabetical order" if not query.descending else "in reverse alphabetical order"
		elif column.kind == data.DATE:
			direction = "latest first" if query.descending else "earliest first"
		head = f"The rows{where} by {column.name}, {direction}"
	text = head + ":\n" + "\n".join(items)
	if result.ties:
		text += f"\nAlso with the same {column.name} as the last: {_rowsText(result.ties)}."
	return text + f"\nFrom {_cells(cells, table)}, {place}."


def _differenceText(found, result, place):
	query, table = found.query, found.table
	a, b, aCells, bCells, aName, bName = result.compared
	column = query.column
	aText = data.show(a, column)[0]
	bText = data.show(b, query.other or column)[0]
	change = b - a
	amount, rounded = data.show(abs(change), column)
	percent = data.percentChange(a, b)
	fromTo = bool(_FROM_TO.search(found.message)) or bool(re.search(
		r"\b(?:improve|improved|rise|rose|grow|grew|up|down|drop|dropped|fall|fell|increase|increased|decrease|decreased|"
		r"change|changed|gain|gained|lose|lost)\b", found.message, re.IGNORECASE))
	if query.other is not None and query.row is not None:
		subject = f"For {query.row.label}, {aName} is {aText} and {bName} is {bText}"
	elif query.other is not None:
		subject = f"{aName[:1].upper() + aName[1:]} is {aText} and {bName} is {bText}"
	else:
		subject = f"{column.name} is {aText} for {aName} and {bText} for {bName}"
	if query.op == data.CHANGE or (fromTo and percent is not None and query.op == data.CHANGE):
		said = (f"{subject}: a change of {'+' if change > 0 else ('-' if change < 0 else '')}"
			+ (f"{data.numberWords(abs(percent), 2)[0]}%" if percent is not None else "an amount that cannot be a percent of 0")
			+ f", {'up' if change > 0 else ('down' if change < 0 else 'no change')} {_about(amount, rounded)}")
	elif fromTo:
		said = f"{subject}: {'up' if change > 0 else ('down' if change < 0 else 'no change of')} {_about(amount, rounded)}"
		if percent is not None and change:
			said += f", which is {data.numberWords(abs(percent), 2)[0]}%"
	elif re.search(r"\bhow\s+(?:much|many)\s+(?:more|less|fewer|higher|lower|bigger|smaller|extra)\b", found.message, re.IGNORECASE):
		more = a - b
		word = "more" if more >= 0 else "less"
		subject = f"{column.name} is {aText} for {aName} and {bText} for {bName}" if query.other is None else subject
		said = f"{subject}: {aName} has {data.show(abs(more), column)[0]} {word}"
	else:
		said = f"{subject}: a difference of {_about(amount, rounded)}"
	return said + f". From {_cells(aCells + bCells, table)}, {place}."


# --- A cell and its formula ---

_REF = re.compile(r"(?<![A-Za-z0-9_.!])(?:(?P<sheet>'[^']+'|[A-Za-z_][\w ]*)!)?\$?(?P<c1>[A-Z]{1,3})\$?(?P<r1>\d+)"
	r"(?::\$?(?P<c2>[A-Z]{1,3})\$?(?P<r2>\d+))?(?![A-Za-z0-9_(])")
# What the functions of a formula do, in plain words, for those plain code says itself.
# What plain code says each function it knows does, as a whole sentence after the function's name.
FUNCTIONS = {
	"SUM": "adds up what is in its brackets", "AVERAGE": "takes the average of what is in its brackets",
	"MIN": "takes the smallest of what is in its brackets", "MAX": "takes the largest of what is in its brackets",
	"COUNT": "counts the numbers in its brackets", "COUNTA": "counts the filled cells in its brackets",
	"MEDIAN": "takes the median of what is in its brackets", "ROUND": "rounds its first value to as many decimals as its second",
	"ABS": "takes the size of what is in its brackets, without its sign", "PRODUCT": "multiplies what is in its brackets",
	"SUMIF": "adds up the cells of a range where a condition holds", "COUNTIF": "counts the cells of a range where a condition "
	"holds", "AVERAGEIF": "takes the average of the cells of a range where a condition holds", "IF": "gives its second value "
	"where the condition before it holds, else its third", "TODAY": "gives today's date", "NOW": "gives the date and time now",
	"PMT": "works out the payment for each period of a loan, from the rate for each period, the number of periods and the "
	"amount borrowed, in that order", "VLOOKUP": "looks a value up in the first column of a table and gives a cell of its row",
	"XLOOKUP": "looks a value up in one range and gives the cell beside it in another", "CONCAT": "joins its texts",
	"CONCATENATE": "joins its texts"}
_OPERATOR_WORDS = (("+", "plus"), ("-", "minus"), ("*", "times"), ("/", "divided by"), ("^", "to the power of"),
	("&", "joined with"))


def _cellName(table, ref):
	"""What a cell is, by its column's heading and its row's label: "Amount of Order 1005", "the heading Amount"."""
	found = _cellIn(table, ref)
	if found is None:
		place = model.cellOf(ref)
		if place is not None and place[0] == table.header:
			column = next((one for one in table.columns if one.letter == model.column(place[1])), None)
			if column is not None:
				return f"the heading {column.name}"
		return ""
	row, value = found
	column = table.columns[row.values.index(value)]
	return f"{column.name} of {row.label}" if column is not table.label else row.label


def formulaParts(table, formula):
	"""The cells a formula uses, each said with what it is: ["C3 (February of Food, 520)", "B2 to B5 (January of Rent to
	Phone)"]."""
	parts = []
	for found in _REF.finditer(formula or ""):
		if found.group("sheet"):
			parts.append(f"{found.group(0)} (on the sheet {found.group('sheet').strip(chr(39))})")
			continue
		first = f"{found.group('c1')}{found.group('r1')}"
		if found.group("c2"):
			last = f"{found.group('c2')}{found.group('r2')}"
			a, b = _cellName(table, first), _cellName(table, last)
			if a and b and a.split(" of ")[0] == b.split(" of ")[0] and " of " in a and " of " in b:
				what = f"{a.split(' of ')[0]} of {a.split(' of ', 1)[1]} to {b.split(' of ', 1)[1]}"
			else:
				what = f"{a} to {b}" if a and b else ""
			parts.append(f"{first} to {last}" + (f" ({what})" if what else ""))
		else:
			name = _cellName(table, first)
			cell = _cellIn(table, first)
			shown = f", {cell[1].text}" if cell is not None and cell[1].text else ""
			parts.append(first + (f" ({name}{shown})" if name else ""))
	return _unique(parts)


def formulaWords(formula):
	"""What plain code can say a formula does, where every function in it is one it knows; else ""."""
	body = (formula or "").lstrip("=")
	functions = re.findall(r"\b([A-Z][A-Z0-9.]*)\s*\(", body)
	if any(name not in FUNCTIONS for name in functions):
		return ""
	if functions:
		return " ".join(f"{name} {FUNCTIONS[name]}." for name in _unique(functions))
	words = body
	for sign, said in _OPERATOR_WORDS:
		words = words.replace(sign, f" {said} ")
	return "It works out " + " ".join(words.split())


def cellText(found, many=False):
	"""What plain code says of a cell named by its reference: what it shows, its formula with the cells it uses, or that the
	file keeps no value for its formula."""
	table = found.table
	cell = _cellIn(table, found.ref)
	place = _place(found, many)
	if cell is None:
		return f"Cell {found.ref} is empty, {place}."
	row, value = cell
	name = _cellName(table, found.ref)
	head = f"Cell {found.ref}" + (f" ({name})" if name else "")
	if value.missing:
		text = (f"{head} holds the formula {value.formula}, but the file keeps no value for it: the program that saved the "
			f"file did not work it out, {place}.")
	elif value.error:
		text = f"{head} shows the error {value.text}" + (f", from the formula {value.formula}" if value.formula else "") + f", {place}."
	else:
		column = table.columns[row.values.index(value)]
		shown = _cellShown(value, column)
		text = f"{head} shows {shown}" + (f", from the formula {value.formula}" if value.formula else "") + f", {place}."
	if value.formula:
		parts = formulaParts(table, value.formula)
		if parts:
			text += "\nIt uses " + data.joined(parts) + "."
		plain = formulaWords(value.formula)
		if plain:
			text += "\n" + plain.rstrip(".") + "."
	return text


def _cellShown(value, column):
	"""One cell's value as said: as its column says its kind, or, where the cell is of another kind than its column (a
	percentage in a column of numbers), as the file itself shows it."""
	if value.number() is None and value.kind != data.DATE:
		return value.text
	if value.kind != column.kind and value.text:
		return value.text
	return data.show(value.value, column)[0]


def formulaText(found, many=False):
	"""What plain code says of a cell's formula: the formula as written, the cells it uses with their headings, what its
	functions do where plain code knows them, and its value; or that the cell holds no formula."""
	table = found.table
	cell = _cellIn(table, found.ref)
	if cell is None or not cell[1].formula:
		return cellText(found, many) + ("" if cell is None else "\nIt holds no formula: its value was typed in.")
	return cellText(found, many)


def explainQuestion(found):
	"""The message to the model that explains a formula: the formula, the cells it uses with what they are, and its value."""
	table = found.table
	row, value = _cellIn(table, found.ref)
	parts = formulaParts(table, value.formula)
	column = table.columns[row.values.index(value)]
	shown = "no value kept in the file" if value.missing else (
		data.show(value.value, column)[0] if value.number() is not None else value.text)
	return (f"The user asked: {found.message}\n\nCell {found.ref} ({_cellName(table, found.ref)}) of the table {table.title} "
		f"holds the formula {value.formula}. Its value is {shown}. The cells it uses: " + "; ".join(parts) + ".\n\n"
		"Explain in a few plain sentences what this formula works out and how. Do not work anything out yourself: say no "
		"number that is not written above.")


def explainSources(found):
	"""What an explanation of a formula is held against (chatdocs.Grounded)."""
	table = found.table
	row, value = _cellIn(table, found.ref)
	return [found.message, value.formula, value.text, " ".join(formulaParts(table, value.formula)),
		" ".join(cell.text for one in table.every() for cell in one.values), " ".join(column.name for column in table.columns)]


def hasFormula(found):
	"""Whether the cell a wish names holds a formula."""
	cell = _cellIn(found.table, found.ref) if found.table is not None and found.ref else None
	return bool(cell is not None and cell[1].formula)


def notWorkedOut(reason):
	"""What is said where what the model filled in could not be used: the reason, and that nothing was worked out; never a
	number the model wrote."""
	return (f"{reason} So nothing was worked out. Ask again with the name of the column, or the text of the row, as the table "
		"writes it.")


def oneFieldText(name):
	"""The line that asks the very smallest models for one field of a form."""
	return f"Fill in only this: {name}."


def explainStopped(named):
	"""Said where the model's explanation of a formula named a number the formula's cells do not hold."""
	return (f"The explanation went on to name {named}, which the formula and its cells do not hold, so it stops there. The "
		"numbers above it are the file's own.")


def formulaForModel(found, text):
	return f"(VisionClaw said, from {found.item.name} by plain code: {' '.join(text.split())})"


# --- A workbook summarized: the numbers are plain code's ---

# At most this many columns of numbers and of texts are described for one sheet; the sentence says how many more there are.
SUMMARY_COLUMNS = 8
# A column of texts with at most this many different values has them named.
SUMMARY_VALUES = 8
# The room for the model's sentences about what a workbook is for.
ABOUT_TOKENS = 160
ABOUT_SYSTEM = ("These are facts about a workbook, counted by a program, and its first rows. Say in at most two sentences "
	"what the workbook is for and what it keeps track of, for a person who listens to it. The program has said its numbers "
	"already: write no number, and name only what the facts and rows name.")


def summaryFacts(item):
	"""What plain code says first of a workbook summarized: for each sheet its rows of data, its columns, the file's own
	total rows, the span of its dates, the values of a column of a few texts, and for each column of numbers its total, its
	lowest and its highest, all worked out by Python. [line]; [] where the file has no table of a sheet."""
	tables = [table for one, table in tablesOf([item]) if table.sheet]
	if not tables:
		return []
	lines = []
	shown = {table.title for table in tables}
	for name, hidden, _rows, _what in item.doc.info.get("sheets", []):
		if name not in shown:
			lines.append(f"The sheet {name}{' (hidden)' if hidden else ''} holds no table.")
	for table in tables:
		line = (f"The sheet {table.title} has {_count(len(table.rows), 'row')} of data, in the columns "
			+ data.joined([column.name for column in table.columns]))
		if table.totals:
			line += ", and " + data.joined([f"the row {row.label}" for row in table.totals])
		lines.append(line + ".")
		if table.below:
			lines.append(f"Below it, on {table.title}: " + data.joined([row.label for row in table.below]) + ".")
		texts = [column for column in table.columns if column.kind == data.TEXT and not column.distinct]
		for column in texts[:SUMMARY_COLUMNS]:
			result = data.run(table, data.Query(data.DISTINCT, column))
			values = [text for text, _count_, _cells, _rows in result.groups]
			if 1 < len(values) <= SUMMARY_VALUES:
				lines.append(f"On {table.title}, {column.name} has {_count(len(values), 'different value')}: "
					+ data.joined(values) + ".")
			elif values:
				lines.append(f"On {table.title}, {column.name} has {_count(len(values), 'different value')}.")
		for column in [column for column in table.columns if column.kind == data.DATE][:SUMMARY_COLUMNS]:
			low = data.run(table, data.Query(data.MIN, column))
			high = data.run(table, data.Query(data.MAX, column))
			if low.value is not None and high.value is not None:
				lines.append(f"On {table.title}, {column.name} runs from {data.show(low.value, column)[0]} to "
					f"{data.show(high.value, column)[0]}.")
		numeric = [column for column in table.numericColumns() if not column.identifier]
		for column in numeric[:SUMMARY_COLUMNS]:
			low = data.run(table, data.Query(data.MIN, column))
			high = data.run(table, data.Query(data.MAX, column))
			if low.value is None or high.value is None:
				continue
			span = (f"the lowest is {_about(*data.show(low.value, column))} ({_rowsText(low.rows[:1])}) and the highest "
				f"{_about(*data.show(high.value, column))} ({_rowsText(high.rows[:1])})")
			if column.kind == data.PERCENT:
				lines.append(f"On {table.title}, in {column.name} {span}.")
				continue
			total = data.run(table, data.Query(data.SUM, column))
			# A total where adding up means something: an amount of money that is no price, a count of things, or a
			# column the file totals itself; else the average (scores, prices, ratings).
			adds = total.total is not None or (column.kind == data.MONEY and not _PRICE_NAME.search(column.name)) or (
				_QUANTITY_NAME.search(column.name) and not _PRICE_NAME.search(column.name))
			if not adds:
				average = data.run(table, data.Query(data.AVERAGE, column))
				lines.append(f"On {table.title}, {column.name} averages {_about(*data.show(average.value, column))}; {span}.")
				continue
			line = f"On {table.title}, {column.name} adds up to {_about(*data.show(total.value, column))}; {span}"
			if total.total is not None:
				row, own = total.total
				ownText = data.show(own.number(), column)[0] if own.number() is not None else own.text
				same = own.number() is not None and data._close(own.number(), total.value)
				line += (f"; the row {row.label} says the same" if same else
					f"; the row {row.label} says {ownText}, not the same")
			lines.append(line + ".")
		more = len(numeric) - SUMMARY_COLUMNS
		if more > 0:
			lines.append(f"On {table.title}, {_count(more, 'more column')} of numbers {'is' if more == 1 else 'are'} not "
				"described here; ask about one by its name.")
	return lines


def summarySources(item, facts):
	"""What the model's sentences about a workbook are held against: the facts plain code said, the names of the sheets
	and columns and the texts of the tables' cells, never their numbers."""
	texts = [item.name, item.doc.title or ""] + list(facts)
	for _one, table in tablesOf([item]):
		texts += [column.name for column in table.columns] + [table.title]
		texts += [value.text for row in table.every() for value in row.values if value.kind == data.TEXT and value.text]
	return ["\n".join(facts)] + texts


# --- Arithmetic in ordinary talk ---

def expressionForm(message):
	"""(system, question, schema) of the small form in which the model writes a word problem's sum."""
	schema = {"type": "object", "properties": {"expression": {"type": "string", "maxLength": arithmetic.MAX_LENGTH}},
		"required": ["expression"], "additionalProperties": False}
	return EXPRESSION_SYSTEM, f"The user's message: {message}", schema


def arithText(expression, message, byModel=False):
	"""What plain code says of a sum: "23 times 47 is 1,081." with, where the model wrote it, what it read and the numbers
	it brought in that the message does not have; or a sentence that says why it cannot be worked out."""
	try:
		sentence, _text, _value = arithmetic.answer(expression)
	except arithmetic.CalcError as error:
		return str(error)
	sentence = sentence[:1].upper() + sentence[1:]
	if not byModel:
		return f"{sentence} (Worked out by VisionClaw.)"
	lines = [f"Worked out by VisionClaw from the sum the model read in your message: {sentence}"]
	brought = arithmetic.broughtIn(expression, message)
	if brought:
		lines.append(f"The model brought in {data.joined(brought)}, which {'is' if len(brought) == 1 else 'are'} not in your message.")
	return "\n".join(lines)


def forModel(text):
	"""What the model is told in later turns of a turn plain code answered with numbers: what was said, as VisionClaw's note."""
	return f"(VisionClaw worked this out by plain code and said: {' '.join(text.split())})"


def plainAnswer(found, many=False):
	"""(what plain code says, what the model is told of it in later turns) of a wish that is ready: a table calculation,
	a cell, a formula or a sum. A calculation that cannot be done is said in a sentence."""
	if found.kind == ARITH:
		text = arithText(found.expression, found.message, byModel="expression" in found.byModel)
		return text, forModel(text)
	if found.kind == CELL:
		text = cellText(found, many)
		return text, forModel(text)
	if found.kind == FORMULA:
		text = formulaText(found, many)
		return text, forModel(text)
	try:
		result = data.run(found.table, found.query)
	except data.DataError as error:
		text = str(error)
		return text, ""
	text = answerText(found, result, many)
	return text, forModel(text)
