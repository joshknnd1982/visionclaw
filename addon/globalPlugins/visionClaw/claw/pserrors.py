# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what goes wrong around a PowerShell run, sorted by plain code into categories in the shape of
# claw/errors.py: a name, how sure a match is, a plain sentence for the user, a hint in general words for
# whoever tries again (never an example), and what to do next. These are the categories of running at all
# (docs/skillschain.md, Part 02): the script was refused by a rule, it does not parse, it could not be checked,
# Windows security stopped it, its time was up, it wrote too much, the user stopped it or said no. The
# categories of what a script itself reports (RUN_CATEGORIES, Phase 4 of the plan) are below those: a command that
# does not exist, a parameter it does not take, a place that is not there, and the like. Every pattern of them was
# taken from an error record that Windows PowerShell 5.1 wrote on the owner's computer on 2026-11-20, when harmless
# scripts that fail by themselves were run to read them: its id, which is the same in every language of Windows,
# and its English message. Add a category when a real run shows a new one, with a case in tests/test_psloop.py.
#
# "Stopped by Windows security" is the owner's decision D19 (2026-11-20), made after Windows Defender stopped
# test commands that carried a very long encoded text: VisionClaw says so plainly, may try once more with the
# same script, unchanged, passed in the other plain way, says that it did, and then stops. Never an encoded or
# changed form to get past a block, never a script cut into pieces for it, never a third try. second() decides
# whether that one more try may be made; nothing else may make one.
# No NVDA dependencies.

import re

from . import errors
from .errors import ASK, CORRECT, OTHER_WAY, RETRY, STOP, Category

SECURITY = "stopped-by-windows-security"
REFUSED = "refused-by-rule"
UNPARSED = "does-not-parse"
UNCHECKED = "not-checked"
TIMEOUT = "ended-by-time"
TOO_MUCH = "wrote-too-much"

# What Windows and PowerShell say when Windows security stops something. "This script contains malicious
# content and has been blocked by your antivirus software" is PowerShell's own sentence for a script the
# antimalware interface refuses (its error id is ScriptContainedMaliciousContent); the others are Windows' texts
# for the error numbers 225, 226 and 1260 (winerror.h), and for a start that security software refused.
CATEGORIES = (
	Category(SECURITY, (
		(r"\bScriptContainedMaliciousContent\b|\bhas been blocked by your antivirus software\b", 0.97),
		(r"\bcontains a virus or potentially unwanted software\b|\bvirus or potentially unwanted\b", 0.97),
		(r"\bblocked by (?:group )?policy\b|\bThis program is blocked\b|\bblocked by your (?:system )?administrator\b", 0.9),
		(r"\bWindows security did not let\b|\bWinError (?:225|226|1260)\b", 0.95),
		(r"\bWinError 5\b.{0,40}\bAccess is denied\b", 0.8),
	), "Windows security stopped it.",
		"Windows security stopped this. The same thing in another form is not tried.", STOP),
	Category(REFUSED, (
		(r"^\W*VisionClaw did not run this script\b", 0.99),
	), "VisionClaw did not run the script, by one of its own rules.",
		"A rule forbids what this script does, whatever form it is written in. Do it another way that the rules "
		"allow, or leave it.", CORRECT),
	Category(UNPARSED, (
		(r"^\W*PowerShell itself cannot read this script\b", 0.99),
		(r"\bParseException\b|\bis not a valid statement separator\b"
			r"|\bMissing (?:closing|expression|argument|statement|file specification)\b|\bUnexpected token\b", 0.95),
	), "PowerShell cannot read the script as it is written.",
		"The script is not valid Windows PowerShell 5.1. Write it again with only what that version has.", CORRECT),
	Category(UNCHECKED, (
		(r"\bcould not be asked about the script\b|\bgave no answer about the script\b|\bdoes not know how to read\b"
			r"|\bThe check was stopped\b|\bso it was not checked\b", 0.95),
	), "The script could not be checked, so it was not run.", "", ASK),
	Category(TIMEOUT, (
		(r"\bhad not finished after \d+ seconds and was ended\b", 0.97),
	), "It did not finish in its time and was ended.",
		"It took longer than it may. Do less at once, or something that ends by itself.", ASK),
	Category(TOO_MUCH, (
		(r"\bwrote more than\b.{0,40}\band was ended\b", 0.97),
	), "It wrote more than can be taken and was ended.",
		"It wrote too much. Ask for fewer things, or only for the parts that matter.", CORRECT),
)


# --- What a script itself reports (the iteration loop, claw/psloop.py) ---

WRONG_SHELL = "wrong-shell-syntax"
NOT_RECOGNIZED = "not-recognized"
TOOL_MISSING = "tool-missing"
PARAMETER = "parameter-binding"
PATH_NOT_FOUND = "path-not-found"
ACCESS_DENIED = "access-denied"
MODULE_MISSING = "module-missing"
TYPE_NOT_FOUND = "type-not-found"
NULL_METHOD = "null-method"
NO_MEMBER = "no-such-member"
INTERACTIVE = "interactive-prompt"
FILE_LOCKED = "file-locked"
NETWORK = "network-blocked"
NOT_THERE = "nothing-of-that-name"
LOCALE = "locale"
BAD_VALUE = "bad-value"
GARBLED = "encoding-garbled"
EMPTY = "empty-output"
PROGRAM_FAILED = "program-failed"
STOPPED = "killed-by-user"

RUN_CATEGORIES = (
	Category(WRONG_SHELL, (
		(r"\bThe token '(?:&&|\|\|)' is not a valid statement separator\b", 0.98),
		(r"\bThe term '(?:sudo|export|chmod|chown|apt|apt-get|brew|yum|touch|which|man|source|grep -|ls -|cat <<)[^']*' is not recognized\b", 0.97),
		(r"\bUnexpected token '\?(?:\?|\.)?'|\bThe ternary operator\b|\bnull-coalescing\b", 0.9),
	), "The script was written in a way this PowerShell does not have.",
		"That is written for another shell or for a newer PowerShell. Write it again with only what Windows "
		"PowerShell 5.1 has.", CORRECT),
	Category(TOOL_MISSING, (
		(r"\bThe term '[^']+\.(?:exe|com|bat|cmd)' is not recognized\b", 0.97),
	), "A program the script needs is not on this computer.",
		"A program that was named is not on this computer. Do it with a command PowerShell itself has.", OTHER_WAY),
	Category(NOT_RECOGNIZED, (
		(r"\bCommandNotFoundException\b|\bis not recognized as the name of a cmdlet\b", 0.95),
	), "PowerShell has no command of a name the script uses.",
		"A command that was named does not exist on this computer. Use only commands that exist here, by their "
		"full names.", OTHER_WAY),
	Category(PARAMETER, (
		(r"\bNamedParameterNotFound\b|\bA parameter cannot be found that matches parameter name\b", 0.97),
		(r"\bCannotConvertArgument\w*\b|\bCannot bind parameter\b|\bMissingArgument\b|\bMissing an argument for parameter\b"
			r"|\bAmbiguousParameterSet\b|\bParameter set cannot be resolved\b|\bPositionalParameterNotFound\b"
			r"|\bA positional parameter cannot be found\b|\bParameterArgumentValidationError\w*\b|\bParameterBindingFailed\b"
			r"|\bCannot validate argument on parameter\b|\bInputObjectNotBound\b|\bcannot be used together\b", 0.95),
	), "A command was given a parameter it does not take, or a value that does not fit it.",
		"A command was given a parameter it does not have, or a value of the wrong kind. Use only the parameters "
		"that command has, each with one value of its kind.", CORRECT),
	Category(ACCESS_DENIED, (
		(r"\bUnauthorizedAccess\w*\b|\bPermissionDenied\b|\bAccess is denied\b|\bAccess to the (?:path|registry key) .{1,300} is denied\b"
			r"|\brequires elevation\b|\bmust be run (?:as|by) an? administrator\b|\badministrator (?:privileges?|rights)\b"
			r"|\bRequested registry access is not allowed\b", 0.95),
	), "Windows did not allow it. It may need administrator rights, which VisionClaw does not use yet.",
		"It was not allowed. The same thing in another form is not allowed either.", STOP),
	Category(FILE_LOCKED, (
		(r"\bbeing used by another process\b|\bGetContentReaderIOError\b.{0,400}\bused by another\b|\bsharing violation\b", 0.96),
	), "Another program has the file open right now.", next=RETRY),
	Category(PATH_NOT_FOUND, (
		(r"\bPathNotFound\b|\bDriveNotFound\b|\bCannot find path\b|\bCannot find drive\b|\bItemNotFoundException\b"
			r"|\bCould not find (?:a part of the path|file)\b", 0.95),
	), "A file, a folder or another place that the script names is not there.",
		"A place that was named does not exist. Name only the places VisionClaw gave, exactly as given.", OTHER_WAY),
	Category(MODULE_MISSING, (
		(r"\bModules_ModuleNotFound\b|\bwas not loaded because no valid module file was found\b"
			r"|\bCouldNotAutoloadMatchingModule\b|\bcould not be loaded\b.{0,80}\bmodule\b", 0.95),
	), "A module the script needs is not on this computer.",
		"A module that was named is not on this computer. Use only commands that are here without it.", OTHER_WAY),
	Category(TYPE_NOT_FOUND, (
		(r"\bTypeNotFound\b|\bUnable to find type \[", 0.96),
	), "The script names a kind of object this PowerShell does not have.",
		"A type that was named does not exist here. Use commands instead of types where a command does it.", CORRECT),
	Category(NULL_METHOD, (
		(r"\bInvokeMethodOnNull\b|\bYou cannot call a method on a null-valued expression\b|\bNullArray\b"
			r"|\bCannot index into a null array\b", 0.96),
	), "The script went on with something that was empty.",
		"Something the script expected to have was empty when it used it. Use a value only where one was found.", CORRECT),
	Category(NO_MEMBER, (
		(r"\bPropertyNotFoundStrict\b|\bMethodNotFound\b|\bdoes not contain a method named\b"
			r"|\bThe property '[^']+' cannot be found on this object\b|\bPropertyNotFound\b", 0.95),
	), "The script asks an object for something that object does not have.",
		"An object was asked for a property or method it does not have. Use only what that kind of object has.", CORRECT),
	Category(INTERACTIVE, (
		(r"\bNonInteractive mode\b|\bRead and Prompt functionality is not available\b|\bReadHostCommand\b"
			r"|\bPromptForChoice\b|\bcannot prompt\b", 0.96),
	), "The script tried to ask a question, which a script that VisionClaw runs cannot do.",
		"The script asked for input. It must ask nothing: everything it needs is given to it.", CORRECT),
	Category(NETWORK, (
		(r"\bThe remote name could not be resolved\b|\bUnable to connect to the remote server\b|\bWebException\b"
			r"|\bNo such host is known\b|\bThe network path was not found\b|\bWebCmdletWebResponseException\b", 0.95),
	), "The script tried to reach the internet or another computer. Scripts that VisionClaw runs do not go online.",
		"Nothing that goes online is run. Do it with what is on this computer.", STOP),
	Category(NOT_THERE, (
		(r"\bNoServiceFoundForGivenName\b|\bNoProcessFoundForGivenName\b|\bCannot find any service with\b"
			r"|\bCannot find a process with the name\b|\bHRESULT 0x80041010\b|\bInvalid class\b"
			r"|\bNo MSFT_\w+ objects found\b|\bNo matching \w+ objects? found\b|\bObjectNotFound\b", 0.9),
	), "Nothing of the name the script asks for is on this computer.",
		"Nothing of that name exists here. Use a name that is known to be here, or list what there is first.", OTHER_WAY),
	Category(LOCALE, (
		(r"\bString was not recognized as a valid DateTime\b|\bnot a valid (?:date|number) for this\b", 0.9),
	), "A date or a number was written in a form this computer does not read.",
		"A date or a number was written as text in a form this computer's settings do not read. Take dates and "
		"numbers from the objects themselves and compare them as they are.", CORRECT),
	Category(BAD_VALUE, (
		(r"\bInvalidCastFromStringTo\w+\b|\bCannot convert value\b|\bAttempted to divide by zero\b|\bInvalidCast\w*\b"
			r"|\bInput string was not in a correct format\b|\bVariableIsUndefined\b|\bcannot be retrieved because it has not been set\b", 0.88),
	), "The script used a value that is not what it took it for.",
		"A value was not of the kind the script took it for, or was never set. Set every value before it is used, and "
		"use it as the kind it is.", CORRECT),
	Category(GARBLED, (
		(r"\ufffd{2,}|(?:\u00c3[\u00a0-\u00bf]){2,}|(?:\u00e2\u20ac[\u0090-\u00bf\u2018-\u201e]){2,}", 0.85),
	), "Letters in what came back were damaged.",
		"Text came back with letters damaged. Read a text file with the way of writing letters it was saved in.", CORRECT),
	Category(EMPTY, (
		(r"^\W*(?:it|the script) wrote nothing\b", 0.9),
	), "It wrote nothing.",
		"Nothing came back. Look more widely, or in another way.", ASK),
	Category(PROGRAM_FAILED, (
		(r"^\W*a program the script ran ended with the number \d+", 0.95),
	), "A program the script ran said that it did not work.",
		"A program the script ran ended with an error. Give it only what it takes, or use a command of PowerShell's own.",
		CORRECT),
)
# What is never tried again by itself, whatever wrote the script (the loop's stop rule 7).
NEVER_AGAIN = frozenset((ACCESS_DENIED, NETWORK, SECURITY, "access-denied", "refused", "said-no", "stopped-by-user", "fault"))


def sort(text):
	"""Which category an error around a PowerShell run is: what a script itself reports first, then how a run
	ends, then the general ones."""
	return errors.sort(text, RUN_CATEGORIES + CATEGORIES + errors.GENERAL)


def ofRecords(done):
	"""What went wrong inside a script that ran, as an errors.Sorted, or None where nothing did. The first error
	record decides: what comes after it is often only what the first one led to. Its message is the first line,
	so an error no category fits keeps PowerShell's own words; its id is looked at too, because it is the same in
	every language of Windows. A program that ended with a number that is not 0, and no error record, is said as
	that."""
	records = list(getattr(done, "errors", ()) or ())
	if records:
		first = records[0]
		message = " ".join(str(first.get("message") or "").split())
		found = sort(f"{message}\n{first.get('id') or ''} {first.get('category') or ''}")
		if found is not None and found.category == NOT_RECOGNIZED:
			# What was not found is a tool's name (grep, sed, curl): a program that is not on this computer, not a
			# command of PowerShell that was misspelled. The loop then says what does the same job here (claw/psalike.py).
			from . import psalike
			target = str(first.get("target") or "")
			named = re.search(r"The term '([^']+)' is not recognized", message)
			if psalike._bare(target or (named.group(1) if named else "")) in psalike.names():
				tool = errors.named(TOOL_MISSING, RUN_CATEGORIES)
				found = errors.Sorted(tool.name, found.confidence, tool.sentence, tool.hint, tool.next, found.first)
		return found
	number = getattr(done, "nativeExit", None)
	if number not in (None, 0):
		return sort(f"A program the script ran ended with the number {number}.")
	return None


def garbled(text):
	"""Whether what came back has letters damaged on the way: replacement marks, or UTF-8 read as another way of
	writing letters."""
	return bool(re.search("\ufffd{2,}|(?:\u00c3[\u00a0-\u00bf]){2,}", str(text or "")))


def ofRun(done):
	"""The category of how a run ended, from the runner's own facts, or "" where it ended by itself. Plain facts
	come before any text: the runner knows that it ended the script, and why."""
	return {
		"stopped": "stopped-by-user", "timeout": TIMEOUT, "too-much": TOO_MUCH, "security": SECURITY,
		"no-start": "fault", "no-job": "fault"}.get(getattr(done, "ended", ""), "")


def blocked(done):
	"""Whether Windows security stopped a run before anything of the script ran: Windows refused to start
	PowerShell, or PowerShell refused the script as a whole when it was handed over."""
	if getattr(done, "ended", "") == "security":
		return True
	if getattr(done, "ended", "") or getattr(done, "out", "").strip():
		return False
	said = " ".join(str(error.get("id", "")) + " " + str(error.get("message", "")) for error in getattr(done, "errors", ()) or ())
	said += " " + (getattr(done, "err", "") or "")
	found = sort(said)
	return found.category == SECURITY and found.confidence >= 0.9


def second(done, script, tried, most):
	"""Whether the one more try of decision D19 may be made: Windows security stopped the first try before
	anything ran, this script has not had its second try, and it is short enough to be written out plainly.
	tried: how many tries this script has had. most: the longest script that may be written out after -Command."""
	return bool(tried == 1 and blocked(done) and len(script) <= most)
