# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What went wrong, sorted by plain code (claw/errors.py): a case for every category, what an unknown error keeps,
a tool's own categories beside the general ones, that no hint holds an example, and the short waits before a new
try, which end at once when the request is stopped. Plain Python: no model is ever asked what kind of error it is.

  python tests/test_errors.py
"""
import re
import threading
import time

import harness  # noqa: F401
from visionClaw.claw import errors

# --- A case, or several, for every category: (what was said, the category, what to do next) ---
CASES = (
	("Stopped.", "stopped-by-user", errors.STOP),
	("The user stopped the request.", "stopped-by-user", errors.STOP),
	("You said no, so nothing was changed.", "said-no", errors.STOP),
	("Cancelled. Nothing was changed.", "said-no", errors.STOP),
	("This did not work because of a fault inside VisionClaw (AttributeError: x). Where it happened is written in VisionClaw's log.",
		"fault", errors.STOP),
	("VisionClaw never types a password, a card number or a security code.", "refused", errors.STOP),
	("That is refused: it would leave you with neither speech nor braille.", "refused", errors.STOP),
	("Access is denied.", "access-denied", errors.STOP),
	("Access to the path 'C:\\Windows\\System32\\x.txt' is denied.", "access-denied", errors.STOP),
	("PermissionError: [Errno 13] Permission denied: 'C:\\\\x'", "access-denied", errors.STOP),
	("The requested operation requires elevation.", "access-denied", errors.STOP),
	("The process cannot access the file because it is being used by another process.", "in-use", errors.RETRY),
	("The file is locked.", "in-use", errors.RETRY),
	("The device is not ready.", "in-use", errors.RETRY),
	("Could not connect to the server.", "network", errors.RETRY),
	("The remote name could not be resolved: 'example.org'", "network", errors.RETRY),
	("The connection was reset.", "network", errors.RETRY),
	("The model did not answer in time.", "timeout", errors.ASK),
	("The operation timed out after 30 seconds.", "timeout", errors.ASK),
	("NVDA Coach is not installed.", "missing-tool", errors.OTHER_WAY),
	("The speech model has not been downloaded.", "missing-tool", errors.OTHER_WAY),
	("The program grep was not found on this computer.", "missing-tool", errors.OTHER_WAY),
	("The form is missing: setting, value.", "bad-form", errors.CORRECT),
	("There is no tool called set_settings.", "bad-form", errors.CORRECT),
	("perhaps is not one of on, off.", "bad-form", errors.CORRECT),
	("The value must be a number from 0 to 100.", "bad-form", errors.CORRECT),
	("No such file or directory: 'notes.txt'", "not-found", errors.OTHER_WAY),
	("Cannot find path 'C:\\Users\\someone\\nothing' because it does not exist.", "not-found", errors.OTHER_WAY),
	("There is no setting with the id speech_rate. Copy an id exactly from find_setting.", "bad-form", errors.CORRECT),
	("The window Calculator was not found.", "not-found", errors.OTHER_WAY),
	("Nothing was found about zebra unicorn.", "nothing-found", errors.OTHER_WAY),
	("No text was found in this window.", "nothing-found", errors.OTHER_WAY),
	("", "nothing-found", errors.OTHER_WAY),
	("There are too many items to list them all at once.", "too-much", errors.CORRECT),
	("The result exceeds the limit.", "too-much", errors.CORRECT),
)
seen = set()
for said, category, then in CASES:
	found = errors.sort(said)
	assert found.category == category and found.next == then, (said, found, found.next)
	assert found.known and found.confidence >= errors.LEAST and found.first == errors.firstLine(said)
	assert found.sentence == errors.named(category).sentence and found.hint == errors.named(category).hint
	assert found.transient == (then == errors.RETRY)
	seen.add(category)
names = [category.name for category in errors.GENERAL]
assert seen == set(names), f"no case for: {sorted(set(names) - seen)}"
assert len(names) == len(set(names)) == 13 and errors.UNKNOWN not in names

# --- An unknown error keeps its own first line and is never explained away ---
odd = errors.sort("Traceback (most recent call last):\n  File x\nKeyError: 'colour'")
assert odd.category == errors.UNKNOWN and not odd.known and odd.confidence == 0.0
assert odd.sentence == odd.first == "Traceback (most recent call last):" and odd.hint == "" and odd.next == errors.CORRECT
assert errors.sort("The answer is 42.").category == errors.UNKNOWN
assert errors.sort(None).category == "nothing-found" and errors.firstLine("\n\n   second   line \nthird") == "second line"
# What is ordinary speech about these things is no error of that kind.
assert errors.sort("Speech rate was 50 and is now 70.").category == errors.UNKNOWN
assert errors.sort("The Save button is the third button of the toolbar.").category == errors.UNKNOWN

# --- Every category is whole: a plain sentence, a next action, and a hint without an example ---
# The categories of running PowerShell (claw/pserrors.py) are held to the same.
from visionClaw.claw import pserrors  # noqa: E402

for category in errors.GENERAL + pserrors.CATEGORIES:
	assert re.fullmatch(r"[a-z]+(?:-[a-z]+)*", category.name), category.name
	assert category.sentence and category.sentence[0].isupper() and category.sentence.endswith("."), category.name
	assert category.next in errors.NEXT and category.patterns
	assert all(0 < sure <= 1 for _pattern, sure in category.patterns)
	# A hint is read by a model after a failure: general words, no example, nothing in quotes, no code, no Markdown.
	hint = category.hint
	assert not re.search(r"\b(?:for example|for instance|such as|e\.g\.|like this|as in)\b|[\"'`*_#:]", hint), (category.name, hint)
	assert len(hint) <= 140, (category.name, len(hint))
	# What a model can do nothing about has no hint, or one that says not to try again.
	if category.next == errors.STOP and hint:
		assert "not" in hint.lower(), (category.name, hint)
	# The sentence is for a blind user: nothing only sight tells.
	assert not re.search(r"\b(?:see|look|click|red|green|shown above|below)\b", category.sentence, re.IGNORECASE), category.sentence
try:
	errors.Category("x", (), "Sentence.", next="guess")
	raise AssertionError("a next action that does not exist must be refused")
except ValueError:
	pass
assert errors.named("in-use").transient and not errors.named("refused").transient and errors.named("nothing-like-it") is None

# --- A tool's own categories come before the general ones, in the same shape ---
OWN = (
	errors.Category("not-recognized", ((r"is not recognized as the name of a cmdlet", 0.95),),
		"PowerShell does not know that command.", "The command does not exist here. Use one that the list names.", errors.OTHER_WAY),
)
found = errors.sort("The term 'grepp' is not recognized as the name of a cmdlet, function, script file, or operable program.", OWN + errors.GENERAL)
assert found.category == "not-recognized" and found.next == errors.OTHER_WAY and found.sentence == "PowerShell does not know that command."
assert errors.sort("Access is denied.", OWN + errors.GENERAL).category == "access-denied", "what the tool's own do not know, the general ones sort"
assert errors.sort("is not recognized as the name of a cmdlet").category == errors.UNKNOWN, "without the tool's own, it is unknown"
# How sure it must be is the caller's to say.
assert errors.sort("There are too many items.", least=0.9).category == errors.UNKNOWN

# --- The short waits before a new try: few, growing, bounded, and over at once when the request is stopped ---
assert errors.waits() == [0.5, 1.0, 2.0] and errors.waits(5) == [0.5, 1.0, 2.0, 4.0, 4.0] and errors.waits(0) == []
assert sum(errors.waits()) < 5 and errors.MAX_WAITS == 3
cancel = threading.Event()
started = time.monotonic()
assert errors.pause(cancel, 0.05) is True and time.monotonic() - started >= 0.04, "it waits"
cancel.set()
started = time.monotonic()
assert errors.pause(cancel, 30) is False and time.monotonic() - started < 1, "a stopped request does not wait"
threading.Timer(0.05, cancel.set).start()
cancel.clear()
started = time.monotonic()
assert errors.pause(cancel, 30) is False and time.monotonic() - started < 5, "stopping during the wait ends it"
started = time.monotonic()
assert errors.pause(None, 0.05) is True and time.monotonic() - started >= 0.04, "without a cancel event it is still a wait"

print("OK")
