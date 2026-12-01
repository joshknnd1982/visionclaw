# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what plain code corrects in PowerShell a model wrote, before it is checked and before anything is
# sent back to the model (docs/skillschain.md, Part 03, section 6; Phase 4 of the plan). The project's rule: "What
# plain code can correct, plain code corrects": a small model keeps what it once wrote however often it is told,
# so a habit that plain code can undo for certain is undone here, like microaddons.tidy does for add-ons.
#
# Two kinds of correction:
#   by the text alone (plain): the lines are taken out of a model's answer; lines that only repeat what the frame
#       already says are left out; "A && B" becomes "A; if ($?) { B }" and "A || B" becomes "A; if (-not $?) { B }";
#       a text between double quotes that holds nothing PowerShell would expand is written between single quotes.
#   by what PowerShell's own parser found (withFacts): a short name is written out as the command it stands for;
#       Write-Host becomes Write-Output; -Path becomes -LiteralPath where it names one place without a pattern.
# Every correction keeps what the lines do, or makes them do what a script for VisionClaw must do (write its
# result where it can be read). What plain code cannot correct for certain is left as it is: the checker then
# says what is wrong, and the model is told in general words.
#
# Read on Microsoft Learn on 2026-11-20, for Windows PowerShell 5.1, and tried on the owner's PowerShell:
#   about_Pipeline_Chain_Operators: && and || begin with PowerShell 7; "A && B" works as "A; if ($?) { B }" and
#       "A || B" as "A; if (-not $?) { B }". In 5.1 they do not parse.
#   about_Quoting_Rules: between single quotes nothing is substituted; between double quotes a name after $ is
#       replaced and the backtick escapes; a single quote inside single quotes is written twice.
#   Write-Host: writes to the information stream (a wrapper for Write-Information since 5.0) and returns no
#       output; Write-Output writes to the pipeline. Write-Host takes -Object, Write-Output -InputObject, both at
#       the first place. -ForegroundColor, -BackgroundColor, -NoNewline and -Separator are Write-Host's alone.
#   -LiteralPath: every command in LITERAL has it beside -Path (read from each on this computer with Get-Command).
# No NVDA dependencies; nothing here runs anything.

import re

from . import psforms

# Commands that take -LiteralPath beside -Path, in small letters; and those whose first unnamed word is the place.
LITERAL = frozenset((
	"get-content", "get-childitem", "get-item", "test-path", "select-string", "get-filehash", "get-itemproperty",
	"resolve-path", "import-csv", "get-acl", "export-csv", "set-content", "add-content", "copy-item", "move-item",
	"rename-item", "clear-content", "split-path", "compress-archive", "expand-archive"))
PATH_FIRST = frozenset((
	"get-content", "get-childitem", "get-item", "test-path", "get-filehash", "resolve-path", "import-csv"))
_WILD = re.compile(r"[*?\[\]]")
_FENCE = re.compile(r"```[A-Za-z0-9]*[ \t]*\n(.*?)```", re.DOTALL)
# Lines the frame has already, or that have no place in a script nobody watches.
_FRAME_LINE = re.compile(
	r"^\s*(?:Set-StrictMode\b.*|\$ErrorActionPreference\s*=.*|\$ProgressPreference\s*=.*|Clear-Host|cls|clear"
	r"|#requires\b.*|\$OutputEncoding\s*=.*|\[Console\]::OutputEncoding\s*=.*)\s*;?\s*$", re.IGNORECASE)
_PROMPT = re.compile(r"^\s*PS(?: [A-Za-z]:\\[^>]*)?>\s?")


def lines(answer):
	"""The lines of code in a model's answer: what is between the first fence where there is one, without a
	prompt sign before a line and without empty lines at its ends."""
	text = str(answer or "").replace("\r\n", "\n")
	blocks = _FENCE.findall(text)
	if blocks:
		text = max(blocks, key=len)
	else:
		text = re.sub(r"^\s*```[A-Za-z0-9]*[ \t]*\n?", "", text)
		text = re.sub(r"\n?```\s*$", "", text)
	kept = [_PROMPT.sub("", line).rstrip() for line in text.split("\n")]
	while kept and not kept[0].strip():
		kept.pop(0)
	while kept and not kept[-1].strip():
		kept.pop()
	return "\n".join(kept)


def _scan(text):
	"""The text cut into (kind, piece) runs, kind one of "code", "single", "double", "comment", "here". A text
	whose quotes do not close is given back as one run of code, and then nothing in it is corrected."""
	runs, at, size, start = [], 0, len(text), 0

	def flush(end):
		if end > start:
			runs.append(("code", text[start:end]))

	while at < size:
		char = text[at]
		if char == "@" and at + 1 < size and text[at + 1] in "\"'":
			quote = text[at + 1]
			close = text.find("\n" + quote + "@", at + 2)
			if close < 0:
				return [("code", text)]
			flush(at)
			runs.append(("here", text[at:close + 3]))
			at = start = close + 3
			continue
		if char == "#" and (at == 0 or text[at - 1] in " \t\n;({"):
			end = text.find("\n", at)
			end = size if end < 0 else end
			flush(at)
			runs.append(("comment", text[at:end]))
			at = start = end
			continue
		if char in psforms.SINGLE_QUOTES:
			end = at + 1
			while end < size:
				if text[end] in psforms.SINGLE_QUOTES:
					if end + 1 < size and text[end + 1] in psforms.SINGLE_QUOTES:
						end += 2
						continue
					break
				end += 1
			if end >= size:
				return [("code", text)]
			flush(at)
			runs.append(("single", text[at:end + 1]))
			at = start = end + 1
			continue
		if char in "\"“”„":
			end = at + 1
			while end < size:
				if text[end] == "`":
					end += 2
					continue
				if text[end] in "\"“”„":
					if end + 1 < size and text[end + 1] in "\"“”„":
						end += 2
						continue
					break
				end += 1
			if end >= size:
				return [("code", text)]
			flush(at)
			runs.append(("double", text[at:end + 1]))
			at = start = end + 1
			continue
		at += 1
	flush(size)
	return runs


def _quotes(text, notes):
	"""A text between double quotes that holds no $, no backtick and no quote is the same text between single
	quotes, where PowerShell substitutes nothing."""
	out, changed = [], 0
	for kind, piece in _scan(text):
		if kind == "double":
			inner = piece[1:-1]
			if not re.search(r"[$`\"“”„\n]", inner) and len(inner) <= psforms.MAX_TEXT:
				out.append(psforms.literal(inner))
				changed += 1
				continue
		out.append(piece)
	if changed:
		notes.append(f"{changed} text{'s' if changed != 1 else ''} between double quotes with nothing to fill in "
			f"{'were' if changed != 1 else 'was'} written between single quotes.")
	return "".join(out)


# A variable followed at once by a colon inside a text between double quotes: "$name: 3". PowerShell reads the colon
# as the mark of a drive or a scope ("$env:TEMP") and refuses the script where no name follows it.
_COLON = re.compile(r"(?<![`$\w])\$([A-Za-z_]\w*):(?![\w{:])")


def _colons(text, notes):
	"""A variable that a colon follows inside a text between double quotes is written with braces, "${name}: 3", so
	that PowerShell reads the name and then the colon. Measured with Qwen2.5 Coder 7B on 2026-11-23
	(tests/live_powershell.py loop): "$($_.Name): $count" was fine, "$name: $count" was refused by PowerShell's own
	parser and the piece never passed. A drive or a scope with its name after the colon is left as it is."""
	out, changed = [], 0
	for kind, piece in _scan(text):
		if kind == "double":
			fixed, count = _COLON.subn(r"${\1}:", piece)
			if count:
				piece, changed = fixed, changed + count
		out.append(piece)
	if changed:
		notes.append(f"{changed} variable{'s' if changed != 1 else ''} that a colon follows inside a text "
			f"{'were' if changed != 1 else 'was'} written with braces, so that PowerShell reads the name and then the colon.")
	return "".join(out)


# Get-ChildItem with -Include and one pattern, in a command without -Recurse.
_INCLUDE = re.compile(r"(\bGet-ChildItem\b[^|;\n]*?)\s-Include(\s+(?:'[^'\n,]*'|\"[^\"\n,$`]*\"|[^\s,;|'\")]+))(?![^\s|;)])", re.IGNORECASE)


def _includes(text, notes):
	"""Get-ChildItem's -Include does not choose among the files of a folder unless the command also has -Recurse or
	the folder is written with a star after it: Microsoft Learn, "Get-ChildItem", example 4, read on 2026-11-23, says
	the command then gives nothing; on the owner's Windows PowerShell 5.1, with -LiteralPath, it gave every file.
	Measured with Qwen3 14B on 2026-11-23 (tests/live_stall.py): asked to add up the sizes of the PDF files, it wrote
	-Include *.pdf, the script reported no error, and the sum was of all four files. With one pattern and no -Recurse,
	-Filter is what the model means, and it is written so. A command with -Recurse, with -Filter already, or with
	several patterns is left as it is."""
	changed = 0

	def swap(match):
		nonlocal changed
		before = match.group(1)
		if re.search(r"\s-(?:Recurse|Filter)\b", match.group(0) + text[match.end():].split("|")[0].split(";")[0].split("\n")[0], re.IGNORECASE) \
				or re.search(r"\s-(?:Recurse|Filter)\b", before, re.IGNORECASE):
			return match.group(0)
		changed += 1
		return f"{before} -Filter{match.group(2)}"
	out = _INCLUDE.sub(swap, text)
	if changed:
		notes.append("-Include was written as -Filter: without -Recurse, -Include does not choose among the files of a folder.")
	return out


def _split(line, operator):
	"""A line cut at an operator that stands in code, outside quotes, brackets and braces; None where it has none."""
	parts, depth, current = [], 0, []
	found = False
	for kind, piece in _scan(line):
		if kind != "code":
			current.append(piece)
			continue
		at = 0
		while at < len(piece):
			char = piece[at]
			if char in "({[":
				depth += 1
			elif char in ")}]":
				depth = max(0, depth - 1)
			if depth == 0 and piece.startswith(operator, at):
				parts.append("".join(current))
				current, found = [], True
				at += len(operator)
				continue
			current.append(char)
			at += 1
	parts.append("".join(current))
	return [part.strip() for part in parts] if found and all(part.strip() for part in parts) else None


def _chains(text, notes):
	"""PowerShell 7's "A && B" and "A || B", which Windows PowerShell 5.1 cannot read, written as 5.1 has them.
	Only a line that has one of the two and not both; anything else is left for the checker to name."""
	out, changed = [], 0
	for line in text.split("\n"):
		indent = line[:len(line) - len(line.lstrip())]
		both = _split(line, "&&"), _split(line, "||")
		if both[0] and not both[1]:
			parts, test = both[0], "$?"
		elif both[1] and not both[0]:
			parts, test = both[1], "-not $?"
		else:
			out.append(line)
			continue
		written = parts[-1]
		for part in reversed(parts[:-1]):
			written = f"{part}; if ({test}) {{ {written} }}"
		out.append(indent + written)
		changed += 1
	if changed:
		notes.append("A chain written as PowerShell 7 writes it was written out for Windows PowerShell 5.1.")
	return "\n".join(out)


_ALL_PROPERTIES = re.compile(r"^(?:Select-Object|select)\s+(?:-Property\s+)?\*$", re.IGNORECASE)


def _wholeObjects(text, notes):
	"""A "Select-Object *" in the middle of a pipeline does nothing the next stage needs: it reads the same properties
	(docs/skillschain.md, Part 03, section 6: "an unnecessary Select-Object *"). It is taken out there. At the end of a
	line it says which properties are written, and is left; so is one with more after the star, or inside quotes."""
	out, changed = [], 0
	for line in text.split("\n"):
		stages = _split(line, "|")
		if not stages or not any(_ALL_PROPERTIES.match(stage) for stage in stages[:-1]):
			out.append(line)
			continue
		indent = line[:len(line) - len(line.lstrip())]
		kept = [stage for stage in stages[:-1] if not _ALL_PROPERTIES.match(stage)] + [stages[-1]]
		changed += len(stages) - len(kept)
		out.append(indent + " | ".join(kept))
	if changed:
		notes.append("A Select-Object * in the middle of a pipeline was taken out: the next command reads the same properties.")
	return "\n".join(out)


_ASSIGNS = re.compile(r"^(\s*)\$([A-Za-z_]\w*)\s*=(?!=)\s*(\S.*)$")


def _shown(text, notes):
	"""A last line that only keeps its result in a variable nothing reads writes nothing: the result is let out.
	Measured with Qwen3.5 9B on 2026-11-20: "$sum = (...) | Measure-Object -Sum | ..." was the whole piece, the
	script wrote nothing, and the answer was "nothing was found"."""
	rows = text.split("\n")
	found = _ASSIGNS.match(rows[-1]) if rows else None
	if not found:
		return text
	name = found.group(2)
	if name.lower() in ("null", "erroractionpreference", "progresspreference") or re.match(r"^(?:folder|file|new|found)\d+$", name, re.IGNORECASE):
		return text
	if any(re.search(r"\$" + re.escape(name) + r"\b", row, re.IGNORECASE) for row in rows[:-1]):
		return text
	rows[-1] = found.group(1) + found.group(3)
	notes.append(f"The last line kept its result in ${name}, which nothing reads; the result is let out instead.")
	return "\n".join(rows)


def plain(answer, notes=None):
	"""A model's answer as lines of code, with what the text alone shows to be wrong corrected. Returns the lines."""
	notes = notes if notes is not None else []
	text = lines(answer)
	kept = [line for line in text.split("\n") if not _FRAME_LINE.match(line)]
	if len(kept) != len(text.split("\n")):
		notes.append("Lines that only set up PowerShell, which VisionClaw's own frame does, were left out.")
	text = "\n".join(kept).strip("\n")
	text = _chains(text, notes)
	text = _colons(text, notes)
	text = _includes(text, notes)
	text = _wholeObjects(text, notes)
	text = _quotes(text, notes)
	text = _shown(text, notes)
	return text


def _once(script, old, new):
	"""script with old replaced by new, where old stands in it exactly once; else script as it is."""
	return script.replace(old, new, 1) if old and old != new and script.count(old) == 1 else script


def _one(value, own):
	"""Whether a parameter's value is one place written out without a pattern, or a variable plain code filled."""
	value = value or {}
	if value.get("k") == "const":
		return not _WILD.search(str(value.get("v", "")))
	if value.get("k") == "var":
		return str(value.get("v", "")).lower() in own
	return False


def withFacts(script, facts, own=(), notes=None):
	"""script with what PowerShell's parser found corrected. facts: what pscheck.parse gave for this very script.
	own: the names of the variables plain code filled with places written in full. Returns the script; where
	nothing was changed, the very same text."""
	notes = notes if notes is not None else []
	own = {str(name).lower().lstrip("$") for name in own}
	for command in (facts or {}).get("commands") or ():
		res, written, text = command.get("res") or {}, command.get("name"), str(command.get("text") or "")
		if not written or res.get("kind") not in ("Cmdlet", "Function", "Filter") or not text.startswith(str(written)):
			continue
		real = str(res.get("name") or "")
		new = text
		if res.get("alias") and real and real.lower() != str(written).lower():
			new = real + new[len(str(written)):]
			notes.append(f"The short name {written} was written out as {real}.")
		low = real.lower()
		given = {str(element.get("p", "")).lower() for element in command.get("elements") or () if "p" in element}
		if low == "write-host" and "separator" not in given:
			head = new[len(real):] if new.startswith(real) else new[len(str(written)):]
			head = re.sub(r"\s+-(?:ForegroundColor|BackgroundColor)(?::\s*|\s+)\S+", "", head, flags=re.IGNORECASE)
			head = re.sub(r"\s+-NoNewline\b(?::\$true)?", "", head, flags=re.IGNORECASE)
			head = re.sub(r"(?<![\w-])-Object\b", "-InputObject", head, flags=re.IGNORECASE)
			new = "Write-Output" + head
			notes.append("Write-Host, whose words are not part of a script's result, was written as Write-Output.")
		elif low in LITERAL and "literalpath" not in given:
			bound = {str(name).lower(): value for name, value in (command.get("bound") or {}).items()}
			if _one(bound.get("path"), own):
				named = re.findall(r"(?<![\w-])-Path(?![\w:])", new, flags=re.IGNORECASE)
				if len(named) == 1:
					new = re.sub(r"(?<![\w-])-Path(?![\w:])", "-LiteralPath", new, count=1, flags=re.IGNORECASE)
					notes.append(f"-Path of {real} was written as -LiteralPath, which reads a name as it is.")
				elif not named and low in PATH_FIRST:
					elements = command.get("elements") or ()
					first = elements[0] if elements else {}
					name = real if new.startswith(real) else str(written)
					rest = new[len(name):]
					if "a" in first and first.get("text") and rest.lstrip().startswith(str(first["text"])):
						new = name + " -LiteralPath " + rest.lstrip()
						notes.append(f"The place {real} is given was named with -LiteralPath, which reads a name as it is.")
		script = _once(script, text, new)
	return script
