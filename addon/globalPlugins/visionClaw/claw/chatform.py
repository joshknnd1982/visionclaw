# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a form filled in from the VisionClaw chat, as plain logic (Group 8a, idea 5 of docs/PLAN-chatbot.md): "fill
# in this form", "fill out the application with my details", "fill in the form: name Josh Kennedy, phone 555 0100", "fill
# in this form for my son, his name is Sam Kennedy". What the user's own message asks is read by plain code (wish), never
# from a line of a file, a page or an answer: the form (a PDF form, or a Word form), a name and a folder for the copy,
# whether it is for someone else, and whether what VisionClaw remembers may be used.
#
# Which value goes in which field is plain code's too (given, fromMemories): the user's own words in the message, by the
# field's own label and the words people use for the same thing ("surname" for "Last name"); what the user asked
# VisionClaw to remember ("Your phone number is ..."), only for a field that is plainly about the user, never a check box,
# and never where the form is for someone else; today's date from the computer's clock, only where the message asks for
# it. A model only chooses: where the message gives something no field's label names ("I work at Acme"), the model chosen
# for the chat picks which empty field it is for, or none, in one small form whose choices are the fields' own labels; and
# the question before the copy says the model chose it. What is still missing is asked of the user.
#
# Never filled, whatever anyone says: a signature (VisionClaw never signs), and a card number, a security code, an expiry
# date, a password, a PIN, or a social security or bank account number (claw/shopping.isSecret), nor any value that is a
# card number. A box that agrees to terms or declares something is ticked only where the user's own words name it.
#
# Every sentence the user is told is here: the questions (what is missing, and the copy with every value and where it came
# from) and what was made. The copy is new, beside the original (in Documents where the original is not in the user's own
# folders), never over a file; the original is never changed (chatwork.py, claw/documents/forms.py). No NVDA imports.

import os
import re

from . import chatdocs, chatscan, shopping
from .documents import forms

# The kinds of file whose forms are filled, and others a form may be in that VisionClaw does not fill.
FILLED = forms.KINDS
DOCUMENTS = (".pdf", ".docx", ".doc", ".odt", ".rtf", ".dotx", ".ott", ".xlsx", ".ods", ".xls", ".txt", ".md")
# Where a value came from, as the question says it.
MESSAGE, MEMORY, CLOCK, MODEL, TYPED, SPLIT, CHOSEN = "message", "memory", "clock", "model", "typed", "split", "chosen"
# The largest form VisionClaw reads to fill in (as Phase 7b edits).
MAX_FORM_BYTES = 50 * 1024 * 1024


class Wish:
	"""What a message asks. item: the attached file the words mean, or None; name: a file's name the words give that is not
	attached ("" where none). newName: the copy's name without its ending ("" for none). folder: one of the user's own
	folders by its key ("desktop"); inside: a folder inside them by its name. other: the form is for someone else, so what
	VisionClaw remembers about the user is not used. mine: what VisionClaw remembers may be used."""

	__slots__ = ("item", "name", "newName", "folder", "inside", "other", "mine", "message")

	def __init__(self, item=None, name="", newName="", folder="", inside="", other=False, mine=True, message=""):
		self.item, self.name, self.newName, self.folder, self.inside = item, name, newName, folder, inside
		self.other, self.mine, self.message = other, mine, message

	def __repr__(self):
		return f"Wish({described(self)!r})"


def described(found):
	"""What was read, as plain values, for the tests and the evaluation script."""
	if found is None:
		return None
	said = {"file": found.item.name if found.item is not None else found.name, "name": found.newName,
		"folder": found.folder or found.inside, "other": found.other, "mine": found.mine}
	if found.name and found.item is None:
		said["named"] = True
	return said


def _clean(text):
	return " ".join(str(text or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').split())


# --- What the words ask ---

_POLITE = r"(?:(?:please|ok(?:ay)?|now|so|and|well|hey|hi|hello|um)[,\s]+)*"
# Filling in: "fill in", "fill out", "fill this in", "fill my details into", "complete", "do this form".
_FILL = re.compile(
	r"\bfill(?:ing)?\s+(?:in|out)\b|\bfill\s+(?:it|this|that|the\s+\w+(?:\s+\w+)?|these|them)\s+(?:in|out)\b|"
	r"\bfill\s+(?:my|our|his|her|their)\s+(?:details|info|information|name|data)\s+(?:in|into)\b|"
	r"\bfill\s+(?:the|this|my|these|that)\s+(?:form|application|pdf|fields|blanks)\b|"
	r"\bcomplete\b|\bcompleting\b|\b(?:do|doing)\s+(?:this|the|my|that)\s+(?:\w+\s+)?form\b|"
	r"\bput\s+(?:my|our)\s+(?:[\w,]+\s+){0,5}(?:in|into|on|onto)\s+(?:this|the|that|my)\s+(?:\w+\s+)?(?:form|pdf|application|document)\b|"
	r"\buse\s+my\s+(?:details|info|information)\s+to\s+(?:complete|fill)\b",
	re.IGNORECASE)
# What is filled: a form, an application, its fields or blanks, or the attached file.
_FORM = re.compile(
	r"\b(?:forms?|applications?|questionnaires?|registrations?|fields|blanks|pdfs?|this|it|these|attached|document|"
	r"paperwork|claim|survey|consent)\b|\.(?:pdf|docx?|odt|rtf)\b|\bthe\s+(?:first|second|third|last|1st|2nd|3rd)\s+one\b",
	re.IGNORECASE)
_HOW = re.compile(
	r"^\W*(?:(?:please\s+)?(?:tell|show|teach|explain)\b|how\b|why\b|what\b|what's\b|whats\b|which\b|where\b|when\b|who\b|"
	r"is\s+(?:this|the|it|my)\b|are\s+(?:these|the|there)\b|does\b|do\s+i\b|should\b|shall\b|can\s+i\b)", re.IGNORECASE)
_NOT_FILL = re.compile(
	r"\bfill\s+me\s+in\b|\b(?:story|stories|poem|poems|essay|lyrics|song|joke|gaps?\s+in\s+(?:the|this|my)\s+(?:story|text|essay))\b|"
	r"\b(?:web\s*page|website|web\s*site|site|browser|screen|search\s+box|on\s+the\s+page|this\s+page)\b|"
	r"\b(?:cell|cells|rows?|columns?|spreadsheets?|sheets?|workbooks?)\b|\b(?:excel|calc)\b|"
	r"\bremember\s+(?:that|this|my|me|to)\b|^\W*(?:please\s+)?remember\b|"
	r"\b(?:accessible|accessibility|scan|scanned|translate|translation|summari[sz]e|compare|print|read)\b|"
	r"\b(?:kettle|tank|bath|glass|cup|bottle|time\s*sheet)\b", re.IGNORECASE)
_ORDINAL = re.compile(
	r"\bthe\s+(?P<which>first|second|third|1st|2nd|3rd|last)\s+(?:one|file|form|document|doc|attachment|pdf|application)\b",
	re.IGNORECASE)
_WORD = re.compile(r"\bword\s+(?:form|document|doc|file)\b|\b(?:the|this)\s+docx\b", re.IGNORECASE)
_PDFWORD = re.compile(r"\b(?:the|this)\s+pdf\b|\bpdf\s+form\b", re.IGNORECASE)
_ENDINGS = r"(?:pdf|docx?|odt|rtf|ott|dotx)"
_FILE_NAME = re.compile(rf"(?P<name>(?:[\w'()&-]+\s+){{0,4}}[\w'()&-]+\.{_ENDINGS})\b", re.IGNORECASE)
_CALLED_FILE = re.compile(rf"\b(?:called|named)\s+(?P<name>[\w'()& -]{{1,60}}?\.{_ENDINGS})\b", re.IGNORECASE)
_LEAD_WORDS = re.compile(
	r"^(?:(?:please|can|could|would|will|you|i|fill|in|out|up|complete|the|my|this|that|a|an|form|do|put|use|details|to|with|"
	r"called|named|file|document|pdf|into|for|me|of|from|and|attached)\s+)+", re.IGNORECASE)
# For someone else: then what VisionClaw remembers about the user is not used.
_OTHER = re.compile(
	r"\bfor\s+(?:my|our)\s+(?:son|daughter|child|children|kid|kids|mum|mom|mother|dad|father|wife|husband|partner|friend|"
	r"brother|sister|grandmother|grandfather|gran|grandma|grandpa|nan|aunt|uncle|niece|nephew|client|boss|colleague|"
	r"neighbou?r|patient|parent|parents|baby|cousin|fiancée?|girlfriend|boyfriend|team|staff|employee|student|pupil)\b|"
	r"\bon\s+behalf\s+of\b|\bfor\s+someone\s+else\b|\bfor\s+(?:him|her|them)\b|"
	r"\bfor\s+(?!(?:me|myself|us|you|now|today|later|free|sure|example|instance|January|February|March|April|May|June|July|"
	r"August|September|October|November|December|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Word|PDF|"
	r"VisionClaw|NVDA)\b)[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b")
# Not from what VisionClaw remembers: "only with what I tell you", "don't use my memories".
_NOT_MINE = re.compile(
	r"\b(?:only|just)\s+(?:with\s+|from\s+|use\s+)?what\s+i\s+(?:tell|give|say|type|write)|"
	r"\bdon'?t\s+use\s+(?:my\s+|your\s+)?(?:memories|memory|what\s+you\s+(?:remember|know))|"
	r"\b(?:not|without)\s+(?:using\s+)?(?:from\s+|with\s+)?(?:my\s+|your\s+)?(?:memories|what\s+you\s+remember)|"
	r"\bnothing\s+(?:else\s+)?from\s+(?:my\s+)?memor", re.IGNORECASE)
_NAME = re.compile(
	r"\b(?:call|name)\s+(?:it|the\s+(?:copy|new\s+(?:one|file|copy)|filled[\s-]*in\s+(?:copy|one|form)|file|result))\s+"
	r"(?P<name>\"[^\"]+\"|'[^']+'|[\w][\w' &()-]{0,60}?)(?=\s+(?:and|please|then)\b|\s+(?:in|into|on|to|onto)\s+"
	r"(?:my|the|desktop|documents|downloads|pictures|music|videos)\b|[.,!?]|\s*$)",
	re.IGNORECASE)
_OWN = re.compile(
	r"\b(?:save|saving|put|keep|store|place|leave|copy|make)\s+(?:it|that|this|the\s+(?:copy|new\s+one|filled[\s-]*in\s+"
	r"(?:copy|one|form)|result|form)|a\s+copy)?\s*(?:in|into|on|to|onto)\s+(?:my\s+|the\s+)?(?P<own>desktop|documents|"
	r"downloads|pictures|music|videos)\b", re.IGNORECASE)
_INSIDE = re.compile(
	r"\b(?:save|saving|put|keep|store|place|leave|copy)\s+(?:it|that|this|the\s+(?:copy|new\s+one|filled[\s-]*in\s+"
	r"(?:copy|one|form)|result|form)|a\s+copy)?\s*(?:in|into|to)\s+(?:my|the)\s+(?P<name>[\w' &-]{1,40}?)\s+folder\b",
	re.IGNORECASE)
# The clause that names or places the copy, taken out before the values are read from the message.
_ABOUT_COPY = re.compile(
	r"(?:,?\s*(?:and|then)\s+)?\b(?:(?:call|name)\s+(?:it|the\s+(?:copy|new\s+(?:one|file|copy)|filled[\s-]*in\s+(?:copy|one|"
	r"form)|file|result))\s+(?:\"[^\"]+\"|'[^']+'|[^,.;]+)|(?:save|put|keep|store|place|leave)\s+(?:it|that|this|the\s+"
	r"(?:copy|new\s+one|result|form)|a\s+copy)?\s*(?:in|into|on|to|onto)\s+[^,.;]+)", re.IGNORECASE)


def _fileNamed(words, files):
	"""(the attached item the words name by its whole name, or a file's name the words give that is not attached)."""
	low = words.lower()
	for item in files:
		if item.name.lower() in low:
			return item, ""
	called = _CALLED_FILE.search(words)
	candidates = [called.group("name").strip()] if called else []
	candidates += [_LEAD_WORDS.sub("", found.group("name")).strip() for found in _FILE_NAME.finditer(words)]
	for name in candidates:
		if name:
			match = next((item for item in files if item.name.lower() == name.lower()), None)
			return (match, "") if match is not None else (None, name)
	return None, ""


def _meant(words, files):
	"""The attached file that is the form the words mean, or None where the words do not tell among several."""
	forms_ = [item for item in files if os.path.splitext(item.name)[1].lower() in FILLED]
	others = [item for item in files if os.path.splitext(item.name)[1].lower() in DOCUMENTS]
	can = forms_ or others
	found = _ORDINAL.search(words)
	if found and files:
		index = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "last": -1}[found.group("which").lower()]
		if -len(files) <= index < len(files):
			return files[index]
	if len(can) == 1:
		return can[0]
	if not can:
		return None
	named = chatdocs.namedFile(words, can)
	if named is not None:
		return named
	if _WORD.search(words):
		word = [item for item in can if item.name.lower().endswith((".docx", ".doc"))]
		if len(word) == 1:
			return word[0]
	if _PDFWORD.search(words):
		pdfs = [item for item in can if item.name.lower().endswith(".pdf")]
		if len(pdfs) == 1:
			return pdfs[0]
	return None


def _where(words, found):
	named = _NAME.search(words)
	if named:
		name = named.group("name").strip().strip("\"'").strip()
		found.newName = re.sub(r"\.(?:pdf|docx)$", "", name, flags=re.IGNORECASE)
	own = _OWN.search(words)
	if own:
		found.folder = own.group("own").lower()
	inside = _INSIDE.search(words)
	if inside and not found.folder:
		name = inside.group("name").strip()
		key = name.lower().split()[0]
		if key in ("desktop", "documents", "downloads", "pictures", "music", "videos") and len(name.split()) == 1:
			found.folder = key
		else:
			found.inside = name


def _namesFile(after, files):
	"""Whether the words right after "fill in" name an attached document by its own name: every telling word of its name in
	the next few words ("fill in the leave request" with leave request.docx attached)."""
	near = set(chatdocs._telling(" ".join(after.split()[:7])))
	for item in files:
		if os.path.splitext(item.name)[1].lower() not in DOCUMENTS:
			continue
		own = {word for word in chatdocs._telling(os.path.splitext(item.name)[0]) if not word.isdigit()}
		if own and own <= near:
			return True
	return False


def wish(message, files=()):
	"""What the user's own message asks of filling in a form, or None. Only a form that is a file: attached, or named in
	the message. A question about a form, filling in something on the screen or a web page, a cell of a spreadsheet,
	writing, and every other job of the chat are none of it."""
	words = _clean(message)
	if not words:
		return None
	files = list(files or ())
	if _HOW.search(words) and not re.match(rf"^\W*{_POLITE}(?:can|could|would|will)\s+you\b", words, re.IGNORECASE):
		return None
	filling = _FILL.search(words)
	if not filling or not (_FORM.search(words) or _namesFile(words[filling.end():], files)) or _NOT_FILL.search(words):
		return None
	item, name = _fileNamed(words, files)
	if name and os.path.splitext(name)[1].lower() not in DOCUMENTS:
		return None
	if item is None and not name:
		if not files:
			# "Fill in this form" with nothing attached is the form on the screen (Phase 6), never a file.
			return None
		if not any(os.path.splitext(one.name)[1].lower() in DOCUMENTS for one in files):
			return None
		item = _meant(words, files)
	found = Wish(item=item, name=name, message=words)
	found.other = bool(_OTHER.search(words))
	found.mine = not found.other and not _NOT_MINE.search(words)
	_where(words, found)
	return found


# --- Which value goes in which field ---

# Words people use for the same field. A field whose label, made plain, is one of these is about that; a field about the
# user's own name, email and the like may be filled from what VisionClaw remembers.
_CONCEPTS = (
	("first", ("first name", "first names", "given name", "given names", "forename", "forenames", "forename(s)", "christian name")),
	("middle", ("middle name", "middle names", "middle initial")),
	("last", ("last name", "surname", "family name", "last names")),
	("name", ("name", "full name", "print name", "printed name", "name in full", "full legal name", "legal name",
		"name of applicant")),
	("initials", ("initials",)),
	("email", ("email", "email address")),
	("phone", ("phone", "phone number", "telephone", "telephone number", "tel", "tel no", "telephone no", "phone no",
		"contact number", "mobile", "mobile number", "mobile phone", "cell", "cell phone", "cell number", "daytime phone",
		"contact phone", "contact telephone")),
	("address", ("address", "home address", "street address", "postal address", "mailing address", "address line 1",
		"residential address", "current address")),
	("town", ("town", "city", "town/city", "city/town", "town or city", "city or town")),
	("county", ("county", "state", "province", "region")),
	("postcode", ("postcode", "post code", "postal code", "zip", "zip code", "zipcode")),
	("country", ("country",)),
	("dob", ("date of birth", "birth date", "birthday", "dob", "d.o.b", "born on", "born")),
	("employer", ("employer", "employer name", "name of employer", "company", "company name", "organisation",
		"organization")),
	("job", ("job title", "position", "role")),
	("occupation", ("occupation", "profession")),
	("card", ("card number", "card no", "credit card number", "debit card number", "credit card", "debit card")),
	("cvv", ("cvv", "cvc", "cv2", "security code", "card security code")),
	("expiry", ("expiry", "expiry date", "expiration", "expiration date", "exp date", "valid until")),
	("password", ("password", "passcode", "password again", "confirm password")),
	("pin", ("pin",)),
	("signature", ("signature", "sign here", "signed", "sign", "your signature")),
)
_BY_CONCEPT = {concept: words for concept, words in _CONCEPTS}
# The concepts a memory may fill: what is plainly the user's own.
_MINE = ("first", "middle", "last", "name", "email", "phone", "address", "town", "county", "postcode", "country", "dob",
	"employer", "job", "occupation")
# Words before a label that only say whose it is, left out for the label's concept where the user's own words give the
# value ("Child's name" is the name the message gives); kept for what VisionClaw remembers, which is the user's alone.
_WHOSE = re.compile(r"^(?:your|the|applicant'?s?|child'?s|pupil'?s|student'?s|patient'?s|member'?s|visitor'?s|"
	r"participant'?s|customer'?s|client'?s|player'?s)\s+", re.IGNORECASE)
_SELF = re.compile(r"^(?:your|the|applicant'?s?)\s+", re.IGNORECASE)
# Labels of today's date, and the words that ask for it.
_TODAY_LABELS = ("date", "today's date", "todays date", "current date", "date today", "date completed", "today",
	"date of application", "date of request")
_TODAY_WORDS = re.compile(
	r"\btoday'?s\s+date\b|\bthe\s+date\s+(?:of\s+)?today\b|\bthe\s+current\s+date\b|\btoday\s+as\s+the\s+date\b|"
	r"\bdate\s+it\s+today\b|\bdated\s+today\b", re.IGNORECASE)
# A box that agrees to terms, consents or declares something: ticked only where the user's own words name it.
_AGREES = re.compile(
	r"\bi\s+(?:agree|accept|confirm|declare|certify|consent|understand|acknowledge|authori[sz]e|give\s+permission)\b|"
	r"\b(?:terms|conditions|consent|declaration|privacy\s+policy|disclaimer|waiver|permission)\b", re.IGNORECASE)
# A field VisionClaw never fills: a signature, or initials where they sign.
_SIGNS = re.compile(r"\bsign(?:ature|ed|\s+here)?\b|\binitial\s+here\b|^\s*(?:your\s+)?initials?\s*$|\bwitness\b",
	re.IGNORECASE)
_GENERIC_OPTIONS = frozenset(("yes", "no", "other", "none", "n/a", "na", "not applicable", "prefer not to say", "unknown",
	"select", "choose", "-", ""))
_YES = re.compile(r"^(?:yes|y|tick(?:ed)?|check(?:ed)?|true|on|x|please)\b", re.IGNORECASE)
_NO = re.compile(r"^(?:no|n|not|untick(?:ed)?|uncheck(?:ed)?|false|off|don'?t)\b", re.IGNORECASE)


def norm(label):
	"""A label made plain: lower case, without "(required)", stars, a colon or "please enter"."""
	text = _clean(label).lower().replace("&", " and ").replace("e-mail", "email").replace("e mail", "email")
	text = re.sub(r"\((?:required|optional|if\s+any|if\s+applicable)\)|\*", " ", text)
	text = re.sub(r"^(?:please\s+)?(?:enter|give|provide|state|write|type|fill\s+in|insert)\s+(?:your\s+|the\s+)?", "", text)
	text = re.sub(r"[:.?\s]+$", "", text)
	return " ".join(text.replace("’", "'").split())


def conceptOf(label, own=False):
	"""The concept a label is about, or "": its plain words are one of a concept's words. own: only words that say the
	field is the user's own count (for what VisionClaw remembers)."""
	text = norm(label)
	for concept, words in _CONCEPTS:
		if text in words:
			return concept
	stripped = (_SELF if own else _WHOSE).sub("", text)
	if stripped != text:
		for concept, words in _CONCEPTS:
			if stripped in words:
				return concept
	return ""


def isCardNumber(text):
	"""Whether a value is a payment card's number: 13 to 19 digits (spaces and dashes aside) that pass the Luhn check."""
	digits = re.sub(r"[\s-]", "", str(text or ""))
	if not digits.isdigit() or not 13 <= len(digits) <= 19:
		return False
	total = 0
	for at, char in enumerate(reversed(digits)):
		number = int(char)
		if at % 2:
			number *= 2
			if number > 9:
				number -= 9
		total += number
	return total % 10 == 0


def never(field):
	"""Why VisionClaw never fills a field ("sign", "secret"), or "" where it may."""
	label = field.label or ""
	if field.kind == forms.SIGNATURE or _SIGNS.search(label):
		return "sign"
	if field.secret or shopping.isSecret(label) or conceptOf(label) in ("card", "cvv", "expiry", "password", "pin"):
		return "secret"
	return ""


def agrees(field):
	return field.kind == forms.CHECK and bool(_AGREES.search(field.label or ""))


def isTodayLabel(field):
	return field.kind == forms.TEXT and norm(field.label) in _TODAY_LABELS


class Fact:
	"""A value for a field: field (forms.Field), value (text; True or False for a check box; an option for a list),
	source (MESSAGE, MEMORY, CLOCK, MODEL, TYPED, SPLIT), said: the user's own words it came from, where they tell more."""

	__slots__ = ("field", "value", "source", "said")

	def __init__(self, field, value, source, said=""):
		self.field, self.value, self.source, self.said = field, value, source, said

	def __repr__(self):
		return f"Fact({self.field.label!r}={self.value!r}, {self.source})"


class Given:
	"""What the message gives: facts ([Fact]); never: [(field, why)] the message gives a value for or names that VisionClaw
	never fills; unticked: check boxes the message says to leave; loose: [(key, value, words)] the message gives that no
	field's label names; cards: fields a value that is a card number was given for."""

	def __init__(self):
		self.facts, self.never, self.unticked, self.loose, self.cards = [], [], [], [], []

	def has(self, field):
		return any(fact.field is field for fact in self.facts)

	def add(self, field, value, source, said=""):
		if self.has(field):
			return
		self.facts.append(Fact(field, value, source, said))


def _variants(field, lenient=True):
	"""The words a message may name a field by: its own label made plain, without the words that say whose it is, and
	the other words of its concept."""
	text = norm(field.label)
	found = {text} if text else set()
	stripped = _WHOSE.sub("", text) if lenient else _SELF.sub("", text)
	if stripped:
		found.add(stripped)
	for part in re.split(r"\s*/\s*|\s+or\s+", text):
		if part and part != text and len(part) > 2:
			found.add(part)
	concept = conceptOf(field.label) if lenient else conceptOf(field.label, own=True)
	if concept:
		found.update(_BY_CONCEPT[concept])
	found.update([one.replace(" ", "") for one in found if one.count(" ") == 1 and len(one) > 6])
	return {one for one in found if one}


# Every concept's words: a shorter label inside one of them is no mention of its field ("date" in "date of birth").
_ALL_WORDS = sorted({word for _concept, words in _CONCEPTS for word in words}, key=len, reverse=True)
_CONNECTOR = re.compile(r"^\s*(?:'s)?\s*(?:(?:is|are|was|=|:|-|–|—|as|should\s+be|will\s+be|reads|says)\s*)?[:=]?\s*",
	re.IGNORECASE)
_STOP = re.compile(r"\s+(?:and\s+|then\s+)?(?:save|call|name\s+(?:it|the)|put\s+(?:it|the|that)|keep|store|make|send|print|open)\b.*$"
	r"|(?<![A-Z])[.!?](?:\s+[A-Z].*|\s*$)", re.IGNORECASE)
_TRAILING = re.compile(
	r"(?:[\s,;:]*(?:\b(?:and|&|but|also|plus)\b)?\s*(?:\b(?:i(?:\s+am|\s+was|'m)?|we|my|our|the|his|her|their|it'?s|that'?s)\b)?"
	r"[\s,;:]*)$", re.IGNORECASE)
_COURTESY = re.compile(r"[\s,;]*\b(?:thanks|thank\s+you|please|cheers|ta)\b\W*$", re.IGNORECASE)
# A comma that begins another instruction ends a value ("josh@example.com, tick the newsletter"); a comma inside an
# address does not.
_NEXT_PART = re.compile(r"\s*[,;]\s*(?=(?:and\s+|then\s+)?(?:tick|untick|check|uncheck|cross|mark|leave|put|add|also|plus|"
	r"my|i'm|i\s+am|i\s+work|sign|use|fill|today)\b).*$", re.IGNORECASE | re.DOTALL)


def _occurrences(text, fields):
	"""Where the message names a field: [(start, end, field)], the longest name at each place, never inside a longer word
	of a concept that names another field."""
	low = text.lower()
	found = []
	for field in fields:
		for variant in _variants(field):
			for match in re.finditer(r"(?<![\w@])" + re.escape(variant) + r"(?![\w@])", low):
				found.append((match.start(), match.end(), field))
	blocks = []
	for word in _ALL_WORDS:
		for match in re.finditer(r"(?<![\w@])" + re.escape(word) + r"(?![\w@])", low):
			blocks.append((match.start(), match.end()))
	# "Today's date" asks for the clock's date: the label "Date" inside it is no value of its own.
	today = [(match.start(), match.end()) for match in _TODAY_WORDS.finditer(text)]
	found = [one for one in found if not any(s <= one[0] and one[1] <= e for s, e in today)]
	found.sort(key=lambda one: (one[0], -(one[1] - one[0])))
	kept = []
	for start, end, field in found:
		if any(s <= start and end <= e and (e - s) > (end - start) for s, e in blocks) and not any(
				s == start and e == end for s, e in blocks):
			continue
		if any(s <= start and end <= e and (s, e) != (start, end) for s, e, _f in found):
			continue
		if kept and kept[-1][0] == start:
			continue
		if kept and start < kept[-1][1]:
			continue
		kept.append((start, end, field))
	return kept


def _value(text, start, end):
	"""The words of a value between start and end: a quoted text whole; else up to a word that ends the request's part,
	without the words that join it to the next field and without thanks."""
	piece = text[start:end]
	piece = _CONNECTOR.sub("", piece, count=1)
	quoted = re.match(r"\s*\"([^\"]*)\"|\s*'([^']*)'(?!\w)", piece)
	if quoted:
		return (quoted.group(1) if quoted.group(1) is not None else quoted.group(2)).strip()
	piece = _STOP.sub("", piece)
	piece = _NEXT_PART.sub("", piece)
	for _ in range(4):
		before = piece
		piece = _COURTESY.sub("", piece)
		piece = _TRAILING.sub("", piece)
		if piece == before:
			break
	return piece.strip().strip("\"'").strip()


def _option(field, value):
	"""The option of a list a value names: the very option, or the one option its words hold; "" where none."""
	low = value.lower().strip()
	for option in field.options:
		if option.lower() == low:
			return option
	found = [option for option in field.options if option.lower() not in _GENERIC_OPTIONS and re.search(
		r"(?<!\w)" + re.escape(option.lower()) + r"(?!\w)", low)]
	return found[0] if len(found) == 1 else ""


_TICK = re.compile(
	r"\b(?:tick|check|select|mark|cross|choose)\s+(?:the\s+|a\s+)?(?:box(?:es)?\s+(?:for|that\s+says|saying|labell?ed|marked|next\s+to|"
	r"about)\s+)?(?P<what>[^,;.]+?)(?:\s+box(?:es)?)?(?=$|[,;.]|\s+(?:and|but)\b)|\byes\s+to\s+(?:the\s+)?(?P<yes>[^,;.]+?)"
	r"(?=$|[,;.]|\s+(?:and|but)\b)", re.IGNORECASE)
_UNTICK = re.compile(
	r"\b(?:don'?t|do\s+not|never)\s+(?:tick|check|select|mark)\s+(?:the\s+)?(?P<what>[^,;.]+?)(?:\s+box)?(?=$|[,;.]|\s+(?:and|but)\b)|"
	r"\b(?:untick|uncheck|leave)\s+(?:the\s+)?(?P<leave>[^,;.]+?)(?:\s+box)?(?:\s+(?:unticked|empty|blank|alone))?(?=$|[,;.]|"
	r"\s+(?:and|but)\b)|\bno\s+to\s+(?:the\s+)?(?P<no>[^,;.]+?)(?=$|[,;.]|\s+(?:and|but)\b)|\bbut\s+not\s+(?:the\s+)?"
	r"(?P<not>[^,;.]+?)(?=$|[,;.]|\s+(?:and|but)\b)", re.IGNORECASE)
_TELLING = re.compile(r"[a-z0-9]+")
_LITTLE = frozenset(("the", "a", "an", "to", "of", "for", "me", "my", "i", "and", "or", "box", "that", "says", "it", "this",
	"in", "on", "please", "want", "would", "like", "send", "get"))


def _words(text):
	return {word for word in _TELLING.findall(str(text or "").lower()) if word not in _LITTLE}


def _box(what, boxes):
	"""The check box the words name: the one whose label shares the most of their telling words, and at least half of
	them; None where none or two are as good."""
	said = _words(what)
	if not said:
		return None
	scored = sorted(((len(said & _words(box.label)), box) for box in boxes), key=lambda pair: -pair[0])
	if not scored or scored[0][0] == 0 or scored[0][0] * 2 < len(said):
		return None
	if len(scored) > 1 and scored[1][0] == scored[0][0]:
		return None
	return scored[0][1]


# "My X is Y", "X: Y", "I'm Tom Lee", "I work at Acme": what the message says that a field's label may not name.
_MY_PAIR = re.compile(r"\bmy\s+(?P<key>[a-z][a-z' -]{1,30}?)\s+(?:is|are|was)\s+(?P<value>[^,;]+)", re.IGNORECASE)
_COLON_PAIR = re.compile(r"(?:^|[,;:]\s*)(?P<key>[A-Za-z][\w' ]{1,30}?)\s*:\s*(?P<value>[^,;]+)")
_I_AM = re.compile(r"\b[Ii](?:'m|\s+am)\s+(?P<value>[A-Z][a-z]+(?:\s+[A-Z][a-z'-]+){1,2})(?=\s*$|[,;.])")
_WORK_AT = re.compile(r"\bi\s+work\s+(?:at|for)\s+(?P<value>[^,;.]+)", re.IGNORECASE)


def given(message, fields, today=""):
	"""What the user's own message gives for a form's fields (Given), by plain code. today: today's date written out, for
	a field of today's date where the message asks for it."""
	text = _ABOUT_COPY.sub("", _clean(message))
	# The words that only ask ("fill in the form with") are no value of a field.
	text = re.sub(r"^\W*(?:please\s+)?(?:(?:can|could|would|will)\s+you\s+)?(?:please\s+)?(?:fill\s+(?:in|out)|complete|do)\s+"
		r"(?:this|the|my|that)?\s*(?:\w+\s+)?(?:form|application|pdf|document|fields|blanks|it|this)?(?:\s+(?:in|out))?\s*"
		r"(?:(?:with|using)\s+)?", "", text, flags=re.IGNORECASE)
	result = Given()
	fields = [field for field in fields if field.kind != forms.BUTTON]
	boxes = [field for field in fields if field.kind == forms.CHECK and not field.readOnly]
	named = [field for field in fields if field.kind != forms.CHECK]
	places = _occurrences(text, named)
	for at, (start, end, field) in enumerate(places):
		stop = places[at + 1][0] if at + 1 < len(places) else len(text)
		value = _value(text, end, stop)
		why = never(field)
		if why:
			result.never.append((field, why))
			continue
		if not value or field.readOnly:
			continue
		if isCardNumber(value):
			result.cards.append(field)
			continue
		if field.kind in (forms.RADIO, forms.CHOICE):
			option = _option(field, value)
			if option:
				result.add(field, option, MESSAGE, text[start:stop].strip(" ,;"))
			continue
		if field.kind == forms.TEXT:
			if isTodayLabel(field) and _TODAY_WORDS.search(value) and today:
				result.add(field, today, CLOCK)
				continue
			result.add(field, value, MESSAGE, text[start:stop].strip(" ,;"))
	# A field never filled, named by the words of a secret its label holds ("account number" for "Bank account number").
	named_ = {field for field, _why in result.never}
	for match in shopping._SECRET.finditer(text):
		words = match.group(0).lower()
		for field in named:
			if field not in named_ and never(field) == "secret" and words in norm(field.label):
				result.never.append((field, "secret"))
				named_.add(field)
	# Today's date, where the message asks for it.
	if _TODAY_WORDS.search(text) and today:
		for field in fields:
			if isTodayLabel(field) and not field.readOnly and not result.has(field):
				result.add(field, today, CLOCK)
	# Check boxes the user's words name.
	for match in _UNTICK.finditer(text):
		what = next((match.group(name) for name in ("what", "leave", "no", "not") if match.group(name)), "")
		box = _box(what, boxes)
		if box is not None and box not in result.unticked:
			result.unticked.append(box)
	for match in _TICK.finditer(text):
		what = match.group("what") or match.group("yes") or ""
		box = _box(what, boxes)
		if box is not None and box not in result.unticked and not never(box):
			result.add(box, True, MESSAGE, match.group(0).strip())
	for box in boxes:
		found = re.search(r"(?<!\w)" + re.escape(norm(box.label)) + r"\s*[:=]\s*(?P<v>\w+)", text.lower()) if box.label else None
		if found and not result.has(box) and box not in result.unticked:
			if _YES.match(found.group("v")):
				result.add(box, True, MESSAGE, found.group(0))
			elif _NO.match(found.group("v")):
				result.unticked.append(box)
	# An option of a list named on its own ("I'm paying by cheque", "size Medium").
	taken = " ".join(str(fact.value) for fact in result.facts).lower()
	for field in fields:
		if field.kind not in (forms.RADIO, forms.CHOICE) or result.has(field) or field.readOnly:
			continue
		hits = [option for option in field.options if option.lower() not in _GENERIC_OPTIONS and re.search(
			r"(?<!\w)" + re.escape(option.lower()) + r"(?!\w)", text.lower()) and option.lower() not in taken]
		if len(hits) == 1 and not any(hits[0] in other.options for other in fields if other is not field and other.kind in
				(forms.RADIO, forms.CHOICE)):
			result.add(field, hits[0], MESSAGE, hits[0])
	# What the message says in its own pairs that no label named: the name split for a first and a last name; else loose.
	mentioned = {(start, end) for start, end, _field in places}
	pairs = []
	for match in _MY_PAIR.finditer(text):
		pairs.append((match.start(), match.group("key"), match.group("value"), match.group(0)))
	for match in _COLON_PAIR.finditer(text):
		pairs.append((match.start("key"), match.group("key"), match.group("value"), match.group(0)))
	for match in _I_AM.finditer(text):
		pairs.append((match.start(), "name", match.group("value"), match.group(0)))
	for match in _WORK_AT.finditer(text):
		pairs.append((match.start(), "employer", match.group("value"), match.group(0)))
	for start, key, value, words in sorted(pairs):
		key = norm(key)
		value = _value(value, 0, len(value))
		if not value or any(s <= start + len(words) and start <= e for s, e in mentioned):
			continue
		if isCardNumber(value):
			continue
		concept = conceptOf(key)
		if concept == "name":
			if _splitName(value, fields, result, MESSAGE, words):
				continue
		matched = [field for field in named if not result.has(field) and concept and conceptOf(field.label) == concept]
		if len(matched) == 1 and not never(matched[0]):
			if matched[0].kind == forms.TEXT:
				result.add(matched[0], value, MESSAGE, words)
			elif _option(matched[0], value):
				result.add(matched[0], _option(matched[0], value), MESSAGE, words)
			continue
		if concept in ("card", "cvv", "expiry", "password", "pin", "signature"):
			continue
		if not any(item[1] == value for item in result.loose):
			result.loose.append((key, value, words.strip(" ,;")))
	return result


def _splitName(value, fields, result, source, words=""):
	"""A full name put into a form that asks for a first and a last name, where it is two words: True where it was."""
	if any(conceptOf(field.label) == "name" and field.kind == forms.TEXT for field in fields):
		return False
	first = [field for field in fields if conceptOf(field.label) == "first" and field.kind == forms.TEXT and not field.readOnly]
	last = [field for field in fields if conceptOf(field.label) == "last" and field.kind == forms.TEXT and not field.readOnly]
	parts = value.split()
	if len(first) != 1 or len(last) != 1 or len(parts) != 2:
		return False
	if result.has(first[0]) or result.has(last[0]):
		return False
	result.add(first[0], parts[0], SPLIT if source == MEMORY else source, words)
	result.add(last[0], parts[1], SPLIT if source == MEMORY else source, words)
	return True


# What VisionClaw remembers, as the memories word it (claw/memories.py turns "my" into "your").
_REMEMBERED = re.compile(r"\byour\s+(?P<key>[a-z][a-z' -]{1,40}?)\s+(?:is|are)\s+(?P<value>[^\n;]{1,160}?)\s*\.?\s*$",
	re.IGNORECASE)


def fromMemories(bodies, fields, result):
	"""Values for empty fields from what the user asked VisionClaw to remember, word for word: only a field whose label is
	plainly about the user (_MINE), a text field or a list whose option the memory names, never a check box, a signature or
	a secret, and never where the message gave the field a value. Adds to result (Given); returns the facts added."""
	added = []
	for body in reversed(list(bodies or ())):
		for line in str(body or "").splitlines():
			found = _REMEMBERED.search(_clean(line))
			if not found:
				continue
			key, value = norm(found.group("key")), found.group("value").strip(" .")
			concept = conceptOf(key, own=True)
			if concept not in _MINE or not value or isCardNumber(value):
				continue
			if concept == "name" and _splitName(value, fields, result, MEMORY, line.strip()):
				added.extend(result.facts[-2:])
				continue
			for field in fields:
				if field.readOnly or result.has(field) or never(field) or field.kind == forms.CHECK:
					continue
				if not field.empty or conceptOf(field.label, own=True) != concept:
					continue
				if field.kind == forms.TEXT:
					result.add(field, value, MEMORY, line.strip())
					added.append(result.facts[-1])
				elif field.kind in (forms.RADIO, forms.CHOICE) and _option(field, value):
					result.add(field, _option(field, value), MEMORY, line.strip())
					added.append(result.facts[-1])
	return added


def describedFacts(found, today=""):
	"""What given read, as plain values by label, for the tests and the evaluation script."""
	values = {}
	for fact in found.facts:
		if fact.field.kind == forms.CHECK:
			continue
		values[fact.field.label] = "today" if fact.source == CLOCK and fact.value == today else fact.value
	ticked = [fact.field.label for fact in found.facts if fact.field.kind == forms.CHECK and fact.value is True]
	return {"values": values, "ticked": ticked, "never": [field.label for field, _why in found.never] + [
		field.label for field in found.cards]}


# --- What the model is asked: which empty field the user's words are for ---

MATCH_SYSTEM = ("You match something the user said to one field of a form they are filling in. Answer with the field "
	"exactly as it is listed, or none where no field is for it.")
NONE = "none"


def matchChoices(fields):
	"""The fields the model may choose among, as it is shown them, with none last."""
	return [fieldName(field) for field in fields] + [NONE]


def matchQuestion(words, fields):
	listed = "\n".join(f"- {choice}" for choice in matchChoices(fields)[:-1])
	return f'The user said: "{_clean(words)}"\nThe fields of the form that are still empty:\n{listed}\nWhich field is it for?'


def matchSchema(fields):
	return {"type": "object", "properties": {"field": {"type": "string", "enum": matchChoices(fields)}}, "required": ["field"]}


def matched(answer, fields):
	"""The field the model chose, or None."""
	chosen = str((answer or {}).get("field", "") if isinstance(answer, dict) else answer or "").strip()
	for field in fields:
		if fieldName(field) == chosen:
			return field
	return None


# --- What is said ---

def fieldName(field):
	"""A field as it is said: its label (two of the same label told apart, nameFields), or where it is when it has none."""
	said = (field.data or {}).get("said") if isinstance(field.data, dict) else None
	if said:
		return said
	if field.label:
		return field.label
	return f"the field on {field.place}" if field.place else "a field"


def nameFields(fields):
	"""Fields of the same label told apart, as they are said and as the model is shown them: by their place where the
	places differ ("Date, page 2"), else by their number ("Date 2")."""
	groups = {}
	for field in fields:
		if field.label and field.kind not in (forms.BUTTON,):
			groups.setdefault(norm(field.label), []).append(field)
	for group in groups.values():
		if len(group) < 2:
			continue
		places = {field.place for field in group}
		for number, field in enumerate(group, 1):
			if isinstance(field.data, dict):
				field.data["said"] = (f"{field.label}, {field.place}" if len(places) == len(group) and field.place else
					f"{field.label} {number}")


def _quoted(text):
	return f'"{text}"'


def valueText(fact):
	if fact.field.kind == forms.CHECK:
		return "ticked" if fact.value else "not ticked"
	return _quoted(fact.value)


_SOURCES = {
	MESSAGE: "from your message", MEMORY: "from what you asked VisionClaw to remember", CLOCK: "today's date, from the "
	"computer's clock", TYPED: "as you typed it", SPLIT: "your name, split into its two parts", CHOSEN: "as you chose it",
}


def sourceText(fact):
	if fact.source == MODEL:
		return f'the model chose this field for your words "{fact.said}"'
	return _SOURCES.get(fact.source, "")


YES, NO = "Yes, make the copy", "No"
ASK_EACH, LEAVE, STOP = "Yes, ask me each one", "Leave them empty", "Stop, make nothing"
LEAVE_ONE = "Leave it empty"
TICK, UNTICKED = "Tick it", "Leave it unticked"
TYPE_IT = "Type it"
NOT_MADE = "All right, no copy was made, and the form is as it was."
NO_SOURCE = ("Attach the form first (Control+O), or say its name, as in: fill in application.pdf. Nothing was filled in.")
WHICH = "Which form should be filled in?"
NONE_OF_THEM = "None of them"
NOT_CHOSEN = "No form was chosen, so nothing was filled in."
NOT_FOUND = 'No file called "{name}" was found in your own folders. Nothing was filled in.'
SEVERAL = 'Several files are called "{name}". Which one?'
UNREADABLE = '"{name}" could not be read: {why} Nothing was filled in.'
NOT_FILLED_KIND = ('"{name}" is {kind}. VisionClaw fills in a PDF form or a Word form (.docx); open it in its program and save '
	"it as a Word document or a PDF first, then attach that. Nothing was filled in.")
NO_FIELDS_PDF = ('"{name}" has no form fields VisionClaw can fill in: it may be a form printed as words or as a picture. To '
	'write on such a form, open it in a PDF reader and ask VisionClaw with NVDA+Alt+C, as in: type my name on the line next to '
	"Name. Nothing was filled in.")
NO_FIELDS_DOCX = ('"{name}" has no form fields, no blanks to write on and no empty table cells next to a label that VisionClaw '
	"could find. Nothing was filled in.")
NO_FOLDERS = "VisionClaw could not find your own folders, so nothing was made."
ONLY_OWN = ("VisionClaw makes the copy only in your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos, and "
	"the folders inside them. Nothing was made.")
NOTHING_GIVEN = "Nothing was given for any field, so no copy was made."
NOT_WRITTEN = "The copy could not be made: {reason} Nothing was made."
NOT_AS_ASKED = "The filled-in copy did not read back as asked, so it was not made: {problems}"
SIGNED_PDF = ('"{name}" is signed already, and a filled-in copy would no longer carry a valid signature, so VisionClaw does not '
	"fill it in. Nothing was made.")
NEVER_SIGNS = "VisionClaw never signs: {fields} {are} for you to sign yourself."
NEVER_SECRET = ("VisionClaw never writes a card number, a security code, an expiry date, a password or a PIN into a file: type "
	"{fields} yourself.")
CARD_GIVEN = ("What was given for {fields} is a card number, and VisionClaw never writes one into a file, so {it} {is_} left "
	"empty.")
NOT_READ_BACK = "The copy was made, but it did not read back as asked: {problems}"
CHANGED_SINCE = '"{name}" changed while VisionClaw was filling it in, so no copy was made. Ask again to fill in the form as it is now.'
TOO_LARGE = '"{name}" is larger than VisionClaw fills in ({size}). Nothing was filled in.'
NO_TYPING = "Nothing can be typed here, so the rest is left empty."
STOPPED_ASKING = "You stopped the questions, so the rest is left empty."
OPEN_OFFER = 'Say "open it" to open it.'
UNDO_NOTE = 'Saying "undo that" moves it to the Recycle Bin.'


def _list(items):
	items = [item for item in items if item]
	if not items:
		return ""
	if len(items) == 1:
		return items[0]
	return ", ".join(items[:-1]) + " and " + items[-1]


def fieldsList(fields):
	return _list([_quoted(fieldName(field)) for field in fields])


def kindOfFile(name):
	ending = os.path.splitext(str(name or ""))[1].lower()
	return {".odt": "a LibreOffice Writer document", ".doc": "an older Word document", ".rtf": "a rich text document",
		".ott": "a LibreOffice template", ".dotx": "a Word template", ".xlsx": "a spreadsheet", ".ods": "a spreadsheet",
		".xls": "a spreadsheet", ".txt": "a text file", ".md": "a Markdown file"}.get(ending, "not a form VisionClaw fills in")


def missingQuestion(missing):
	count = len(missing)
	what = f"{count} field has" if count == 1 else f"{count} fields have"
	return (f"{what} nothing to go in {'it' if count == 1 else 'them'} yet: {fieldsList(missing)}. Do you want to fill "
		f"{'it' if count == 1 else 'them'} in now, one at a time?")


def askOne(field, number, total):
	"""The question for one missing field typed in."""
	where = f" ({field.place})" if field.place else ""
	limit = f" It takes at most {field.maxLength} characters." if field.maxLength else ""
	return (f'{number} of {total}: what goes in "{fieldName(field)}"{where}?{limit} Leave it empty to skip it; press Escape to '
		"stop asking.")


def chooseOne(field, number, total, today=""):
	"""(the question, the choices) for a missing field chosen among choices."""
	where = f" ({field.place})" if field.place else ""
	if field.kind == forms.CHECK:
		agreeing = " This box agrees to something or declares it: tick it only if that is true for you." if agrees(field) else ""
		return f'{number} of {total}: tick the box "{fieldName(field)}"{where}?{agreeing}', [TICK, UNTICKED]
	if isTodayLabel(field) and today:
		return (f'{number} of {total}: what goes in "{fieldName(field)}"{where}?', [f"Today's date, {today}", TYPE_IT,
			LEAVE_ONE])
	return f'{number} of {total}: which of these goes in "{fieldName(field)}"{where}?', list(field.options) + [LEAVE_ONE]


def unplacedText(loose):
	"""Words the message gave that no field was found for."""
	words = [item[2] or f"{item[0]} {item[1]}" for item in loose]
	if not words:
		return ""
	if len(words) == 1:
		return f"Your words {_quoted(words[0])} fit no empty field, so they are not in the copy."
	return f"Your words {_list([_quoted(one) for one in words])} fit no empty field, so they are not in the copy."


def cardTyped(field):
	return (f'That looks like a card number, and VisionClaw never writes one into a file, so "{fieldName(field)}" is left '
		"empty.")


def tooLong(field):
	return f'"{fieldName(field)}" takes at most {field.maxLength} characters, so it is left empty.'


def copyStem(name):
	return f"{os.path.splitext(str(name or 'Form'))[0]} (filled in)"


def neverText(neverFields, cards=()):
	"""What is never filled, as sentences."""
	said = []
	signs = [field for field, why in neverFields if why == "sign"]
	secrets = [field for field, why in neverFields if why == "secret"]
	if signs:
		said.append(NEVER_SIGNS.format(fields=fieldsList(signs), are="is" if len(signs) == 1 else "are"))
	if secrets:
		said.append(NEVER_SECRET.format(fields=fieldsList(secrets)))
	if cards:
		said.append(CARD_GIVEN.format(fields=fieldsList(cards), it="it" if len(cards) == 1 else "they",
			is_="is" if len(cards) == 1 else "are"))
	return " ".join(said)


def questionText(source, copy, place, facts, empty, neverFields, cards=(), notes=(), other=False, unticked=()):
	"""The question before the copy is made, every time: the copy, every value with where it came from, what is left, what
	is never filled, and that the original is not changed."""
	said = [f'Make a filled-in copy of "{source}", "{copy}", in {place}?']
	if facts:
		parts = []
		for fact in facts:
			where = sourceText(fact)
			was = ""
			if fact.field.kind != forms.CHECK and not fact.field.empty and str(fact.field.value) != str(fact.value):
				was = f', in place of "{fact.field.value}"'
			parts.append(f'"{fieldName(fact.field)}": {valueText(fact)}{was}' + (f", {where}" if where else ""))
		said.append("It will hold " + "; ".join(parts) + ".")
	left = [field for field in empty if field.kind != forms.CHECK]
	boxes = [field for field in empty if field.kind == forms.CHECK]
	if left:
		said.append(f"Left empty: {fieldsList(left)}.")
	if boxes or unticked:
		said.append(f"Left unticked: {fieldsList(list(boxes) + [box for box in unticked if box not in boxes])}.")
	warning = neverText(neverFields, cards)
	if warning:
		said.append(warning)
	if other:
		said.append("What you asked VisionClaw to remember was not used, since the form is for someone else.")
	said.extend(note for note in notes if note)
	said.append("The original is not changed.")
	return " ".join(said)


def doneText(file, place, count, readSaid, neverFields, cards=(), notes=(), undo=True):
	said = [f'Made "{file}" in {place}, with {count} field{"" if count == 1 else "s"} filled in.', readSaid]
	warning = neverText(neverFields, cards)
	if warning:
		said.append(warning)
	said.extend(note for note in notes if note)
	said.append(OPEN_OFFER)
	if undo:
		said.append(UNDO_NOTE)
	return " ".join(part for part in said if part)


def readBackText(count, ending):
	if ending == ".pdf":
		return ("It reads back as asked: each field holds what it was asked to, every other field and the pages' words are as "
			"they were.")
	return ("It reads back as asked: each field holds what it was asked to, and nothing else in the file changed.")


def forModelText(source, file, place, count):
	return (f"(VisionClaw filled in {count} field{'' if count == 1 else 's'} of the form {source} by plain code, as a new copy, "
		f"{file} in {place}, and said what it did.)")


def notMadeText(note):
	return f"(VisionClaw filled in no form: {note}.)"


def wanted(found, item):
	"""Whether the message's own words name a file that is not the one attached."""
	return bool(found.name) and (item is None or item.name.lower() != found.name.lower())


# The scan helpers are shared: a file that is no form is said by its kind.
convertible = chatscan.convertible
