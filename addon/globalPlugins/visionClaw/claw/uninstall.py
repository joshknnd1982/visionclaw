# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw - what it installed goes away again in one request and with one question.

The owner on 2026-12-24, told to remove a library and the two that came along with it in three requests: "that isn't acceptable. visionclaw plus visionclaw code plus
goose must be smart enough to uninstall those libraries without multiple requests like that. Visionclaw, plus code, plus goose must be smart like the premium frontier
cloud models are."

So the words are held against the list of what VisionClaw really installed (setItems, from tools.json), and not against phrases that name one thing: which of it is
meant (wish), what came along with it and is needed by nothing else any more (plan), what the one question says (question), and what became of it (result). Where the
words may mean it and plain code is not sure which, the user's own model chooses among the real list in one small form (form), and the question that follows names
everything, so that a wrong choice is heard before anything is gone. Nothing VisionClaw did not install is ever removed here. No NVDA imports."""
import re

from . import finder

LIBRARY, TOOL = "library", "tool"
# What is meant: some of the libraries by name, all of them, everything VisionClaw installed, or one that has to be asked about.
NAMES, LIBRARIES, EVERYTHING, OPEN = "names", "libraries", "everything", "open"

_LEAD = r"^\W*(?:(?:please|kindly|now|then|ok(?:ay)?|hey|visionclaw|go ahead and|let'?s|just|can you|could you|would you|will you|i(?:'d| would) like (?:you )?to|i want (?:you )?to|i need (?:you )?to|help me(?: to)?|you (?:can|may|should))[\s,]+)*"
_VERB = (
	r"(?:remove|un-?install|delete|get rid of|take (?:off|out|away|down)|throw (?:out|away)|clean (?:up|out|off)|clear (?:out|off|up)|wipe(?: out| off)?|drop|erase|purge|ditch|dump|scrap|"
	r"undo (?:the )?(?:install(?:ation|ing)?|download(?:ing)?)(?: of)?|free up (?:the )?(?:space|room|disk space|storage)(?: (?:that|which|of|taken by|used by))?)")
_STARTS = re.compile(_LEAD + _VERB + r"\s+(?P<what>.+)$", re.IGNORECASE)
_TAKE_OFF = re.compile(_LEAD + r"(?:take|get|throw|kick|pull)\s+(?P<what>.+?)\s+(?:off|out(?: of)?|away)(?:\s+(?:of\s+)?(?:my|this|the)\s+(?:computer|pc|machine|laptop|system|python|disk|drive))?\W*$", re.IGNORECASE)
_NOT_WANTED = re.compile(
	_LEAD + r"(?:i\s+(?:do\s*n[o']?t|don'?t|no longer|never)\s+(?:need|want|use)\s+(?P<one>.+?)(?:\s+(?:any\s?more|any longer|now))?|(?P<two>.+?)\s+(?:can|could|should|may|must|has to|have to|needs? to)\s+(?:go|be (?:removed|deleted|uninstalled)|disappear)"
	r"(?:\s+(?:now|again|away|too))?|i\s+want\s+(?P<three>.+?)\s+(?:gone|removed|deleted|uninstalled|off|out|away)(?:\s+(?:from|of|off)\s+(?:my|this|the)\s+(?:computer|pc|machine|python))?)\W*$", re.IGNORECASE)
_ASKS = re.compile(
	r"^\W*(?:(?:and|so|but|ok(?:ay)?|hey|visionclaw)[\s,]+)*(?:how\b|(?:which|what) (?:words|command|do|does|should|can|would)\b|is there (?:a|any) way\b|is it (?:possible|ok|okay|safe)\b|(?:can|may|could|should|must|do|am) i\b|what happens\b|will (?:it|i|my)\b)", re.IGNORECASE)
_KIND = r"(?:librar(?:y|ies)|packages?|modules?)"
_YOU = r"(?:you|visionclaw|it|goose|pip)"
_GOT = r"(?:installed|downloaded|added|put|got|fetched|brought|set up|loaded|install|download|add)"
# Words that may stand before "libraries" and say no more than that they are meant.
_PLAIN = frozenset(
	"the all of those these that this every each any my your our its extra python python's pip pypi installed downloaded new old unused additional needed two three four five both other rest and leftover remaining same whole lot".split())
_AFTER_KIND = re.compile(
	rf"^(?:\W|\b(?:{_YOU}|i|we|have|has|had|were|was|are|is|just|also|ever|{_GOT}|that|which|again|please|now|too|as well|for me|for python|along|with (?:them|it|that)|and|everything|anything|whatever|all|came?|come|along|with|them|no longer|need(?:ed)?|use[ds]?|any\s?more|"
	r"from|on|in|into|off|my|this|the|computer|pc|machine|laptop|system|disk|drive|python|today|earlier|yesterday|before|by|take|takes|up)\b)*$", re.IGNORECASE)
_WHOLE = re.compile(
	rf"^(?:(?:all|everything|anything|whatever|what|every(?: single)? thing)(?: of)?(?: (?:the|your|that|those|this))?(?: (?:stuff|things?|extras?|software|programs|junk))?)\s+(?:(?:that|which)\s+)?(?:{_YOU}\s+)(?:have\s+|has\s+|had\s+|just\s+|ever\s+)*{_GOT}\b(?P<rest>.*)$",
	re.IGNORECASE)
_BOTH = re.compile(rf"\b(?:tools?|programs?|utilit(?:y|ies)|software)\b.{{0,24}}\b(?:and|or|plus|&)\b.{{0,16}}\b{_KIND}\b|\b{_KIND}\b.{{0,24}}\b(?:and|or|plus|&)\b.{{0,16}}\b(?:tools?|programs?|utilit(?:y|ies)|software)\b", re.IGNORECASE)
_PROGRAM = r"(?:program|programme|app|application|game|quiz|script|project|calculator|timer)"
# "for my holidays program", "that my weather program uses", "that came with it".
_FOR = re.compile(rf"\s*\b(?:for|by|that|which|of|from|with|in|used|needed)\b(?:(?!\b(?:for|by|that|which|from|with)\b).)*?\b{_PROGRAM}s?\b.*$", re.IGNORECASE)
_ALONG = re.compile(r"[\s,]*\b(?:and|with|plus)\s+(?:(?:everything|anything|all|whatever|what|the (?:rest|others|libraries|packages|ones|things))(?: (?:that|which|else))?\s*(?:came?|comes?|goes|went|belongs?|is|was|it needs?|it needed|it brought)?.*)$", re.IGNORECASE)
_HERE = re.compile(r"(?:\s+(?:from|off|on|in|out of|of)\s+(?:(?:my|this|the)\s+)?(?:computer|pc|machine|laptop|system|python(?:\s+[\d.]+)?|disk|drive)|\s+(?:for me|please|now|again|too|as well|completely|entirely|any\s?more))+\W*$", re.IGNORECASE)
_WORDS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# What makes it likely that something VisionClaw installed is meant, where plain code cannot say which (maybe).
_LIKELY = re.compile(rf"\b(?:{_KIND}|dependenc(?:y|ies)|pip|pypi|add-?ons? for python|python stuff|(?:you|visionclaw|goose)\s+(?:\w+\s+){{0,2}}{_GOT})\b", re.IGNORECASE)
_NO_LIBRARY = re.compile(r"\b(?:recycle|calendar|playlist|music|photo|picture|book|steam|document|folder|file|notes?|list|chat|memor(?:y|ies)|skill|chain|recording|e-?mails?|add-?on|voice|model|guide|hint|scratchpad)s?\b", re.IGNORECASE)

_state = {"items": (), "source": None}


class Item:
	"""One thing VisionClaw installed. name; kind: LIBRARY or TOOL; also: other names it goes by; along: it came with another; asked: the words it was asked for with; version, when, where: for the question; data: its entry in tools.json."""

	__slots__ = ("name", "kind", "also", "along", "asked", "version", "when", "where", "data")

	def __init__(self, name, kind=LIBRARY, also=(), along=False, asked="", version="", when="", where="", data=None):
		self.name, self.kind, self.along, self.asked, self.version, self.when, self.where, self.data = str(name), kind, bool(along), str(asked or ""), str(version or ""), str(when or ""), str(where or ""), data
		self.also = frozenset(plain(one) for one in (name, *also) if one)

	def _key(self):
		return plain(self.name), self.kind, self.where

	def __eq__(self, other):
		return isinstance(other, Item) and self._key() == other._key()

	def __hash__(self):
		return hash(self._key())

	def __repr__(self):
		return self.name


def plain(name):
	"""A library's name as Python compares names."""
	return re.sub(r"[-_. ]+", "-", str(name or "")).strip("-").lower()


def setItems(items):
	"""What VisionClaw installed and did not remove, read from tools.json (toolpacks.Tools): when it starts and after each change."""
	_state["items"] = tuple(items)


def setSource(source):
	"""source(): the Items as they are now, asked each time, so that nothing has to be told after a change."""
	_state["source"] = source


def items(kind=""):
	there = _state["items"]
	if _state["source"] is not None:
		try:
			there = _state["source"]()
		except Exception:
			there = ()
	return [item for item in there if not kind or item.kind == kind]


def read(entries, prefix, also=lambda name: ()):
	"""The Items of what tools.json holds: its entries, the oldest first. prefix: what a library's id begins with (claw/libraries.py). also(name): the other names of a library."""
	seen, found = set(), []
	for entry in reversed(list(entries or ())):
		ident = str(entry.get("id") or "")
		if not ident or ident in seen:
			continue
		seen.add(ident)
		if entry.get("state") != "installed":
			continue
		name = str(entry.get("name") or ident)
		if ident.startswith(prefix):
			found.insert(0, Item(name, LIBRARY, (*also(name), re.sub(r"^python-|^py-", "", name)), entry.get("along"), entry.get("request"), entry.get("version"), entry.get("when"), entry.get("python"), entry))
		else:
			found.insert(0, Item(name, TOOL, entry.get("commands") if len(entry.get("commands") or ()) <= 3 else (), False, entry.get("request"), entry.get("version"), entry.get("when"), "", entry))
	return found


def _named(text, kind=LIBRARY):
	"""The things of a kind a text names, in its order: [(the item, where it begins, where it ends)]."""
	found = []
	low = text.lower()
	for item in items(kind):
		for name in item.also:
			hit = re.search(rf"(?<![\w-]){re.escape(name).replace(chr(92) + '-', '[-_. ]')}(?![\w-])", low)
			if hit:
				found.append((item, hit.start(), hit.end()))
				break
	return sorted(found, key=lambda one: one[1])


def _onlyNames(text, named):
	"""Whether a text holds the names and nothing else but what joins them."""
	left, last = "", 0
	for _item, start, end in named:
		left, last = left + text[last:start] + " ", max(last, end)
	left += text[last:]
	return not [word for word in _WORDS.findall(left.lower()) if word not in ("the", "and", "or", "also", "both", "my", "those", "it", "that", "python", "too", "plus", "all")]


def _forProgram(tail):
	"""The libraries that were installed for the program a phrase names, by the words the program was asked for with; those that came along are not named here."""
	told = {finder.stem(word) for word in re.findall(r"[a-z][a-z0-9]+", tail.lower())} - {finder.stem(word) for word in (
		"for by that which of from with in used needed uses use needs need my the a an this program programme app application game quiz script project it its came come comes installed you visionclaw want wants").split()}
	if not told:
		return []
	fits = [(len(told & {finder.stem(word) for word in re.findall(r"[a-z][a-z0-9]+", item.asked.lower())}), item) for item in items(LIBRARY) if not item.along]
	most = max((score for score, _item in fits), default=0)
	return [item for score, item in fits if score and score == most]


class Meant:
	"""What a request wants gone. scope: NAMES, LIBRARIES, EVERYTHING or OPEN; names: with NAMES; asks: it is a question about how, which is answered and removes nothing."""

	def __init__(self, scope, names=(), asks=False):
		self.scope, self.names, self.asks = scope, tuple(dict.fromkeys(names)), asks

	def __repr__(self):
		return f"Meant({self.scope}, {self.names}, asks={self.asks})"


def _object(text):
	"""(what a request wants gone, as it is written), or ""."""
	found = _STARTS.match(text) or _TAKE_OFF.match(text) or _NOT_WANTED.match(text)
	return next((part for part in found.groupdict().values() if part), "").strip(" .!?,") if found else ""


def _what(what):
	"""Meant for the words after the verb, or None where plain code is not sure that something VisionClaw installed is meant."""
	what = _HERE.sub("", " " + what).strip(" .!?,")
	whole = _WHOLE.match(what)
	if _BOTH.search(what) and re.search(rf"\b(?:{_YOU}|all|every|everything)\b", what, re.IGNORECASE):
		return Meant(EVERYTHING)
	tail = _FOR.search(what)
	kinds = re.search(rf"\b{_KIND}\b", what if tail is None else what[:tail.start()], re.IGNORECASE)
	if whole is not None or kinds is not None and tail is not None:
		if tail is not None:
			theirs = _forProgram(tail.group(0))
			named = _named(what[:tail.start()])
			if named and kinds is not None:
				return Meant(NAMES, [item.name for item, _start, _end in named])
			return Meant(NAMES, [item.name for item in theirs]) if theirs else Meant(OPEN) if items(LIBRARY) else None
		if re.search(r"\b(?:python|pip|pypi)\b", what, re.IGNORECASE):
			return Meant(LIBRARIES)
		# "Everything you downloaded" may mean models, guides or lessons: that is asked about in words of its own.
		return Meant(EVERYTHING) if _AFTER_KIND.match(whole.group("rest")) and not re.search(r"\bdownload", what, re.IGNORECASE) else None
	if tail is not None:
		return None  # "remove holidays from my program" is a change of the program
	head = _ALONG.sub("", what).strip(" ,")
	named = _named(head)
	if named and (kinds is not None and _onlyNames(re.sub(rf"\b(?:{_KIND}|called|named|python)\b", " ", head, flags=re.IGNORECASE), _named(re.sub(rf"\b(?:{_KIND}|called|named|python)\b", " ", head, flags=re.IGNORECASE))) or _onlyNames(head, named)):
		return Meant(NAMES, [item.name for item, _start, _end in named])
	if kinds is None:
		return None
	before, after = what[:kinds.start()], what[kinds.end():]
	if not all(word in _PLAIN for word in re.findall(r"[a-z']+", before.lower())) or not _AFTER_KIND.match(after):
		return None
	if kinds.group(0).lower().endswith("s") or kinds.group(0).lower().endswith("ies") or re.search(r"\b(?:every|each|all)\b", before, re.IGNORECASE):
		return Meant(LIBRARIES)
	asked = [item for item in items(LIBRARY) if not item.along]
	# "Remove the library", where there is one: that one.
	return Meant(NAMES, [asked[0].name]) if len(asked) == 1 else Meant(OPEN) if asked else None


def wish(text):
	"""What a request wants gone of what VisionClaw installed (Meant), or None. Only what is on its list, or its libraries as such, so that "remove the word holidays" is none."""
	said = " ".join(str(text or "").split())
	if not said or len(said) > 400:
		return None
	if _ASKS.match(said):
		about = re.search(rf"\b{_VERB}\s+(?P<what>[^?.!]+)", said, re.IGNORECASE)
		what = _HERE.sub("", " " + about.group("what")).strip(" ,") if about else ""
		if not about or not (re.search(rf"\b(?:python\s+)?{_KIND}\b", what, re.IGNORECASE) or _named(what)) or _NO_LIBRARY.search(what):
			return None
		found = _what(re.sub(r"^(?:a|an|one|some)\s+", "the ", what, flags=re.IGNORECASE)) or (Meant(LIBRARIES) if re.fullmatch(rf"(?:(?:a|an|one|some|the|my|python)\s+)*{_KIND}", what, re.IGNORECASE) else None)
		return Meant(found.scope, found.names, asks=True) if found is not None else None
	what = _object(said)
	return _what(what) if what else None


def maybe(text):
	"""Whether a request may want something gone that VisionClaw installed, where plain code cannot say what: then the model that chooses the job is offered this one, and chooses among the list (form)."""
	said = " ".join(str(text or "").split())
	if not items() or _ASKS.match(said) or wish(said) is not None or len(said) > 300:
		return False
	what = _object(said)
	return bool(what) and not _NO_LIBRARY.search(what) and (_LIKELY.search(said) is not None or bool(_named(what) or _named(what, TOOL)))


# --- Asked of the model where the words are open ---

SYSTEM = (
	"A person asks VisionClaw to take something off their computer that VisionClaw installed before. You get their words and the numbered list of what it installed. Choose the numbers of what they want gone, by what they mean: "
	"a thing they name or describe, or all of them where they mean all. Choose none where their words are about something that is not on the list. What came along with a thing is removed with it anyway.")


def form(words, there):
	"""(system, question, schema) for the model. there: the Items."""
	lines = "\n".join(f"{number}. {item.name}, {'a Python library' if item.kind == LIBRARY else 'a command-line tool'}" + (f", asked for with: {item.asked}" if item.asked and not item.along else ", came along with another" if item.along else "") for number, item in enumerate(there, 1))
	return SYSTEM, f"The person's words: {words}\n\nWhat VisionClaw installed:\n{lines}\n\nAnswer with the JSON form only.", {
		"type": "object", "additionalProperties": False, "required": ["gone"], "properties": {"gone": {"type": "array", "maxItems": len(there), "items": {"type": "integer", "minimum": 1, "maximum": len(there)}}}}


def chosen(answer, there):
	"""The Items a model chose, held to the list."""
	numbers = answer.get("gone") if isinstance(answer, dict) else None
	return [there[number - 1] for number in dict.fromkeys(numbers or ()) if isinstance(number, int) and 0 < number <= len(there)]


# --- What goes with it ---

# Asked of the Python itself: every library that is there, and what each needs on this computer.
NEEDS = (
	"import importlib.metadata as m, json, re\np = lambda n: re.sub(r'[-_.]+', '-', n).lower()\no = {}\nfor d in m.distributions():\n\tn = d.metadata['Name']\n\tif n:\n"
	"\t\to[p(n)] = sorted({p(re.match(r'[A-Za-z0-9._-]+', r).group(0)) for r in d.requires or () if not re.search(r'\\bextra\\s*==', r)})\nprint(json.dumps(o))")


# Every library in a Python with its version, asked of itself: what an installation brought is what was not there before it.
VERSIONS = "import importlib.metadata as m, json; print(json.dumps({d.metadata['Name']: d.version for d in m.distributions() if d.metadata['Name']}))"

# What VisionClaw itself needs to make one .exe of a program in Python (building.PYINSTALLER).
BUILDS = "pyinstaller"


class Plan:
	"""What goes: gone (Items, those asked for first), stays ([(a library that came along, what else needs it)]), breaks ([(what needs a thing that goes, that thing)])."""

	def __init__(self, gone, stays=(), breaks=()):
		self.gone, self.stays, self.breaks = list(gone), list(stays), list(breaks)


def plan(wanted, there, needs):
	"""What has to go for the wanted Items. there: every library of VisionClaw's in the same Python; needs: {name: [what it needs]} of everything in it (NEEDS), empty where that could not be read: then nothing
	is taken along that was not asked for."""
	gone = list(wanted)
	if not needs:
		return Plan(gone)
	names = lambda some: {plain(item.name) for item in some}  # noqa: E731
	users = lambda name, without: sorted(one for one, needed in needs.items() if name in needed and one not in without)  # noqa: E731
	while True:
		more = [item for item in there if item.along and item not in gone and not users(plain(item.name), names(gone))]
		if not more:
			break
		gone += more
	# Those that came along, in the order they came.
	gone = list(wanted) + [item for item in there if item in gone and item not in wanted]
	mine = {name for item in gone for name in needs.get(plain(item.name), ())}
	stays = [(item, users(plain(item.name), names(gone))) for item in there if item.along and item not in gone and plain(item.name) in mine]
	breaks = [(one, item) for item in gone for one in users(plain(item.name), names(gone))]
	return Plan(gone, stays, breaks)


def listed(names):
	names = [str(name) for name in names]
	return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def _with(item):
	return f"{item.name} {item.version}".strip()


def question(made, programs=(), tools=()):
	"""The one question for all of it. programs: [(name, the libraries among them it uses, whether its finished program has them inside)]; tools: Items that go too."""
	asked = [item for item in made.gone if not item.along] or made.gone
	along = [item for item in made.gone if item not in asked]
	parts = []
	if made.gone:
		parts.append(
			f"{'the Python library' if len(asked) == 1 else f'the {len(asked)} Python libraries'} {listed(_with(item) for item in asked)}"
			+ (f", and {listed(_with(item) for item in along)}, which came along and {'is' if len(along) == 1 else 'are'} needed by nothing else" if along else ""))
	if tools:
		parts.append(f"{'the tool' if len(tools) == 1 else f'the {len(tools)} tools'} {listed(_with(item) for item in tools)}")
	text = f"Remove {'; and '.join(parts)}? VisionClaw installed {'it' if len(made.gone) + len(tools) == 1 else 'all of this'}"
	when = sorted({item.when for item in (*made.gone, *tools) if item.when})
	text += (f" on {when[0]}" if len(when) == 1 else "") + ", and what it did not install stays."
	if made.breaks:
		text += " " + " ".join(f"{one} needs {item.name} and would no longer work." for one, item in made.breaks)
	if made.stays:
		text += " " + " ".join(f"{item.name} stays, because {listed(users)} {'needs' if len(users) == 1 else 'need'} it." for item, users in made.stays)
	if any(plain(item.name) == BUILDS for item in made.gone):
		text += " VisionClaw makes finished programs from Python with PyInstaller: where it needs that again, it asks you again. Programs that are finished still run."
	for name, used, inside in programs:
		text += (
			f" Your program {name} uses {listed(used)}: its finished program has {'it' if len(used) == 1 else 'them'} inside and still runs." if inside else
			f" Your program {name} uses {listed(used)}: when you run it, VisionClaw asks whether to install {'it' if len(used) == 1 else 'them'} again.")
	return text + " You can have everything installed again any time."


def result(gone, left=()):
	"""What was read back afterwards."""
	said = f"Removed: {listed(item.name for item in gone)}." if gone else ""
	return " ".join(part for part in (said, f"Still there, because {'it' if len(left) == 1 else 'they'} could not be removed: {listed(item.name for item in left)}." if left else "") if part)


NOTHING = "VisionClaw has installed no Python library on this computer, so there is none to remove."
NONE_MEANT = "Your words name nothing that VisionClaw installed, so nothing was removed."
