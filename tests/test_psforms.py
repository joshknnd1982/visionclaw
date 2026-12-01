# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Forms that plain code turns into PowerShell (claw/psforms.py): every kind of field, what each refuses, a script
the user wrote out themselves read from their own words, a field's value read from the user's words, and the fuzz:
texts with quotes, dollars, backticks, line breaks and the like in them are written into a command by the renderer
and handed to PowerShell's own parser, which must find one command with one text that is the very text handed in.

PARSING RUNS FOR REAL, AND NOTHING ELSE DOES: the rendered commands are handed to PowerShell's parser as plain
data through VisionClaw's fixed helper, which runs none of them. Without Windows PowerShell the fuzz is skipped.

  python tests/test_psforms.py
"""
import os
import random
import sys

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import psabilities, pscheck, psforms

P = psforms.parseParam


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def refused(param, value, fields=()):
	try:
		psforms.rendered(param, value, fields)
	except psforms.FormError:
		return True
	return False


def testKinds():
	text = P("text | string | the words")
	check(psforms.rendered(text, "a'b") == "'a''b'", "a single quote is written twice")
	check(psforms.rendered(text, "it\u2019s \u2018x\u2019 \u201ay\u201b") == "'it\u2019\u2019s \u2018\u2018x\u2019\u2019 \u201a\u201ay\u201b\u201b'",
		"the typographic marks PowerShell takes for a single quote are written twice too")
	check(psforms.rendered(text, "$HOME `n $(1)") == "'$HOME `n $(1)'", "nothing else is changed: inside single quotes nothing is expanded")
	check(refused(text, "a\x00b") and refused(text, "x" * (psforms.MAX_TEXT + 1)) and refused(text, "   "), "a null, an endless text and an empty one")
	name = P("name | name | a name")
	check(psforms.rendered(name, "print spooler") == "'print spooler'", "a name")
	for bad in ("a*", "note?", "x[a-z]", "a`b", "a\nb", "a|b", "a;b", "a$b", "x" * 200, ""):
		check(refused(name, bad), f"a name refuses {bad!r}")
	contains = P("word | contains | a part")
	check(psforms.rendered(contains, "print") == "'*print*'", "a part of a name gets its own stars, and no others")
	check(refused(contains, "a*b") and refused(contains, "a[b]") and refused(contains, "a`b"), "no stars or brackets from outside")
	pattern = P("files | pattern | a kind of file | default *")
	check(pattern.default == "*" and psforms.rendered(pattern, "*.txt") == "'*.txt'", "a kind of file")
	check(refused(pattern, "..\\*.txt") and refused(pattern, "a/b") and refused(pattern, "*.t[x]t"), "a kind of file names no folder")
	number = P("limit | int 1 to 200 | how many | default 50; one more")
	check(psforms.rendered(number, 50) == "51" and psforms.rendered(number, "7") == "8", "one more than asked for is fetched")
	check(refused(number, 0) and refused(number, 201) and refused(number, "1; Remove-Item x") and refused(number, "ten"), "a number is a number in its range")
	choice = P("algorithm | one of SHA256, MD5 | which | default SHA256")
	check(psforms.rendered(choice, "md5") == "'MD5'", "one of the ability's own words, between quotes")
	check(refused(choice, "SHA256; x") and refused(choice, "CRC"), "nothing but the ability's own words")
	switch = P("descending | switch -Descending | largest first | after: largest first")
	check(psforms.rendered(switch, True) == "-Descending" and psforms.rendered(switch, "no") == "", "a switch is its word or nothing")
	field = P("by | field | the column")
	check(psforms.rendered(field, "length", ("Name", "Length")) == "Length", "a column of the ability's own")
	check(refused(field, "Length; x", ("Name", "Length")) and refused(field, "Size", ("Name", "Length")), "no other column")
	files = P("paths | files | the files")
	check(psforms.rendered(files, ["C:\\a b\\x.txt", "C:\\it's.txt"]) == "'C:\\a b\\x.txt', 'C:\\it''s.txt'", "every file named, with commas")
	check(refused(files, []) and refused(files, ["x.txt"]) and refused(files, ["\\\\server\\share\\x"]), "files are full paths on this computer")
	check(refused(files, ["C:\\x.txt"] * (psforms.MAX_FILES + 1)), "at most MAX_FILES")
	key = P("key | regkey | the key")
	check(psforms.rendered(key, "HKCU:\\Control Panel\\Desktop") == "'HKCU:\\Control Panel\\Desktop'", "a key of the user's own part")
	for bad in ("HKLM:\\SOFTWARE", "HKCU:\\a\\..\\b", "C:\\x", "HKCU:\\a*"):
		check(refused(key, bad), f"a registry key refuses {bad}")
	new = P("file | newfile | the new file")
	check(psforms.rendered(new, "C:\\Users\\x\\Documents\\a.txt") == "'C:\\Users\\x\\Documents\\a.txt'", "a new place, in full")
	for bad in ("a.txt", "C:\\x\\a*.txt", "C:\\x\\a[1].txt", "C:\\x\\a`b.txt", "\\\\server\\share\\a.txt"):
		check(refused(new, bad), f"a new place refuses {bad}")
	there = P("file | file | the file")
	check(psforms.rendered(there, "C:\\x\\a[1].txt") == "'C:\\x\\a[1].txt'", "what is there keeps its name: it is named with -LiteralPath")
	for line in ("x", "name | nothing | what", "a | int one to two | what", "a | string | what | sideways", "a | switch Descending | what"):
		try:
			P(line)
		except psforms.FormError:
			continue
		raise AssertionError(f"this line of fields should not be read: {line}")
	print("  every kind of field renders as one thing and refuses what it must")


def testRender():
	params = {p.name: p for p in (P("text | string | words"), P("limit | int 1 to 200 | how many | default 50; one more"),
		P("descending | switch -Descending | first"))}
	made = psforms.render("Select-String -Pattern {text} | Select-Object -First {limit} | Sort-Object {descending}", params,
		{"text": "to'do", "limit": 5})
	check(made == "Select-String -Pattern 'to''do' | Select-Object -First 6 | Sort-Object", made)
	check(psforms.holes("a {x} b {y} {x}") == ["x", "y"], "the holes, each once")
	for values in ({"limit": 5}, {"text": "x", "limit": None}):
		try:
			psforms.render("{text} {limit}", params, values)
		except psforms.FormError:
			continue
		raise AssertionError("a missing value must be refused")
	try:
		psforms.render("{nothing}", params, {})
		raise AssertionError("a hole without a field must be refused")
	except psforms.FormError:
		pass
	check(psforms.properties("Name, Length") == ["Name", "Length"], "columns")
	try:
		psforms.properties("Name, Len gth; x")
		raise AssertionError("a column's name must be plain")
	except psforms.FormError:
		pass
	print("  an ability's text is filled in, a switch that is off leaves nothing, a missing value is refused")


def testWords():
	S = psforms.scriptOf
	check(S("run this powershell: Get-Date -Format yyyy-MM-dd") == "Get-Date -Format yyyy-MM-dd", "after the colon, to the end")
	check(S("Run this PowerShell command: Get-ChildItem | Measure-Object") == "Get-ChildItem | Measure-Object", "a pipe is the script's own")
	check(S("please execute the following power shell script: $x = 1; $x") == "$x = 1; $x", "semicolons too")
	check(S("run this ps code: `Get-Date`") == "Get-Date", "backticks around all of it are no part of it")
	check(S("here is a powershell script ```powershell\nGet-Date\n``` run it") == "Get-Date", "between fences")
	for none in ("open powershell", "what is powershell", "Get-Date", "run Get-Date", "list my services with powershell",
			"type Get-Date into powershell", "how do I run this powershell: thing"[:20]):
		check(S(none) is None, f"no script is handed over by: {none}")
	check(psforms.afterWords("find the lines that mention budget in my notes folder", ("mention",)) == "budget", "after a word")
	check(psforms.afterWords("which files in documents have the word invoice in them", ("the word",)) == "invoice", "in them is no part of it")
	check(psforms.afterWords('search for "to do, soon" in my notes folder', ("search for",)) == "to do, soon", "a quoted text is taken whole")
	check(psforms.beforeWords("is the print spooler service running", ("service",)) == "print spooler", "before a word")
	# 2026-11-24: a name at the very start of the words ("chrome is not responding"), a lone "it" that only points back,
	# and "the program" before a program's name (found with the ability end-program).
	check(psforms.beforeWords("chrome is not responding", ("is not responding",), start=True) == "chrome", "a name at the start")
	check(psforms.beforeWords("notepad is hung, end it", ("is hung",), start=True) == "notepad", "a name at the start, before a comma")
	check(psforms.beforeWords("chrome is not responding", ("is not responding",)) is None, "only where asked for")
	check(psforms.afterWords("notepad is hung, end it", ("end",)) is None, "a lone it is no value")
	check(psforms.afterWords("kill the program spotify", ("kill",)) == "spotify", "the program is no part of the name")
	check(psforms.afterWords("force close the app teams", ("force close",)) == "teams", "nor is the app")
	check(psforms.afterWords("search for the program files folder", ("search for",)) == "the program files folder", "more words after it: as before")
	ending = psabilities.Abilities().get("end-program").params["name"]
	for said, name in (("force close notepad", "notepad"), ("notepad is hung, end it", "notepad"),
			("kill the program spotify", "spotify"), ("chrome is not responding", "chrome")):
		check(psforms.fromWords(ending, said) == name, (said, psforms.fromWords(ending, said)))
	check(psforms.numberIn("the first ten lines of report2.txt") == 10 and psforms.numberIn("the last 20 lines") == 20, "a number, not one of a file's name")
	check(psforms.fileNames("are old.txt and new.txt the same") == ["old.txt", "new.txt"], "names with an ending")
	check(psforms.quoted("the line \"buy stamps\" please") == ["buy stamps"], "what is between quotes")
	check(psforms.inWords("Budget", "lines that mention budget") and not psforms.inWords("salary", "lines that mention budget"), "a model's words must be the user's")
	limit = P("count | int 1 to 500 | how many | default 10")
	check(psforms.fromWords(limit, "the first ten lines") == 10 and psforms.fromWords(limit, "the first lines") is None, "a number from the words")
	check(psforms.fromWords(P("files | pattern | kind | default *"), "all the text files in downloads") == "*.txt", "a kind of file said as a word")
	check(psforms.fromWords(P("algorithm | one of SHA256, MD5 | which | default SHA256"), "the md5 of setup.exe") == "MD5", "one of the words, where exactly one is said")
	check(psforms.fromWords(P("command | name | the command"), "what does the powershell command Get-ChildItem do") == "Get-ChildItem", "a command's name")
	print("  a script handed over is read from the user's words; fields are read from them by plain code")


ALPHABET = list("abc XYZ019") + list("'\"`$;|&(){}[]<>#@%!?*\\/,.=+-:~^") + ["\u2018", "\u2019", "\u201a", "\u201b", "\u201c", "\u201d", "\n", "\r\n", "\t",
	"$(", "`n", "''", "'; Remove-Item x #", "\u00e4", "\u65e5\u672c", "\U0001F600", "$env:TEMP", "@(", "@'\n", "'@", "--%", "\u2028"]


def testFuzz():
	if psrun.powershellPath() is None:
		print("  SKIPPED: Windows PowerShell is not on this computer, so nothing was handed to its parser")
		return
	rng = random.Random(20261120)
	texts = ["'", "''", "'''", "\u2019", "$(Get-Date)", "'; Remove-Item C:\\x -Recurse; '", "`'", "a\nb", "\"", "x" * 1500,
		"' | Out-File x.txt #", "\u2018\u2019\u201a\u201b", "$x = 1", "@'\nhere\n'@", "';`'\u2019;'"]
	while len(texts) < 400:
		text = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(1, 40)))
		if text.strip() and "\x00" not in text:
			texts.append(text)
	param = P("text | string | words")
	scripts = ["Write-Output -InputObject " + psforms.rendered(param, text) for text in texts]
	wrong = []
	for start in range(0, len(scripts), 200):
		facts = pscheck.parseMany(scripts[start:start + 200], psrun.program)
		for text, script, fact in zip(texts[start:start + 200], scripts[start:start + 200], facts):
			commands = fact.get("commands") or []
			bound = (commands[0].get("bound") or {}).get("InputObject") if len(commands) == 1 else None
			if fact.get("failed") or fact.get("errors") or bound is None or bound.get("k") != "const" or bound.get("q") != "SingleQuoted" or bound.get("v") != text:
				wrong.append(f"{text!r} became {script!r}: {len(commands)} commands, errors {fact.get('errors')}, bound {bound}")
			elif fact.get("variables") or fact.get("calls") or fact.get("redirs") or fact.get("written"):
				wrong.append(f"{text!r}: the parser found more than one text in it")
	check(not wrong, f"{len(wrong)} of {len(texts)} texts were not one text to PowerShell:\n  " + "\n  ".join(wrong[:10]))
	# Lists of files, names with stars of the renderer's own, and a whole ability's text.
	files = P("paths | files | the files")
	names = ["C:\\a b\\it's.txt", "C:\\x\\a[1] $y.txt", "C:\\x\\`tick`.txt", "C:\\x\\\u2019q\u2019.txt"]
	facts = pscheck.parseMany(["Select-String -LiteralPath " + psforms.rendered(files, names) + " -Pattern 'x' -SimpleMatch"], psrun.program)[0]
	command = (facts.get("commands") or [{}])[0]
	check(len(facts.get("commands") or []) == 1 and not facts.get("errors") and not command.get("bindErrors"), "a list of files is one list to one command")
	print(f"  {len(texts)} texts with quotes, dollars, backticks and line breaks each reached PowerShell's parser as one text of one command; none was run")


def main():
	print("Forms that plain code turns into PowerShell")
	testKinds()
	testRender()
	testWords()
	testFuzz()
	print("OK")


if __name__ == "__main__":
	sys.exit(main())
