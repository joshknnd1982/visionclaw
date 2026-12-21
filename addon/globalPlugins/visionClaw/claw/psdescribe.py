# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what a PowerShell script does, in plain words (docs/skillschain.md, Part 02, sections 4 and 5).
# Everything here is made from the checker's Report (claw/pscheck.py), which was made from PowerShell's own
# parser: never from a model's words, and never from the script's own comments. The user cannot read code, so
# the question they answer is these sentences: what it looks at, what it changes, what it opens, how long it
# may take, and whether VisionClaw can put it back. Nothing is left out because it is long: a long list is
# said with its count first and then whole.
#
# A developer gets the same words first and the script itself on request ("Read me the exact script"); nobody
# has to read code to say yes or no.
# No NVDA dependencies.

from . import chatprivate as _private
from . import debuglog
from . import psrules as R

# The answers to the question. The first is always there; the others only where they fit.
RUN, RUN_LOOKING, PREVIEW, READ_SCRIPT, NO = "run", "run-looking", "preview", "read", "no"
LABELS = {
	RUN: "Run it",
	RUN_LOOKING: "Run it, and whatever only looks for the rest of this request",
	PREVIEW: "Say first what it would do",
	READ_SCRIPT: "Read me the exact script",
	NO: "No, do not run it",
}


def _sentence(text):
	text = " ".join(str(text or "").split())
	if not text:
		return ""
	return text if text[-1] in ".!?" else text + "."


def _count(number, one, many):
	return f"one {one}" if number == 1 else f"{number} {many}"


def _listed(items):
	"""Things said after "It", joined so that each is heard on its own."""
	items = [str(item).rstrip(".") for item in items if item]
	if not items:
		return ""
	if len(items) == 1:
		return f"it {items[0]}."
	return "; ".join(f"it {item}" for item in items[:-1]) + f"; and it {items[-1]}."


def looks(report):
	"""What it looks at, as a sentence, or ""."""
	found = [item for item in report.looks if item]
	if not found:
		return ""
	return f"It looks at {_count(len(found), 'thing', 'things')}: {_listed(found)}"


def changes(report):
	"""What it changes, each thing named, as a sentence, or ""."""
	if not report.changes:
		return ""
	return (
		f"It changes {_count(len(report.changes), 'thing', 'things')}: "
		+ _listed(change["say"] for change in report.changes))


def opens(report):
	if not report.opens:
		return ""
	return _listed(report.opens)[:1].upper() + _listed(report.opens)[1:] + (
		" A window may open and the keyboard focus will move there.")


def putBack(report):
	"""Whether VisionClaw can put back what it changes, as a sentence, or "" where it changes nothing."""
	if not report.changes:
		return ""
	can = [change["say"] for change in report.changes if change.get("putBack")]
	cannot = [change["say"] for change in report.changes if not change.get("putBack")]
	if not cannot:
		return "VisionClaw can put all of this back afterwards: say \"undo that\"."
	if not can:
		return "VisionClaw cannot put this back afterwards."
	return (
		f"VisionClaw can put back {_count(len(can), 'of these', 'of these')} afterwards and cannot put back "
		f"{_count(len(cannot), 'of them', 'of them')}: where " + _listed(cannot))


def backups(report, days):
	if not report.backups:
		return ""
	return (
		f"Before it runs, VisionClaw keeps a copy of {_count(len(report.backups), 'file', 'files')} that would be "
		f"changed, {f'until {_private.UNTIL}' if debuglog.isPrivate() else f'for {days} days'}, so that it can be put back.")


def timing(report, seconds):
	"""How long it may take."""
	parts = []
	if report.seconds >= 1:
		parts.append(f"It waits about {int(round(report.seconds))} seconds by itself.")
	parts.append(f"It is ended if it has not finished after {int(seconds)} seconds.")
	return " ".join(parts)


def whole(report, seconds=60, days=14):
	"""Everything plain code can say about a script that may run, as sentences in the order a listener needs
	them: what it changes first, then what it opens, what it looks at, what else to know, time, and undo."""
	parts = []
	if not report.changes and not report.opens:
		found = [item for item in report.looks if item]
		if found:
			parts.append(f"It only looks: {_listed(found)} It changes nothing.")
		else:
			parts.append("It only works on what it holds itself. It changes nothing on the computer.")
	else:
		parts.extend(part for part in (changes(report), opens(report), looks(report)) if part)
	parts.extend(_sentence(note) for note in report.notes)
	parts.extend(part for part in (putBack(report), backups(report, days)) if part)
	parts.append(timing(report, seconds))
	return " ".join(part for part in parts if part)


def question(report, asked="", seconds=60, days=14, model="", admin=""):
	"""The question the user is asked before a script runs. It begins with what will happen.
	asked: the user's own request, whole. model: one sentence of a model's about why, which is said to be a
	model's and may be wrong; it never takes the place of the facts. admin: for a step that would run as
	administrator, the sentence that says so and whether Windows will ask again."""
	parts = ["VisionClaw wants to run a PowerShell script."]
	if asked:
		parts.append(f"You asked: {asked.strip()}")
		if parts[-1][-1] not in ".!?":
			parts[-1] += "."
	if admin:
		parts.append(_sentence(admin))
	parts.append(whole(report, seconds, days))
	if model:
		parts.append(f"VisionClaw's model says this is to {_sentence(model.strip())} A model can be wrong; the sentences before this one are plain code's.")
	parts.append("Run it?")
	return " ".join(parts)


def choices(report, mayGrant=False, previewed=False, read=False):
	"""The answers offered, as a list of the names above, at most five. mayGrant: the setting allows carrying on
	with scripts that only look; offered only for a script proven to only look. previewed, read: that choice was
	taken already for this script, so it is not offered again."""
	found = [RUN]
	if mayGrant and report.readOnly:
		found.append(RUN_LOOKING)
	if report.previews and not previewed:
		found.append(PREVIEW)
	if not read:
		found.append(READ_SCRIPT)
	found.append(NO)
	return found


def scriptText(script):
	"""The script as it is, for reading out: how long it is, then every line."""
	lines = script.splitlines() or [""]
	return f"The exact script, {_count(len(lines), 'line', 'lines')}:\n" + "\n".join(lines)


def refusal(report):
	"""Why a script is not run, in plain words: each thing that was found, why that is not done, and what the
	user can do instead. Said to the user, and given back to whoever wrote the script."""
	if report.parseErrors:
		return (
			"PowerShell itself cannot read this script, so nothing was run. "
			+ " ".join(_sentence(error) for error in report.parseErrors))
	if not report.refusals:
		return ""
	parts = ["VisionClaw did not run this script, and nothing was changed."]
	said = set()
	for cls, what, why in report.refusals:
		parts.append(_sentence("It " + what))
		if why not in said:
			said.add(why)
			parts.append(_sentence(why))
	return " ".join(parts)


def previewText(done):
	"""What PowerShell said a script would do, for reading out before the question is asked again."""
	said = (done.out or "").strip()
	if not said:
		return "PowerShell said nothing about what it would do. Nothing was changed."
	return "This is what PowerShell says it would do; nothing was changed:\n" + said


def after(done, report=None, seconds=60, mostOutput=0):
	"""What happened when a script ran, as sentences: how it ended first, then what it reported, then what it
	wrote, whole. done: the runner's result (psrun.Done). mostOutput: the size, in bytes, at which it is ended."""
	parts = []
	ended = done.ended
	if ended == "stopped":
		parts.append("The script was stopped, and everything it had started was ended with it.")
	elif ended == "timeout":
		parts.append(f"The script had not finished after {int(seconds)} seconds and was ended, with everything it had started.")
	elif ended == "too-much":
		size = f"{mostOutput // (1024 * 1024)} megabytes" if mostOutput >= 1024 * 1024 else "allowed"
		parts.append(f"The script wrote more than the {size} and was ended. What it had written until then follows.")
	elif ended == "security":
		parts.append("Windows security did not let PowerShell start, so nothing was run.")
	elif ended:
		parts.append(_sentence(f"The script could not be started, so nothing was run. {done.problem}"))
	elif done.worked:
		parts.append("The script ran and reported no error.")
	elif not done.finished and done.exit is not None and not done.errors:
		parts.append(f"The script ended itself with the number {done.exit}" + (
			", which says that it succeeded." if done.exit == 0 else ", which usually says that something went wrong."))
	else:
		parts.append("The script ran, and something went wrong.")
	if done.errors:
		parts.append(
			f"It reported {_count(len(done.errors), 'error', 'errors')}: "
			+ " ".join(_sentence(_error(error)) for error in done.errors))
	if done.finished and done.nativeExit not in (None, 0):
		parts.append(f"A program it ran ended with the number {done.nativeExit}, which usually says that it did not succeed.")
	if done.native:
		parts.append("A program it ran wrote this to its error output: " + " ".join(_sentence(line) for line in done.native if line.strip()))
	if done.warnings:
		parts.append(
			f"It gave {_count(len(done.warnings), 'warning', 'warnings')}: " + " ".join(_sentence(w) for w in done.warnings))
	if done.err.strip() and not ended:
		parts.append("PowerShell itself said: " + _sentence(done.err.strip()))
	out = (done.out or "").strip("\r\n")
	if out.strip():
		parts.append("It wrote:\n" + out)
	elif not ended:
		parts.append("It wrote nothing.")
	return " ".join(part for part in parts if part)


def _error(error):
	"""One error record as a sentence: what PowerShell said, and which command said it."""
	message = " ".join(str(error.get("message", "")).split())
	command = str(error.get("command") or "")
	line = int(error.get("line") or 0)
	where = f" ({command}, line {line})" if command and line else (f" ({command})" if command else "")
	return f"{message.rstrip('.')}{where}"


def classWords(cls):
	"""What a class of script is called when it is spoken of, in a few plain words."""
	return {
		R.READ: "only looks", R.REGISTRY_READ: "reads the registry", R.CLIPBOARD: "uses the clipboard",
		R.FILES_NEW: "makes files or folders", R.FILES_CHANGE: "changes files", R.FILES_DELETE: "deletes for good",
		R.REGISTRY_WRITE: "changes the registry", R.SETTINGS: "changes a preference of Windows",
		R.PROCESS_START: "starts a program", R.PROCESS_STOP: "ends a program", R.SERVICE: "changes a service",
		R.SECURITY: "changes security settings", R.PERSISTENCE: "sets up something that runs later",
		R.NETWORK: "goes online", R.INSTALL: "installs or removes software", R.ADMIN: "asks for administrator rights",
		R.WINDOW_UI: "opens a window or waits for typing", R.SECRETS: "reads stored passwords or keys",
		R.DYNAMIC: "builds what it runs while it runs", R.NVDA: "touches NVDA's own files or process",
		R.VISIONCLAW_OWN: "touches VisionClaw's own files", R.AUDIO_BRAILLE: "changes sound or braille devices",
		R.UNKNOWN: "does something VisionClaw cannot explain",
	}[cls]
