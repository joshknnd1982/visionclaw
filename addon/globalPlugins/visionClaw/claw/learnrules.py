# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - "when and where appropriate": the gate for what VisionClaw learns and recalls by itself
# (docs/skillschain.md, Part 11, sections 5 and 6). The owner said on 2026-11-20: "visionclaw must be able to write
# and recall memories, prompts, skills, scratchpad info automatically with minimal user intervention when and where
# appropriate." Everything here is plain code: no model decides that something is worth keeping, and none decides
# where it is appropriate.
#
# What is here:
# - the levels of the setting "How much VisionClaw learns by itself" (learnLevel); "Automatic, tell me" is the default;
# - the places where nothing is ever learned and into which nothing learned elsewhere is recalled (privateReason):
#   a password field or password manager, a banking or payment place, private browsing, a health portal, a tax,
#   government, legal or insurance place, a remote session, any time NVDA's screen curtain is on, a sign-in or
#   account page, VisionClaw's own windows, and the user's own list (the file never.md);
# - a place whose content belongs to someone's messages or documents, where what a look found is never the source of
#   something learned (contentPlace);
# - what is never written whatever the place (refusal): a secret, a card or account number, an address, something
#   about a third person, something only a sighted person can follow, and anything the user said not to remember;
# - how often something may be written (the limits), and what the user's words ask about what was learned (wish).
#
# The patterns for places are words of window titles and addresses, and names of programs. They err on the side of
# not learning: a place taken for private that is not one only means that nothing is learned there. They are no
# promise that every private place is recognised; the user's own list is there for what they miss.
# Whether the screen curtain is on, whether the focus is in a password field and whether the session is a remote one
# are facts the add-on reads from the running NVDA and from Windows (learnedtools.placeNow). No NVDA dependencies.

import os
import re
import threading

from . import debuglog, scrub
from .memory import words
from . import safewrite

# --- The levels ---

OFF, ASK, AUTO, QUIET = "off", "ask", "auto", "quiet"
LEVELS = (OFF, ASK, AUTO, QUIET)
DEFAULT = AUTO
LEVEL_NAMES = {
	OFF: "Off: nothing is written unless you ask",
	ASK: "Ask first: you are asked before a memory, an instruction or a skill is kept",
	AUTO: "Automatic, tell me: written by itself, and said in one sentence",
	QUIET: "Quiet: written by itself and not said; ask what was learned to hear it",
}
LEVEL_SAID = {OFF: "off", ASK: "ask first", AUTO: "automatic, tell me", QUIET: "quiet"}

# --- The numbers (first guesses, said as such in docs/STATUS.md) ---

# A memory from what the user does: the same choice at least this often, on at least this many different days.
MIN_OBSERVED = 3
MIN_DAYS = 2
# A learned instruction for answers: the user asked for the same thing about answers at least this often.
MIN_WORDING = 3
# A learned skill or chain: the same request done well at least this often, and never badly.
MIN_REPEAT = 2
# A learned spelling: a model read the same word of the user's as the same other word in at least this many requests
# that went well (claw/spelling.py).
MIN_SPELLING = 2
# What the user is told about (a memory, an instruction, a skill, a chain): at most this many for one request and
# in one day; and one sentence about it after one answer.
PER_REQUEST = 3
PER_DAY = 10
# Learned instructions: how many are kept for one part of the prompts, how many go with one call, how long one is.
PROMPT_LINES = 12
PER_CALL = 2
PER_CALL_SMALL = 1
LINE_CHARS = 160
# Learned skills and learned chains kept at most.
MAX_LEARNED = 40
# A learned thing that was given to requests is set aside when at least this many of them went badly and its trust,
# by Laplace's rule (good + 1) / (good + bad + 2), is below DOUBTFUL: as lines of a scratchpad are (claw/scratchpad.py).
MIN_BAD = 2
DOUBTFUL = 0.34


def level(setting):
	"""The level a setting's value means; anything unknown is the default."""
	value = str(setting or "").strip().lower()
	return value if value in LEVELS else DEFAULT


def trust(good, bad):
	"""How much a learned thing is trusted, from how the requests it was given to went: Laplace's rule."""
	return (good + 1.0) / (good + bad + 2.0)


def doubtful(good, bad):
	return bad >= MIN_BAD and trust(good, bad) < DOUBTFUL


# --- Private places ---

# The reasons, as the log and the tests name them.
CURTAIN, PASSWORD, OWN_WINDOW, MANAGER, PRIVATE_BROWSING, REMOTE, MONEY, HEALTH, OFFICIAL, SIGN_IN, YOUR_LIST = (
	"the screen curtain is on", "a password field", "one of VisionClaw's own windows", "a password manager",
	"private browsing", "a remote session", "a banking or payment place", "a health place",
	"a tax, government, legal or insurance place", "a sign-in or account page", "a place on your own list")

# Programs that keep passwords, by the name of their program file without its ending.
_MANAGER_APPS = frozenset((
	"keepass", "keepassxc", "1password", "bitwarden", "lastpass", "dashlane", "roboform", "nordpass", "enpass",
	"keeper", "keeperpasswordmanager", "protonpass", "pwsafe", "passwordsafe", "credentialuibroker"))
_MANAGER_WORDS = re.compile(
	r"\b(password manager|credential manager|password vault|password safe|keepass|1password|bitwarden|lastpass|"
	r"dashlane|windows security)\b", re.IGNORECASE)
# A browser's private window, by what the browsers write into the window's title.
_PRIVATE_WORDS = re.compile(r"\binprivate\b|\bincognito\b|\bprivate browsing\b|\(private\)|\bprivate window\b", re.IGNORECASE)
# Programs that show another computer, and their windows' words.
_REMOTE_APPS = frozenset((
	"mstsc", "msrdc", "msrdcw", "quickassist", "msra", "teamviewer", "anydesk", "vncviewer", "tvnviewer", "rustdesk",
	"parsecd", "remotedesktopmanager", "remoting_host", "splashtop", "srclient"))
_REMOTE_WORDS = re.compile(
	r"\b(remote desktop|quick assist|remote assistance|remote session|remote support|teamviewer|anydesk|"
	r"chrome remote desktop|remote control session)\b", re.IGNORECASE)
# Banking and payment: the words of the skill online-banking-safely, and those of paying.
_MONEY_WORDS = re.compile(
	r"\b(bank|banks|banking|credit union|building society|paypal|payment|payments|pay now|checkout|check out|"
	r"credit card|debit card|card number|card details|billing|venmo|revolut|klarna|cash app|zelle|wire transfer|"
	r"transfer money|money transfer|account balance|bank statement|transactions|pay a bill|bill payment|"
	r"brokerage|trading account|mortgage|loan account)\b", re.IGNORECASE)
_HEALTH_WORDS = re.compile(
	r"\b(patient portal|health portal|patient access|mychart|my chart|medical records?|health records?|test results|"
	r"lab results|prescriptions?|pharmacy|pharmacies|hospital|clinic|gp surgery|telehealth|nhs|medication|medications|"
	r"health insurance|my health)\b", re.IGNORECASE)
_OFFICIAL_APPS = frozenset(("turbotax", "taxact", "hrblock", "taxcut", "elster"))
_OFFICIAL_WORDS = re.compile(
	r"\b(tax|taxes|tax return|tax office|irs|hmrc|revenue service|inland revenue|social security|medicare|medicaid|"
	r"benefits claim|government|gov\.uk|passport|driving licence|driver'?s license|court|tribunal|attorney|lawyer|"
	r"solicitor|legal|insurance|insurer|policy number|your claim|claims?)\b|\.gov\b|\.gov\.", re.IGNORECASE)
_SIGN_IN_WORDS = re.compile(
	r"\b(sign in|sign-in|signin|log in|log-in|login|log on|logon|sign up|create (?:an |your )?account|password|"
	r"passcode|two[- ]factor|2fa|verification code|one[- ]time code|verify your identity|my account|your account|"
	r"account settings|account security|security settings|security info|manage (?:your )?account)\b", re.IGNORECASE)
_SIGN_IN_ADDRESS = re.compile(r"/(login|signin|sign-in|logon|account|accounts|security|auth|oauth|sso)\b|//(accounts|login|auth|signin|id)\.",
	re.IGNORECASE)

# The kinds of program (claw/apptypes.md) and the words of a window whose content is someone's messages or documents.
_CONTENT_KINDS = frozenset((
	"email client", "chat", "messaging", "office suite", "word processor", "text editor", "pdf reader", "e-book reader",
	"notes", "video call"))
_CONTENT_WORDS = re.compile(
	r"\b(inbox|gmail|outlook|mail|e-?mail|whatsapp|messenger|telegram|signal|slack|discord|teams|messages|chat|"
	r"google docs|word|document)\b", re.IGNORECASE)


def _text(place):
	return " ".join(str((place or {}).get(name) or "") for name in ("title", "url"))


def _app(place):
	app = str((place or {}).get("app") or "").strip().lower()
	return app[:-4] if app.endswith(".exe") else app


def privateReason(place, never=None):
	"""Why nothing is learned in a place, and nothing learned elsewhere is recalled into it, as one of the reasons
	above; "" where the place is no private one. place: plain facts as the add-on reads them (learnedtools.placeNow):
	app, title, url, and whether the screen curtain is on (curtain), the focus is in a password field (protected),
	the browser's window is a private one (private), the session is a remote one (remote), the window is one of
	VisionClaw's own (own). A fact that is not known counts as not so. never: the user's own list (Never), or None."""
	place = place or {}
	app, text = _app(place), _text(place)
	if place.get("curtain"):
		return CURTAIN
	if place.get("protected"):
		return PASSWORD
	if place.get("own"):
		return OWN_WINDOW
	if app in _MANAGER_APPS or _MANAGER_WORDS.search(text):
		return MANAGER
	if place.get("private") or _PRIVATE_WORDS.search(text):
		return PRIVATE_BROWSING
	if place.get("remote") or app in _REMOTE_APPS or _REMOTE_WORDS.search(text):
		return REMOTE
	if _MONEY_WORDS.search(text):
		return MONEY
	if _HEALTH_WORDS.search(text):
		return HEALTH
	if app in _OFFICIAL_APPS or _OFFICIAL_WORDS.search(text):
		return OFFICIAL
	if _SIGN_IN_WORDS.search(text) or _SIGN_IN_ADDRESS.search(str(place.get("url") or "")):
		return SIGN_IN
	if never is not None and never.covers(place):
		return YOUR_LIST
	return ""


def contentPlace(place):
	"""Whether the place is one whose content is someone's messages, e-mails or documents: there, what a look found
	is never the source of something learned (names and structure are fine, content is not)."""
	place = place or {}
	kinds = set(str(kind).lower() for kind in (place.get("kinds") or ()))
	return bool(kinds & _CONTENT_KINDS) or bool(place.get("web") and _CONTENT_WORDS.search(str(place.get("title") or "")))


# --- What is never written, whatever the place ---

# The user says that this is not to be kept.
_NOT_THIS = re.compile(
	r"\b(?:do not|don'?t|never|no need to)\s+(?:remember|learn|keep|save|note|write down|memori[sz]e)\b"
	r"|\boff the record\b|\bforget (?:this|that) (?:afterwards|after|again)\b|\bjust this once\b|\bonly this time\b",
	re.IGNORECASE)
# Something about another person is no fact about the user.
_THIRD_PERSON = re.compile(
	r"\b(?:my|our)\s+(?:wife|husband|partner|son|daughter|brother|sister|mother|father|mum|mom|dad|friend|boss|"
	r"colleague|co-?worker|child|children|kids?|girlfriend|boyfriend|neighbou?r|teacher|student|client|carer|"
	r"assistant|flatmate|roommate|uncle|aunt|cousin|grand(?:mother|father|ma|pa|son|daughter))\b"
	r"|\b(?:he|she)\s+(?:is|was|likes?|prefers?|uses?|has|wants?|needs?|hates?)\b", re.IGNORECASE)
# What only a sighted person can follow (the same words tests/answercheck.py holds an answer against).
_SIGHTED = re.compile(
	r"\b(as you can see|you can see|you('ll| will) (now )?see|as shown|shown (above|below)|see (above|below)|"
	r"hover over|look at the|look for the|"
	r"click (on )?the (blue|red|green|yellow|orange|purple|grey|gray|white|black)\b|"
	r"(blue|red|green|yellow|orange|purple) (button|icon|link|arrow)s?)\b", re.IGNORECASE)
# A number that looks like a card or an account, a street address, an e-mail address, a telephone number.
_LONG_NUMBER = re.compile(r"(?<![\w.])(?:\d[ -]?){12,19}(?![\w.])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b")
_STREET = re.compile(
	r"\b\d{1,5}[a-z]?\s+(?:[A-Za-z]+\s+){1,3}(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|court|ct|boulevard|blvd|"
	r"close|crescent|terrace|place)\b\.?", re.IGNORECASE)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE = re.compile(r"(?<![\w.])\+?\d[\d ()/-]{8,}\d(?![\w.])")


def saysNotThis(request):
	"""Whether the user's words say that this is not to be remembered or learned from."""
	return bool(_NOT_THIS.search(str(request or "")))


def thirdPerson(text):
	return bool(_THIRD_PERSON.search(str(text or "")))


def sightedOnly(text):
	return bool(_SIGHTED.search(str(text or "")))


def personal(text):
	"""Whether a text holds what looks like a secret, a card or account number, a street address, an e-mail address
	or a telephone number: such a text is never written down by itself."""
	text = str(text or "")
	if scrub.has(text):
		return True
	return bool(_LONG_NUMBER.search(text) or _IBAN.search(text) or _STREET.search(text) or _EMAIL.search(text)
		or _PHONE.search(text))


def refusal(text, request="", about=""):
	"""Why a text is not written down by itself, in a few words for the log, or "" where nothing speaks against it.
	text: what would be written; request: the user's words it comes from; about: "you" where it says something about
	the user, which something about another person never does."""
	if saysNotThis(request):
		return "the user said not to keep this"
	if personal(text):
		return "it holds what looks like a secret, a number of a card or an account, or an address"
	if sightedOnly(text):
		return "only a sighted person could follow it"
	if about == "you" and (thirdPerson(text) or thirdPerson(request)):
		return "it is about another person"
	return ""


# --- The user's own list: never.md ---

FILE = "never.md"
_HEADS = ("Programs and websites", "Subjects", "Forgotten for good")
_INTRO = (
	"# Where and what VisionClaw never learns by itself\n\n"
	"This file is yours. VisionClaw reads it before it writes anything down by itself, and before it recalls anything.\n"
	"Under \"Programs and websites\": a line for each program (the name of its program file, without .exe) or website\n"
	"(a word of its address or of its window's title). In those, nothing is learned and nothing learned elsewhere is\n"
	"used. Under \"Subjects\": words; nothing that has one of them is written down by itself. Under \"Forgotten for\n"
	"good\": what you told VisionClaw was wrong; it does not write that again. Delete a line to allow it again.\n"
	"In words: never learn in this program; never remember anything about, and the subject; you may learn here again.\n")


class Never:
	"""The user's own list of where and what is never learned, as a Markdown file they can open and change."""

	def __init__(self, folder):
		self.folder = folder
		self._lock = threading.Lock()
		self._seen = None

	@property
	def path(self):
		return os.path.join(self.folder, FILE)

	def _read(self):
		try:
			stamp = os.path.getmtime(self.path)
		except OSError:
			return {head: [] for head in _HEADS}
		with self._lock:
			if self._seen and self._seen[0] == stamp:
				return {head: list(lines) for head, lines in self._seen[1].items()}
			found, head = {name: [] for name in _HEADS}, None
			try:
				with open(self.path, encoding="utf-8", errors="replace") as f:
					for line in f.read().replace("\r\n", "\n").split("\n"):
						title = re.match(r"^\s*##\s+(.+?)\s*$", line)
						if title:
							head = next((name for name in _HEADS if name.lower() == title.group(1).lower()), None)
							continue
						item = re.match(r"^\s*[-*]\s+(.+?)\s*$", line)
						if item and head:
							found[head].append(item.group(1))
			except OSError as e:
				debuglog.error("learning", "The list of what is never learned could not be read", e)
			self._seen = (stamp, found)
			return {name: list(lines) for name, lines in found.items()}

	def _write(self, found):
		lines = [_INTRO]
		for head in _HEADS:
			lines += [f"## {head}", ""] + [f"- {item}" for item in found[head]] + [""]
		os.makedirs(self.folder, exist_ok=True)
		safewrite.writeText(self.path, "\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
		with self._lock:
			self._seen = None

	def programs(self):
		return [item.lower() for item in self._read()[_HEADS[0]]]

	def subjects(self):
		return [item.lower() for item in self._read()[_HEADS[1]]]

	def forgotten(self):
		"""The keys of what the user said was wrong: the first word of each line under "Forgotten for good"."""
		return [item.split(" | ", 1)[0].strip().lower() for item in self._read()[_HEADS[2]]]

	def add(self, head, item):
		"""Add a line under one of the three headings, once. Returns whether it was new."""
		item = " ".join(str(item or "").split())
		found = self._read()
		if not item or head not in found or item.lower() in (old.lower() for old in found[head]):
			return False
		found[head].append(item)
		self._write(found)
		return True

	def allow(self, head, item):
		"""Take a line away again. Returns whether it was there."""
		item = " ".join(str(item or "").split()).lower()
		found = self._read()
		kept = [old for old in found.get(head, []) if old.lower() != item and old.split(" | ", 1)[0].strip().lower() != item]
		if len(kept) == len(found.get(head, [])):
			return False
		found[head] = kept
		self._write(found)
		return True

	def addProgram(self, name):
		return self.add(_HEADS[0], str(name or "").lower())

	def addSubject(self, name):
		return self.add(_HEADS[1], str(name or "").lower())

	def forget(self, key, text=""):
		"""Never write this again: the key of a learned thing the user said was wrong, with what it said."""
		return self.add(_HEADS[2], f"{key} | {text}" if text else key)

	def covers(self, place):
		"""Whether a place is on the user's list: its program, or a word of its title or address."""
		listed = self.programs()
		if not listed:
			return False
		app, text = _app(place), _text(place).lower()
		for item in listed:
			if item == app or (len(item) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(item) + r"(?![a-z0-9])", text)):
				return True
		return False

	def forbids(self, text, key=""):
		"""Whether a text may not be written: it has one of the user's subjects, or its key was forgotten for good."""
		if key and key.lower() in self.forgotten():
			return True
		low = str(text or "").lower()
		return any(len(subject) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(subject), low) for subject in self.subjects())

	def text(self):
		found = self._read()
		parts = []
		if found[_HEADS[0]]:
			parts.append("VisionClaw never learns in: " + ", ".join(found[_HEADS[0]]) + ".")
		if found[_HEADS[1]]:
			parts.append("It never writes down anything about: " + ", ".join(found[_HEADS[1]]) + ".")
		if found[_HEADS[2]]:
			parts.append(f"You told it that {len(found[_HEADS[2]])} of the things it noticed were wrong; it does not write those again.")
		return " ".join(parts)


# --- What the user's words ask about what VisionClaw learned by itself ---

INFO, UNDO, LEVEL, NEVER, SKILLS, EXPLAIN = "info", "undo", "level", "never", "skills", "explain"
JOBS = {INFO: "learned_info", UNDO: "undo_learning", LEVEL: "learn_level", NEVER: "never_learn", SKILLS: "learned_skills",
	EXPLAIN: "recall_explain"}
_POLITE = r"^\W*(?:(?:hey |ok |okay )?visionclaw[,:]?\s+)?(?:please\s+)?(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
_LEARNED = r"(?:learn(?:ed|t)?|notic(?:e|ed)|pick(?:ed)? up|work(?:ed)? out|figur(?:e|ed) out|writ(?:e|ten) down|wrote down|kept)"
_BY_ITSELF = r"(?:by yourself|by itself|on your own|automatically|without (?:me|being) (?:asking|asked|telling|told))"
_INFO = re.compile(
	_POLITE + r"(?:(?:tell me|say|show me|show|read me|read|list)\s+)?(?:what|which things|what things|what all|how much)\s+"
	r"(?:did|have|has)\s+(?:you|visionclaw)\s+" + _LEARNED + r"\b(?P<rest>.*)$"
	r"|" + _POLITE + r"(?:tell me|say|show me|show|read me|read|list)\s+(?:me\s+)?(?:everything|all|what)\s+(?:you|visionclaw)\s+(?:have |has |'ve )?"
	+ _LEARNED + r"\b(?P<rest2>.*)$"
	r"|" + _POLITE + r"(?:open|show|read)\s+(?:me\s+)?(?:the\s+|your\s+)?(?:learning inbox|inbox of what you (?:have )?learned|list of what you (?:have )?learned)\b",
	re.IGNORECASE | re.DOTALL)
_FORGET = re.compile(
	_POLITE + r"(?:forget|unlearn|undo|delete|remove|erase|throw away)\s+(?P<all>everything|all|all of what|anything)?\s*"
	r"(?:that\s+|what\s+|the things\s+|the thing\s+)?(?:you|visionclaw)\s+(?:have |has |'ve |just )?" + _LEARNED + r"\b(?P<rest>.*)$"
	r"|" + _POLITE + r"unlearn\s+(?P<what>that|this|it)\W*$", re.IGNORECASE | re.DOTALL)
_WRONG = re.compile(
	_POLITE + r"(?:no[,.!]?\s+)?(?:that(?:'s| is| was)|this is|it(?:'s| is))\s+(?:wrong|not true|not right|untrue|incorrect|not so)\W*$"
	r"|" + _POLITE + r"(?:you|visionclaw)\s+(?:noticed|learned|learnt|got that)\s+wrong\W*$", re.IGNORECASE)
_TIDY = re.compile(
	_POLITE + r"(?:tidy|tidy up|clean up|sort out|consolidate|prune)\s+(?:up\s+)?(?:what|everything|the things)\s+(?:you|visionclaw)\s+"
	r"(?:have |has |'ve )?" + _LEARNED + r"\b", re.IGNORECASE)
_STOP = re.compile(
	_POLITE + r"(?:stop|quit|no more)\s+learning\b(?:\s+" + _BY_ITSELF + r"|\s+things|\s+from me|\s+about me)?\W*$"
	r"|" + _POLITE + r"(?:do not|don'?t|never)\s+learn\s+(?:anything\s+|things\s+)?" + _BY_ITSELF + r"\W*$"
	r"|" + _POLITE + r"(?:turn|switch)\s+(?:off\s+learning(?:\s+" + _BY_ITSELF + r")?|learning(?:\s+" + _BY_ITSELF + r")?\s+off)\W*$",
	re.IGNORECASE)
_ASK_FIRST = re.compile(
	_POLITE + r"ask\s+(?:me\s+)?(?:first\s+)?(?:before|when|whenever)\s+(?:you\s+)?(?:learn|learning|keep|write down|remember)\b"
	r"|" + _POLITE + r"(?:always\s+)?ask\s+(?:me\s+)?first\s+before\s+learning\b", re.IGNORECASE)
_QUIETLY = re.compile(
	_POLITE + r"learn\s+(?:things\s+)?(?:quietly|silently|without telling me)\W*$"
	r"|" + _POLITE + r"(?:do not|don'?t|stop)\s+tell(?:ing)?\s+me\s+(?:what|when|each time|every time)\s+(?:you\s+)?(?:learn|learned|learnt)\b", re.IGNORECASE)
_AUTOMATIC = re.compile(
	_POLITE + r"(?:(?:start|keep|go back to|resume)\s+learning|learn(?:\s+again)?)\s+" + _BY_ITSELF + r"(?:\s+again)?(?:\s+and tell me)?\W*$"
	r"|" + _POLITE + r"learn\s+(?:things\s+)?(?:by yourself|automatically)\s+and\s+tell\s+me\W*$"
	r"|" + _POLITE + r"(?:turn|switch)\s+(?:on\s+learning(?:\s+" + _BY_ITSELF + r")?|learning(?:\s+" + _BY_ITSELF + r")?\s+(?:back\s+)?on)\W*$",
	re.IGNORECASE)
_HOW_MUCH = re.compile(
	_POLITE + r"(?:how much|what|when)\s+(?:do|does|will|may)\s+(?:you|visionclaw)\s+learn\s+" + _BY_ITSELF + r"\W*$"
	r"|" + _POLITE + r"(?:are you|is visionclaw)\s+learning\s+" + _BY_ITSELF + r"\W*$", re.IGNORECASE)
_HERE = r"(?:this|the current)\s+(?:program|app|application|game|window|site|web ?site|page)|here"
_NEVER_IN = re.compile(
	_POLITE + r"(?:never|do not|don'?t)\s+(?:learn|remember|keep|write down|notice)\s+(?:anything\s+|things\s+)?(?:in|from|on|at|while (?:i am|i'm) in)\s+"
	r"(?P<where>" + _HERE + r"|.{2,60}?)\W*$", re.IGNORECASE)
_NEVER_ABOUT = re.compile(
	_POLITE + r"(?:never|do not|don'?t)\s+(?:learn|remember|keep|write down|notice)\s+(?:anything|things|something)?\s*(?:about|to do with)\s+"
	r"(?P<what>.{2,60}?)\W*$", re.IGNORECASE)
_MAY_AGAIN = re.compile(
	_POLITE + r"(?:you (?:may|can)\s+)?(?:learn|remember things)\s+(?:in|from|on|about)\s+(?P<where>" + _HERE + r"|.{2,60}?)\s+again\W*$"
	r"|" + _POLITE + r"(?:you (?:may|can)\s+)?learn\s+(?P<where2>here)\s+again\W*$", re.IGNORECASE)
_NEVER_LIST = re.compile(
	_POLITE + r"(?:where|what)\s+(?:do|will|did)\s+(?:you|visionclaw)\s+never\s+(?:learn|remember)\b"
	r"|" + _POLITE + r"(?:show|read|open|list)\s+(?:me\s+)?(?:the\s+|your\s+|my\s+)?never[- ]learn list\b", re.IGNORECASE)
_LEARNED_SKILLS = re.compile(
	_POLITE + r"(?:show|list|read|tell me|say|what are)\s+(?:me\s+)?(?:the\s+|your\s+|all\s+)?(?:the\s+)?learned\s+(?P<kind>skills?|chains?)\b"
	r"|" + _POLITE + r"(?:what|which)\s+(?P<kind2>skills?|chains?)\s+(?:did|have)\s+(?:you|visionclaw)\s+(?:learn|learned|learnt|written|write|made|make)\b",
	re.IGNORECASE)
_KEEP_SKILL = re.compile(
	_POLITE + r"(?P<verb>keep|delete|remove|forget|turn off|turn on)\s+(?:that|the|this)\s+(?:learned\s+)?(?P<kind>skill|chain)"
	r"(?:\s+(?:you|visionclaw)\s+(?:just\s+)?(?:learned|learnt|wrote|made))?\s*(?P<name>.*?)\W*$", re.IGNORECASE)
_EXPLAIN = re.compile(
	_POLITE + r"(?:what|which (?:memories|notes|lines|things))\s+did\s+(?:you|visionclaw)\s+(?:use|go on|draw on|rely on|have to go on)\s+(?:for|in)\s+"
	r"(?:that|this|the last|your last)(?:\s+(?:answer|one|request))?\W*$"
	r"|" + _POLITE + r"what\s+(?:were|was)\s+(?:you|visionclaw|the model)\s+(?:told|given)\s+(?:for|with)\s+(?:that|this|the last)(?:\s+(?:answer|one|request))?\W*$"
	r"|" + _POLITE + r"why\s+did\s+(?:you|visionclaw)\s+say\s+(?:that|it)\s+(?:that way|like that)\W*$", re.IGNORECASE)
# Words that are about something else, however much they look alike: what was learned about a program from the
# internet, the scratchpad of this program, a memory the user asked for, and a how-question.
_NOT_OURS = re.compile(
	r"\bscratch ?pads?\b|\blearn(?:ed)?\s+about\s+(?:this|the)\s+(?:program|app|game)\s+from\b|^\W*how (?:do|can|to|does)\b"
	# How a window is laid out is learned when the user asks for it, and forgotten by its own job (claw/windowlearn.py):
	# "forget what you learned about this window's layout" is no request about what VisionClaw learned by itself.
	r"|\blayouts?\b|\blaid out\b",
	re.IGNORECASE)

_state = {"told": False}


def setState(told=None):
	"""Whether VisionClaw has just told the user what it learned by itself: only then is "that is wrong" taken as
	being about that. Set by the add-on before each request."""
	if told is not None:
		_state["told"] = bool(told)


def wish(request):
	"""What a request asks about what VisionClaw learned by itself, read from the user's own words by plain code, or
	None: {"do": INFO, UNDO, LEVEL, NEVER, SKILLS or EXPLAIN, and what that needs}.
	Kept narrow: the words must speak of VisionClaw learning, noticing or writing down, or name the list. "What have
	you learned here" stays with the scratchpad of the program in front (claw/scratchpad.py), "learn about this
	program" with learn_app, "forget that" and "what do you remember" with the user's memories, and "that is wrong"
	is taken only right after VisionClaw said what it learned."""
	text = " ".join(str(request or "").split())
	if not text or _NOT_OURS.search(text):
		return None
	low = text.lower()
	if _state["told"] and _WRONG.match(text):
		return {"do": UNDO, "action": "wrong", "about": "", "all": False}
	if _state["told"] and not re.search(r"\blearn", low):
		# "Keep that skill", right after VisionClaw said that it wrote one.
		hit = _KEEP_SKILL.match(text)
		if hit and not hit.group("name").strip():
			verb = hit.group("verb").lower()
			return {"do": SKILLS, "action": {"keep": "keep", "turn off": "off", "turn on": "on"}.get(verb, "delete"),
				"kind": hit.group("kind").lower(), "name": ""}
	if not re.search(r"\blearn|\bunlearn|\bnotic|\bpick(?:ed)? up\b|\bnever[- ]learn\b|\bwritten down\b|\bwrote down\b|\bwork(?:ed)? out\b|"
			r"\bfigur(?:e|ed) out\b|\bdid you use\b|\bwere you (?:told|given)\b|\bsay (?:that|it) (?:that way|like that)\b|"
			r"\b(?:never|do not|don'?t) (?:remember|keep|write down) (?:anything|things|something)\b", low):
		return None
	if _TIDY.match(text):
		return {"do": UNDO, "action": "tidy", "about": "", "all": False}
	hit = _FORGET.match(text)
	if hit:
		if hit.groupdict().get("what"):
			return {"do": UNDO, "action": "last", "about": "", "all": False}
		rest = _about(hit.group("rest") or "")
		everything = bool(hit.group("all")) and not rest
		return {"do": UNDO, "action": "all" if everything else ("about" if rest else "last"), "about": rest, "all": everything}
	if _NEVER_LIST.match(text):
		return {"do": NEVER, "action": "list", "what": "", "here": False}
	hit = _MAY_AGAIN.match(text)
	if hit:
		where = (hit.group("where") or hit.group("where2") or "").strip()
		return {"do": NEVER, "action": "allow", "what": "" if _isHere(where) else where.lower(), "here": _isHere(where)}
	hit = _NEVER_IN.match(text)
	if hit and not re.search(_BY_ITSELF, hit.group("where"), re.IGNORECASE):
		where = hit.group("where").strip()
		return {"do": NEVER, "action": "place", "what": "" if _isHere(where) else where.lower(), "here": _isHere(where)}
	hit = _NEVER_ABOUT.match(text)
	if hit:
		return {"do": NEVER, "action": "subject", "what": hit.group("what").strip().lower(), "here": False}
	if _STOP.match(text):
		return {"do": LEVEL, "level": OFF}
	if _ASK_FIRST.match(text):
		return {"do": LEVEL, "level": ASK}
	if _QUIETLY.match(text):
		return {"do": LEVEL, "level": QUIET}
	if _AUTOMATIC.match(text):
		return {"do": LEVEL, "level": AUTO}
	if _HOW_MUCH.match(text):
		return {"do": LEVEL, "level": ""}
	hit = _LEARNED_SKILLS.match(text)
	if hit:
		kind = (hit.group("kind") or hit.group("kind2") or "").lower()
		return {"do": SKILLS, "action": "list", "kind": "chain" if kind.startswith("chain") else "skill", "name": ""}
	hit = _KEEP_SKILL.match(text)
	if hit and (re.search(r"\blearn", low) or _state["told"]):
		verb = hit.group("verb").lower()
		action = {"keep": "keep", "turn off": "off", "turn on": "on"}.get(verb, "delete")
		return {"do": SKILLS, "action": action, "kind": hit.group("kind").lower(),
			"name": re.sub(r"^(?:called|named)\s+", "", hit.group("name").strip(), flags=re.IGNORECASE)}
	hit = _INFO.match(text)
	if hit:
		rest = hit.groupdict().get("rest") or hit.groupdict().get("rest2") or ""
		# "What have you learned here" is the scratchpad of the program in front.
		if re.search(r"^\W*(?:here|in this (?:program|app|window|game)|on this (?:site|page|website))\W*$", rest, re.IGNORECASE):
			return None
		today = bool(re.search(r"\btoday\b", rest, re.IGNORECASE))
		return {"do": INFO, "about": _about(re.sub(r"\btoday\b", " ", rest, flags=re.IGNORECASE)), "today": today}
	if _EXPLAIN.match(text):
		return {"do": EXPLAIN}
	return None


def _isHere(where):
	return bool(re.match(r"^(?:" + _HERE + r")$", " ".join(str(where or "").split()), re.IGNORECASE))


def _about(rest):
	"""What "about ..." names in the rest of a request, without the words that only say by itself, so far, or please."""
	rest = re.sub(_BY_ITSELF, " ", str(rest or ""), flags=re.IGNORECASE)
	rest = re.sub(r"\b(so far|until now|up to now|lately|recently|please|thanks|thank you|about me|from me|then|now|again)\b", " ", rest,
		flags=re.IGNORECASE)
	hit = re.search(r"\b(?:about|in|for|from|on)\s+(.+)$", rest, re.IGNORECASE)
	named = (hit.group(1) if hit else "").strip(" .!?\"'")
	return named if words(named) or re.search(r"[A-Za-z0-9]", named) else ""


def jobOf(request):
	"""The job (a recipe of claw/planner.py) for a request about what VisionClaw learned by itself, or None."""
	found = wish(request)
	return JOBS.get(found["do"]) if found else None
