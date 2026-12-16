# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what looks like a secret is taken out of a text before the text is written to VisionClaw's log, a work
# sheet or a scratchpad: a password, a token, a key of a service, a card number, the key of NVDA Remote. The owner
# said on 2026-11-20, asked what the log should do with secrets that a script prints: "Hide it everywhere, say so."
# So the secret is replaced by [hidden], the place where it was written says that something was hidden, and nothing
# else is cut: the words around it stay as they are.
#
# This is a search for what looks like a secret, by plain rules. It prevents accidents; it is no promise that every
# secret is found, and it hides nothing from a model: only what is written to the disk goes through it.
# A rule here must be narrow. VisionClaw's log is full of the words "key" (of the keyboard) and "token" (of a model),
# of file names, of the SHA-256 of a model file: none of these is a secret, and a log with holes in it is of no use.
# So a word such as "password" hides what follows it only where that is written as a value (after = or quoted, or
# with digits, signs or capitals inside it), a long run of letters and digits is left where the text says it is a
# hash or where it is part of a path, and a bare "key" hides nothing.
#
# The idea of a scrubber for the log is SmallClaw's (XposeMarket, MIT: SECURITY-CHANGES.md); nothing of its code is
# here. Where NVDA Remote keeps its key was read from NVDA's source, release-2026.3.1, on 2026-11-20:
# source/config/configSpec.py ([remote] [[controlServer]] key) and source/_remoteClient/connectionInfo.py (the
# query "key" of an nvdaremote:// address). Read them again for a newer NVDA.
# Nothing here may raise. No NVDA dependencies.

import re

HIDDEN = "[hidden]"

# A value that is no secret although it follows a word such as "password": it only says whether there is one.
_NO_VALUE = frozenset((
	"none", "null", "nil", "empty", "blank", "unset", "missing", "required", "optional", "hidden", "protected",
	"true", "false", "yes", "no", "on", "off", "unknown", "redacted", "removed", "changed", "wrong", "correct",
	"incorrect", "invalid", "expired", "ok", "set", "edit", "field", "box", "prompt", "securestring", "string",
	"system.security.securestring", "pscredential", "undefined", "here", "there", "below", "above",
))

# Words after which a value is a secret. "key" alone is not among them: it is a key of the keyboard.
_NAMES = (
	r"pass(?:word|wd|phrase|code)s?|pwd|secrets?|client[-_ ]?secrets?|api[-_ ]?keys?|apikeys?|access[-_ ]?keys?|"
	r"secret[-_ ]?keys?|private[-_ ]?keys?|product[-_ ]?keys?|licen[cs]e[-_ ]?keys?|recovery[-_ ]?(?:keys?|codes?)|"
	r"(?:auth|access|refresh|bearer|session|api|id|security)[-_ ]?token|token|credentials?|connection[-_ ]?strings?|"
	r"sig(?:nature)?")
# "tokens", with an s, is left out on purpose: here it is nearly always how much a model may write (max_tokens).
# name = value, name: value, "name": "value", -Name value. The value is quoted, or runs to the next space, comma,
# semicolon, ampersand or bracket.
# An ampersand ends it only where another name=value follows, as in a web address.
_VALUE = (
	r"(?:\"(?P<dq>[^\"\n]{1,400})\"|'(?P<sq>[^'\n]{1,400})'|"
	r"(?P<bare>(?:[^\s,;&)\]}\"'<>]|&(?![A-Za-z_][A-Za-z0-9_]*=)){1,400}))")
_ASSIGNED = re.compile(
	rf"(?<![A-Za-z0-9])(?P<name>{_NAMES})(?P<close>[\"']?)(?P<sep>(?:\s+(?:is|was))?\s*[:=]\s*|\s+(?=[\"']))" + _VALUE,
	re.IGNORECASE)
# A parameter of a command, as PowerShell and other programs write it: -Password value, --token value, /p:value.
_PARAMETER = re.compile(
	rf"(?<![A-Za-z0-9])(?P<name>--?(?:{_NAMES}))(?P<sep>\s+|[:=])" + _VALUE, re.IGNORECASE)
# What PowerShell is handed to make a secure string from: the text right after the command.
_SECURE = re.compile(r"(?P<name>\bConvertTo-SecureString)(?P<sep>\s+(?:-String\s+)?)" + _VALUE, re.IGNORECASE)
# What a web address or a header carries.
_AUTHORIZATION = re.compile(
	r"(?P<name>\bAuthorization\b[\"']?\s*[:=]\s*[\"']?(?:(?:Bearer|Basic|Digest|Token|Negotiate|NTLM)\s+)?)"
	r"(?!(?:Bearer|Basic|Digest|Token|Negotiate|NTLM)\b)(?P<value>[A-Za-z0-9+/_.~=-]{6,})", re.IGNORECASE)
_BEARER = re.compile(r"(?P<name>\bBearer\s+)(?P<value>[A-Za-z0-9+/_.~=-]{16,})")
_IN_ADDRESS = re.compile(r"(?P<name>://[^\s/:@]{1,80}:)(?P<value>[^\s/@]{1,200})(?=@)")
# NVDA Remote: the key in an address, and the key kept in NVDA's configuration under [remote], [[controlServer]].
_REMOTE_ADDRESS = re.compile(r"(?P<name>\bnvdaremote://[^\s]*?[?&]key=)(?P<value>[^&\s\"'<>]+)", re.IGNORECASE)
# Only under the heading as NVDA's configuration writes it: "key" anywhere else is a key of the keyboard.
_REMOTE_CONFIG = re.compile(
	r"(?P<name>(?:\[\[\s*controlServer\s*\]\]|\[remote\])[^\0]{0,300}?(?<![A-Za-z0-9_])key[\"']?\s*=\s*[\"']?)"
	r"(?P<value>[^\s\"',;&\]})]+)", re.IGNORECASE)
# A private key written out.
_KEY_BLOCK = re.compile(
	r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.DOTALL)
# Tokens that say by their beginning what they are: GitHub, OpenAI and its like, Hugging Face, Amazon, Slack, Google,
# and a JSON Web Token.
_KNOWN = re.compile(
	r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{30,}|"
	r"(?:AKIA|ASIA)[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}|"
	r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b")
# A long run of hexadecimal digits, and a long run of letters, digits and the signs of base64.
_HEX = re.compile(r"(?<![A-Za-z0-9])[0-9a-fA-F]{32,}(?![A-Za-z0-9])")
_BASE64 = re.compile(r"(?<![A-Za-z0-9+/_=-])[A-Za-z0-9+/_-]{40,}={0,2}(?![A-Za-z0-9+/_=-])")
# Before such a run, on its own line: words that say it is a hash of a file or a place in a history, not a secret.
_SAYS_HASH = re.compile(
	r"\b(?:sha-?\d*|md5|hash(?:es)?|checksums?|digests?|revisions?|commits?|etags?|blobs?|fingerprints?|crc\d*|oid|"
	r"guid|uuid|build|version|id)\b[^\n]{0,24}$", re.IGNORECASE)
_SAYS_HASH_LINE = re.compile(r"\b(?:sha-?\d*|md5|hash(?:es)?|checksums?|digests?|fingerprints?)\b", re.IGNORECASE)
# A number as it stands on a payment card: 13 to 19 digits, in groups or not.
# Written in one piece, in groups of four with a last group of one to seven, or as four, six and five; digits
# that merely follow each other with spaces between them are no card number.
_CARD = re.compile(
	r"(?<![0-9A-Za-z.+-])(?:\d{13,19}|\d{4}(?P<gap>[ -])\d{4}(?P=gap)\d{4}(?P=gap)\d{1,7}|\d{4}(?P<gap2>[ -])\d{6}(?P=gap2)\d{5})"
	r"(?![0-9A-Za-z])")


def _luhn(digits):
	"""Whether a row of digits passes the check that every payment card number passes."""
	total = 0
	for at, digit in enumerate(reversed(digits)):
		number = int(digit)
		if at % 2:
			number *= 2
			if number > 9:
				number -= 9
		total += number
	return total % 10 == 0


# A value as code writes it: a call, an item of a list, or a name with a dot in it, as in password = self.password.
_CODE = re.compile(r"[(\[]|^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")


def _looksSecret(value, separator, quoted, name=""):
	"""Whether what follows a word such as "password" is written as a value, and not as a word of a sentence or a
	piece of code. "Password: edit" names a field, "tokens = 380" counts and "token: 128247" is a number of the
	engine's; "password=hunter2", "password: Tr0ub4dor", "password: 12345678" and 'password "x y"' give a secret."""
	plain = value.strip().rstrip(".,").lower()
	if not plain or plain in _NO_VALUE or plain == HIDDEN.lower():
		return False
	if value.startswith(("$", "%", "{", "<", "(", "[")) or re.match(r"--?[A-Za-z]", value):
		# A variable, a placeholder or the next parameter, not the secret itself: $password, %TOKEN%, <your key>,
		# -AsPlainText.
		return False
	if quoted:
		return True
	if _CODE.search(value.rstrip(".,")):
		return False
	if plain.isdigit():
		# A number: a password or a code where the name says so and it is long enough, else a count or an id.
		isPass = name.lower().lstrip("-").startswith(("pass", "pwd"))
		return len(plain) >= (4 if isPass else 6) and (isPass or "=" in separator)
	if "=" in separator:
		return True
	if len(value) < 4:
		return False
	# After a colon or a space: only what cannot be an ordinary word. A digit, a sign, or a capital after the
	# first letter.
	return bool(re.search(r"[0-9]|[^A-Za-z0-9.\-]|(?<=[A-Za-z])[A-Z]", value)) and not value.endswith(":")


def _named(found):
	"""Where the value after a name that says it is a secret stands, as (start, length), or None where what
	follows the name is no value."""
	value = found.group("dq") or found.group("sq") or found.group("bare") or ""
	quoted = found.group("bare") is None
	if not _looksSecret(value, found.group("sep"), quoted, found.group("name")):
		return None
	return found.start("dq" if found.group("dq") else "sq" if found.group("sq") else "bare"), len(value)


def _pathLike(text, start, run):
	"""Whether a long run of letters, digits and signs is part of a path or made of words, and so no secret."""
	if start and text[start - 1] in "\\/.:~":
		return True
	pieces = [piece for piece in re.split(r"[/+_-]", run.rstrip("=")) if piece]
	if len(pieces) < 2:
		return False
	# A word, a number, or a word with a number at its end, as the keys of a braille display are named
	# (space+dot1+dot2) and as NVDA writes a key press (NVDA+control+f12).
	wordy = sum(1 for piece in pieces if re.fullmatch(r"[A-Za-z]+\d{0,3}|\d+", piece))
	return wordy * 2 >= len(pieces)


def _spans(text):
	"""Where the secrets are, as (start, end) pairs."""
	spans = []
	for found in _KEY_BLOCK.finditer(text):
		spans.append((found.start(), found.end()))
	for pattern in (_ASSIGNED, _PARAMETER, _SECURE):
		for found in pattern.finditer(text):
			where = _named(found)
			if where is not None:
				spans.append((where[0], where[0] + where[1]))
	for pattern in (_AUTHORIZATION, _BEARER, _IN_ADDRESS, _REMOTE_ADDRESS, _REMOTE_CONFIG):
		for found in pattern.finditer(text):
			if found.group("value").lower() not in _NO_VALUE:
				spans.append((found.start("value"), found.end("value")))
	for found in _KNOWN.finditer(text):
		spans.append((found.start(), found.end()))
	for found in _HEX.finditer(text):
		# The words just before it on its line; a line can be very long, and only its last words tell.
		near = max(0, found.start() - 80)
		lineStart = text.rfind("\n", near, found.start()) + 1
		before = text[max(lineStart, near):found.start()]
		if not before.strip() and lineStart:
			# The run begins its line: then the line before may say what it is, as certutil writes a hash.
			before = text[text.rfind("\n", 0, lineStart - 1) + 1:lineStart - 1] + " "
			if _SAYS_HASH_LINE.search(before):
				continue
		if _SAYS_HASH.search(before) or (found.start() and text[found.start() - 1] in "\\/.:_-"):
			continue
		spans.append((found.start(), found.end()))
	for found in _BASE64.finditer(text):
		run = found.group(0)
		if not (re.search(r"[a-z]", run) and re.search(r"[A-Z]", run) and re.search(r"[0-9]", run)):
			continue
		if _pathLike(text, found.start(), run):
			continue
		spans.append((found.start(), found.end()))
	for found in _CARD.finditer(text):
		digits = re.sub(r"\D", "", found.group(0))
		if 13 <= len(digits) <= 19 and len(set(digits)) > 1 and _luhn(digits):
			spans.append((found.start(), found.end()))
	return spans


def scrub(text):
	"""(the text with every secret replaced by [hidden], how many were replaced). Never raises: where the search
	itself fails, the text comes back as it is with a count of 0."""
	if not text:
		return text, 0
	try:
		text = str(text)
		spans = sorted(_spans(text))
		if spans and HIDDEN in text:
			# What is hidden already is not hidden again: a text that went through here once comes back as it is.
			done, at = [], text.find(HIDDEN)
			while at >= 0:
				done.append((at, at + len(HIDDEN)))
				at = text.find(HIDDEN, at + len(HIDDEN))
			spans = [(start, end) for start, end in spans if not any(start < last and first < end for first, last in done)]
		if not spans:
			return text, 0
		# Spans that overlap are one secret.
		merged = [list(spans[0])]
		for start, end in spans[1:]:
			if start <= merged[-1][1]:
				merged[-1][1] = max(merged[-1][1], end)
			else:
				merged.append([start, end])
		pieces, at = [], 0
		for start, end in merged:
			pieces.append(text[at:start])
			pieces.append(HIDDEN)
			at = end
		pieces.append(text[at:])
		return "".join(pieces), len(merged)
	except Exception:
		return text, 0


def clean(text):
	"""The text with every secret replaced by [hidden]."""
	return scrub(text)[0]


def has(text):
	"""Whether a text holds something that looks like a secret."""
	return scrub(text)[1] > 0


def said(count):
	"""The sentence that says something was hidden, for the place where the text is written; "" for nothing."""
	if not count:
		return ""
	what = "one thing" if count == 1 else f"{count} things"
	return f"VisionClaw hid {what} here that looked like a secret, such as a password or a token, and wrote {HIDDEN} instead."


# --- The words of a request made in the VisionClaw chat ---

# What a lasting store keeps in place of the words of a request made in the VisionClaw chat (docs/PLAN-chatbot.md, 4.7,
# Phase 6): the list of changes, the PowerShell history and the list of tools VisionClaw downloaded keep what undo and
# removal need, never the chat's words. The owner, 2026-12-15: "logging should be turned off for all chatbot chats ... for
# privacy".
CHAT_REQUEST = "a request made in the VisionClaw chat"


def request(words):
	"""The words of a request as a lasting store may keep them: inside the chat's own work (the thread is in
	debuglog.quiet(), which every thread of the chat enters), CHAT_REQUEST; else the words as they are."""
	from . import debuglog
	try:
		if debuglog.isQuiet():
			return CHAT_REQUEST
	except Exception:
		pass
	return words
