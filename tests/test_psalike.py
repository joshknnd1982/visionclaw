# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The closest similar tool or command when one is missing (claw/psalike.py): every family of the table, the
commands nearest to a made-up name among those a stand-in PowerShell has, which tool the user's words name, and
the sentences for the user and for a model. Plain Python; nothing is run and no PowerShell is started.

  python tests/test_psalike.py
"""
import re

import harness  # noqa: F401
from visionClaw.claw import psalike, psfacts, toolpacks


def check(condition, message):
	if not condition:
		raise AssertionError(message)


COMMANDS = (
	"Get-ChildItem Get-Content Get-Process Stop-Process Get-Service Stop-Service Start-Service Restart-Service Select-String "
	"Measure-Object Sort-Object Group-Object Compare-Object ForEach-Object Tee-Object New-Item Get-PSDrive Get-Volume Get-Disk "
	"Get-Command Get-FileHash ConvertFrom-Json ConvertFrom-Csv Compress-Archive Expand-Archive Get-Help Get-ComputerInfo "
	"Copy-Item Move-Item Get-Location Write-Output Get-Date Start-Sleep Split-Path Resolve-Path Get-Item Get-NetAdapter "
	"Get-NetIPAddress Get-Printer Get-ScheduledTask Get-EventLog Get-WinEvent Get-LocalUser Get-TimeZone Set-TimeZone").split()


class Facts(psfacts.Facts):
	"""What a made-up PowerShell has: the commands above, three short names and a few programs. Nothing is asked."""

	def __init__(self, commands=COMMANDS, programs=("findstr.exe", "where.exe", "fc.exe", "certutil.exe", "tar.exe", "whoami.exe", "hostname.exe", "taskkill.exe")):
		self.path, self.program, self.clock = "", None, (lambda: 0)
		self.data = {
			"commands": [{"n": name, "t": "Cmdlet", "m": "Made.Up"} for name in commands],
			"aliases": [{"n": "ls", "d": "Get-ChildItem"}, {"n": "cat", "d": "Get-Content"}, {"n": "gsv", "d": "Get-Service"}],
			"programs": list(programs), "version": "5.1", "when": 0}


FACTS = Facts()


def testFamilies():
	names = psalike.families()
	check(len(psalike.FAMILIES) >= 40 and names["rg"] == "grep" and names["wget"] == "curl" and names["md5sum"] == "sha256sum", "other names lead to their family")
	for name, family in psalike.FAMILIES.items():
		check(family["does"] and family["does"][0].islower() and not family["does"].endswith("."), f"{name}: what it is for is a plain clause")
		check(family.get("like") or family.get("none"), f"{name}: something does its job here, or it says why nothing does")
		for like in family.get("like", ()):
			check(like.kind in (psalike.POCKET, psalike.POWERSHELL, psalike.PROGRAM, psalike.LANGUAGE), f"{name}: {like.name} has a kind")
			check(like.says.endswith(".") and len(like.says) < 260, f"{name}: {like.name} is said in a short sentence")
			for banned in ("click", "look at", "you can see", "`", "|", "$_", "{", "}"):
				check(banned not in like.says, f"{name}: {like.name} is said without code and without anything that needs sight")
			if like.kind == psalike.POWERSHELL:
				check(re.match(r"^[A-Z][A-Za-z]+-[A-Z][A-Za-z]+$", like.name), f"{name}: {like.name} is a PowerShell command's own name")
				check(FACTS.has(like.name), f"{name}: {like.name} is among the commands the stand-in PowerShell has")
	# Every family gives an answer: what is here and does the same job first, at most three said.
	for name in psalike.FAMILIES:
		found = psalike.closest(name, FACTS)
		text = psalike.said(found)
		check(text.startswith(f"{name} is not on this computer.") and found.does in text, f"{name}: said as missing, with what it is for")
		check(found.here or found.none, f"{name}: something is suggested")
		same = [like.same for like in found.here]
		check(same == sorted(same, reverse=True), f"{name}: the same job comes before part of it")
		named = sum(text.count(like.name + " ") > 0 for like in found.here)
		check(named <= psalike.MOST_SAID, f"{name}: at most three are said")
	# What changes something says that it is asked about; what VisionClaw never does says what it does instead.
	check("Recycle Bin" in psalike.said(psalike.closest("rm", FACTS)), "rm: nothing is deleted for good")
	check("never go online" in psalike.said(psalike.closest("curl", FACTS)) and "never go online" in psalike.said(psalike.closest("wget", FACTS)), "curl and wget: nothing goes online")
	check("asks first" in psalike.said(psalike.closest("kill", FACTS)) and "never ends NVDA" in psalike.said(psalike.closest("kill", FACTS)), "kill: asked, and never NVDA")
	# What is not on this computer is left out of what is suggested.
	bare = Facts(commands=["Get-Content"], programs=())
	here = [like.name for like in psalike.closest("grep", bare).here]
	check(here == ["VisionClaw's own tool"], f"only what is really here is suggested: {here}")
	print(f"  {len(psalike.FAMILIES)} families, each with what does its job here, the same job first, at most three said, nothing that is not here")


def testNeighbours():
	for name, wanted in (
			("Get-Servic", "Get-Service"),              # a letter missing
			("Get-Services", "Get-Service"),            # the plural
			("Show-Service", "Get-Service"),            # the same noun, another verb
			("Get-DiskSpace", "Get-Disk"),              # the same verb, a noun that shares a word
			("Get-NetworkAdapter", "Get-NetAdapter"),   # the same verb, the rare word of the noun
			("gsv", "Get-Service"),                     # a short name
			("Get-Volumes", "Get-Volume")):
		found = psalike.neighbours(name, FACTS)
		check(wanted in found, f"{name}: {wanted} is among the nearest, not only {found}")
		check(len(found) <= psalike.MOST_SAID and name not in found, f"{name}: at most three, never itself")
	check(psalike.neighbours("Frobnicate-Quux", FACTS) == [], "nothing near is nothing")
	check(psalike.neighbours("Get-Service", None) == [], "without facts, nothing")
	found = psalike.closest("Get-DiskSpace", FACTS)
	check(not found.family and "Get-Disk" in found.near and "Get-Disk" in psalike.said(found) and "Get-Disk" in psalike.hint(found), "a made-up command gets its nearest real neighbour, for the user and for a model")
	print("  a made-up command gets a sensible neighbour: by spelling, by its noun, by its verb with a noun of the same words, by a short name")


def testNamed():
	for request, tool in (
			("use grep to find the lines that mention budget in my work folder", "grep"),
			("with sha256sum, what's the checksum of setup.exe", "sha256sum"),
			("run wc on report.txt", "wc"), ("show me minutes.txt with the tac tool", "tac"), ("number the lines of draft.txt with nl", "nl"),
			("grep for dentist in my documents folder", "grep"), ("what does the sort command do", "sort"), ("the tool called head", "head"),
			("find.exe is it here", "find"), ("with coreutils sort", "sort"), ("using jq read the theme", "jq"), ("what is the nl command for", "nl")):
		check(psalike.toolNamed(request) == tool, f"{request!r} names {tool}, not {psalike.toolNamed(request)}")
	# An everyday word that is also a tool's name is no tool by itself, and a question word before "tool" is none.
	for request in (
			"sort this column by date", "find my file called budget", "use find to look for it", "go to the head of the list", "what's the date",
			"which tool should i use", "show me more tools", "cut this line", "with more detail please", "run the test again", "make a folder",
			"by date", "tell me the tail of the story", "use the link", "what tools did you download", "touch nothing", "open the command line",
			"use powershell to list my files", "with a powershell command", "the command line tools"):
		check(psalike.toolNamed(request) is None, f"{request!r} names no tool, not {psalike.toolNamed(request)}")
	check(psalike.mentioned("what can i use instead of grep") == "grep" and psalike.mentioned("is jq installed on this pc") == "jq", "a tool named anywhere, where it is no everyday word")
	check(psalike.mentioned("which tool that i already have is most similar to wget") == "wget", "which tool is no tool; wget is")
	check(psalike.mentioned("what is the closest thing to sort") is None, "an everyday word alone is still no tool")
	check(set(toolpacks.COMMANDS) <= psalike.names(), "a pack's commands are tools' names")
	print("  which tool the words name: as the means, by saying tool or command, at the start; never an everyday word alone")


def testSentences():
	def resolve(name):
		return (r"C:\Program Files\Git\usr\bin\grep.exe", "It did not come from VisionClaw.") if name == "grep" else None

	def pack(name):
		return {"name": "Microsoft Coreutils for Windows", "publisher": "Microsoft", "count": 78, "installed": False} if name in toolpacks.COMMANDS else None
	here = psalike.said(psalike.closest("grep.exe", FACTS, resolve, pack))
	check(here == r"grep is on this computer, at C:\Program Files\Git\usr\bin\grep.exe. It did not come from VisionClaw.", here)
	missing = psalike.said(psalike.closest("tac", FACTS, None, pack))
	check("tac is not on this computer" in missing and "VisionClaw can also download tac" in missing and "It asks you first" in missing and "download tac" in missing, missing)
	missing = psalike.said(psalike.closest("grep", FACTS, None, pack))
	check(missing.index("VisionClaw's own tool") < missing.index("Select-String") < missing.index("VisionClaw can also download grep"), "what is here first, the download last")
	check("findstr" not in missing, "with a download to name, two that are here and the download: three in all")
	check("findstr" in psalike.said(psalike.closest("grep", FACTS)), "without a download, three that are here")
	# For a model: one sentence, names of things that exist, no code, no VisionClaw's own tool (a script cannot call it).
	for name in psalike.FAMILIES:
		text = psalike.hint(psalike.closest(name, FACTS))
		check(text.count(".") <= 2 and "VisionClaw's own tool" not in text and "`" not in text and "|" not in text and "$" not in text, f"{name}: the hint is one plain sentence: {text}")
	check(psalike.hint(psalike.closest("grep", FACTS)) == "grep is not on this computer. What does the same job here: Select-String, findstr.", "the hint for grep")
	print("  the sentences: here with its place, missing with what is closest and what could be downloaded; a model gets names only")


def main():
	testFamilies()
	testNeighbours()
	testNamed()
	testSentences()
	print("OK")


if __name__ == "__main__":
	main()
