# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - what the PowerShell on this computer knows: which commands and command-line programs are here,
# their short names, PowerShell's version and its script policy (docs/skillschain.md, Part 03, section 4; Phase 3
# of the plan). "Nothing is taken from a list written in advance": the facts are asked of the running PowerShell
# and kept in data/powershell/facts.json, so that a question is answered at once the next time.
#
# They are asked with two fixed programs of VisionClaw's own, run the way the checker's helper is run
# (psrun.program): the text below is never a model's, nothing is spliced into it, and what the user named reaches
# it as plain data. Both only read: Get-Command, Get-ExecutionPolicy -List, $PSVersionTable, Get-Help for one
# name (the help files on this computer; never -Online). Nothing is changed, and the script policy is only
# reported. They run only when a request needs them, never when VisionClaw starts.
#
# What the facts are used for: answers about PowerShell itself said by plain code (the abilities with a `facts:`
# line), the names a form may hold where a command is asked for (names), passages for a question that names
# PowerShell (passages), and the nearest names where something is not here (nearest).
# No NVDA dependencies; the runner is handed in.

import difflib
import json
import os
import re
import time

from . import safewrite

FILE = "facts.json"
# How old the kept facts may be before they are asked for again, and how large the file may be.
FRESH_SECONDS = 7 * 24 * 3600
MAX_BYTES = 3 * 1024 * 1024
GATHER_SECONDS = 90
HELP_SECONDS = 40
PASSAGE_CHARS = 340

GATHER_PROGRAM = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$r = @{}
$r.version = $PSVersionTable.PSVersion.ToString()
$r.edition = [string]$PSVersionTable.PSEdition
$r.policy = @(Get-ExecutionPolicy -List | ForEach-Object { @{ scope = [string]$_.Scope; policy = [string]$_.ExecutionPolicy } })
$r.commands = @(Get-Command -CommandType Cmdlet, Function | ForEach-Object { @{ n = [string]$_.Name; t = [string]$_.CommandType; m = [string]$_.Source } })
$r.aliases = @(Get-Command -CommandType Alias | ForEach-Object { @{ n = [string]$_.Name; d = [string]$_.Definition } })
$r.programs = @(Get-Command -CommandType Application | ForEach-Object { [string]$_.Name } | Sort-Object -Unique)
$r | ConvertTo-Json -Depth 4 -Compress
"""

HELP_PROGRAM = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$name = [System.Management.Automation.WildcardPattern]::Escape([string]$VCPayload)
$r = @{ found = $false }
$c = Get-Command -Name $name -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -ne $c) {
	$r.found = $true
	$r.name = [string]$c.Name
	$r.type = [string]$c.CommandType
	$r.module = [string]$c.Source
	if ($c.CommandType -eq 'Alias') { $r.definition = [string]$c.Definition; $c = Get-Command -Name ([System.Management.Automation.WildcardPattern]::Escape([string]$c.Definition)) -ErrorAction SilentlyContinue | Select-Object -First 1 }
	if ($null -ne $c -and $c.CommandType -ne 'Application') {
		$r.parameters = @($c.Parameters.Keys | ForEach-Object { [string]$_ })
		$h = Get-Help -Name $c.Name -ErrorAction SilentlyContinue | Select-Object -First 1
		if ($null -ne $h) { $r.synopsis = ([string]$h.Synopsis).Trim() }
	}
}
$r | ConvertTo-Json -Depth 3 -Compress
"""

# Parameters every command has; they say nothing about one command.
COMMON = frozenset((
	"verbose", "debug", "erroraction", "warningaction", "informationaction", "errorvariable", "warningvariable",
	"informationvariable", "outvariable", "outbuffer", "pipelinevariable", "whatif", "confirm"))


class FactsError(Exception):
	"""The facts could not be had. The message is a plain sentence for the user."""


def _json(done, what):
	ended = getattr(done, "ended", "")
	out = getattr(done, "out", "") or ""
	start = out.find("{")
	if ended or start < 0:
		why = getattr(done, "problem", "") or " ".join((getattr(done, "err", "") or "").split())[:300]
		raise FactsError(f"PowerShell could not be asked {what}" + (f" ({ended}{': ' + why if why else ''})." if ended or why else "."))
	try:
		return json.loads(out[start:])
	except ValueError:
		raise FactsError(f"PowerShell's answer about {what} could not be read.")


class Facts:
	"""folder: where facts.json is kept (data/powershell). program: the runner for VisionClaw's own fixed programs
	(psrun.program). clock: for tests."""

	def __init__(self, folder, program, clock=time.time):
		self.path = os.path.join(folder, FILE) if folder else ""
		self.program, self.clock = program, clock
		self.data = None

	# Having them.

	def load(self):
		"""The kept facts, or None where there are none that can be read."""
		if self.data is not None:
			return self.data
		try:
			if self.path and os.path.getsize(self.path) <= MAX_BYTES:
				with open(self.path, encoding="utf-8") as f:
					found = json.load(f)
				if isinstance(found, dict) and isinstance(found.get("commands"), list):
					self.data = found
		except (OSError, ValueError):
			pass
		return self.data

	def fresh(self):
		found = self.load()
		return found is not None and self.clock() - float(found.get("when") or 0) < FRESH_SECONDS

	def gather(self, cancel=None):
		"""Ask the running PowerShell, and keep what it said. Raises FactsError."""
		found = _json(self.program(GATHER_PROGRAM, "", cancel=cancel, timeout=GATHER_SECONDS), "what it has")
		if not isinstance(found.get("commands"), list):
			raise FactsError("PowerShell's answer about what it has could not be read.")
		found["when"] = self.clock()
		self.data = found
		if self.path:
			try:
				os.makedirs(os.path.dirname(self.path), exist_ok=True)
				text = json.dumps(found, ensure_ascii=False)
				if len(text.encode("utf-8")) <= MAX_BYTES:
					safewrite.writeText(self.path, text, suffix=".part", encoding="utf-8")
			except OSError:
				pass  # kept in memory for now; a file that cannot be written is no fault
		return found

	def ensure(self, cancel=None):
		"""The facts: those kept where they are fresh, else asked for now."""
		return self.load() if self.fresh() else self.gather(cancel)

	def forget(self):
		self.data = None
		try:
			if self.path and os.path.isfile(self.path):
				os.remove(self.path)
		except OSError:
			pass

	# Reading them.

	def names(self):
		"""Every command's name that is here, for a form that may hold only names that exist."""
		found = self.load() or {}
		return [entry.get("n", "") for entry in found.get("commands") or ()]

	def _all(self):
		found = self.load() or {}
		commands = {str(entry.get("n", "")).lower(): entry for entry in found.get("commands") or ()}
		aliases = {str(entry.get("n", "")).lower(): entry for entry in found.get("aliases") or ()}
		programs = {os.path.splitext(str(name).lower())[0]: str(name) for name in found.get("programs") or ()}
		return commands, aliases, programs

	def has(self, name):
		commands, aliases, programs = self._all()
		low = str(name or "").lower()
		return low in commands or low in aliases or os.path.splitext(low)[0] in programs

	def nearest(self, name, most=3):
		"""Names that are here and are written nearly like one that is not."""
		commands, aliases, programs = self._all()
		pool = {key: entry.get("n", key) for key, entry in commands.items()}
		pool.update({key: entry.get("n", key) for key, entry in aliases.items()})
		pool.update({key: value for key, value in programs.items()})
		return [pool[key] for key in difflib.get_close_matches(str(name or "").lower(), list(pool), n=most, cutoff=0.72)]

	# Sentences, said by plain code.

	def versionText(self, cancel=None):
		found = self.ensure(cancel)
		return (
			f"This computer has Windows PowerShell {found.get('version', 'of a version that could not be read')}"
			+ (f" ({found.get('edition')} edition)" if found.get("edition") else "")
			+ ". VisionClaw writes every command for this PowerShell.")

	def policyText(self, cancel=None):
		found = self.gather(cancel)  # a policy can change; it is always read now
		lines = [f"{entry.get('scope')}: {entry.get('policy')}" for entry in found.get("policy") or ()]
		if not lines:
			return "PowerShell did not say its script policy."
		return (
			"PowerShell's script policy, from the level that counts first to the last:\n" + "\n".join(lines)
			+ "\nVisionClaw never changes it and does not need it changed: it hands PowerShell its commands as text, "
			"not as a script file.")

	def hereText(self, name, cancel=None):
		self.ensure(cancel)
		commands, aliases, programs = self._all()
		low = str(name or "").strip().lower()
		stem = os.path.splitext(low)[0]
		if low in aliases:
			return f"{name} is here as a short name in PowerShell for {aliases[low].get('d')}. It is not a program of its own."
		if low in commands:
			entry = commands[low]
			return f"{entry.get('n')} is here: a PowerShell {str(entry.get('t', 'command')).lower()}" + (f" of the module {entry.get('m')}." if entry.get("m") else ".")
		if stem in programs:
			return f"{programs[stem]} is on this computer, as a program Windows finds by its name."
		near = self.nearest(low)
		return (
			f"{name} is not on this computer: it is no PowerShell command and no program Windows finds by its name."
			+ (f" The nearest names that are here: {', '.join(near)}." if near else ""))

	def commandsText(self, word, cancel=None, most=60):
		self.ensure(cancel)
		commands, _aliases, _programs = self._all()
		low = str(word or "").strip().lower()
		stem = low[:-1] if len(low) > 3 and low.endswith("s") else low
		found = sorted(entry.get("n", "") for key, entry in commands.items() if stem and stem in key)
		if not found:
			return f"No PowerShell command on this computer has {word} in its name."
		more = len(found) > most
		head = f"{len(found)} PowerShell commands on this computer have {word} in their names" + (f"; these are the first {most}" if more else "") + ":"
		return head + "\n" + "\n".join(found[:most])

	def aliasText(self, name, cancel=None):
		self.ensure(cancel)
		_commands, aliases, _programs = self._all()
		low = str(name or "").strip().lower()
		if low in aliases:
			return f"In PowerShell, {name} is a short name for {aliases[low].get('d')}."
		return f"{name} is not a short name of a PowerShell command on this computer."

	def commandText(self, name, cancel=None):
		"""What one command does and which parameters it takes, from the help on this computer."""
		found = _json(self.program(HELP_PROGRAM, str(name), cancel=cancel, timeout=HELP_SECONDS), f"about {name}")
		if not found.get("found"):
			self.ensure(cancel)
			near = self.nearest(name)
			return f"There is no command called {name} on this computer." + (f" The nearest names that are here: {', '.join(near)}." if near else "")
		parts = [f"{found.get('name')} is a PowerShell {str(found.get('type') or 'command').lower()}" + (f" of the module {found.get('module')}." if found.get("module") else ".")]
		if found.get("definition"):
			parts.append(f"It is a short name for {found['definition']}.")
		synopsis = " ".join(str(found.get("synopsis") or "").split())
		if synopsis and not synopsis.lower().startswith(str(found.get("name", "")).lower() + " ["):
			parts.append("What it does, in the words of its own help: " + synopsis)
		elif found.get("type") != "Application":
			parts.append("The help files for it are not on this computer, so only its parameters are known.")
		parameters = [p for p in found.get("parameters") or () if str(p).lower() not in COMMON]
		if parameters:
			parts.append(f"Its parameters: {', '.join(parameters)}.")
		return " ".join(parts)

	def parameters(self, name, cancel=None):
		"""The parameters one command takes, as the PowerShell on this computer says, without those every command
		has; empty where there is no such command. Asked with VisionClaw's own fixed program, which only reads."""
		found = _json(self.program(HELP_PROGRAM, str(name), cancel=cancel, timeout=HELP_SECONDS), f"about {name}")
		if not found.get("found"):
			return []
		return [str(p) for p in found.get("parameters") or () if str(p).lower() not in COMMON]

	def passages(self, question, most=3):
		"""Short passages about the commands a question names, from the kept facts only: nothing is asked of
		PowerShell here. [(title, text)]; empty where the question names no command that is here."""
		found = self.load()
		if not found:
			return []
		commands, aliases, _programs = self._all()
		out = []
		for name in re.findall(r"\b[A-Za-z]{2,12}-[A-Za-z]{2,30}\b", str(question or "")):
			entry = commands.get(name.lower())
			if entry and len(out) < most:
				text = f"{entry.get('n')} is a PowerShell {str(entry.get('t', 'command')).lower()} on this computer" + (
					f", of the module {entry.get('m')}." if entry.get("m") else ".")
				out.append((f"From PowerShell on this computer: {entry.get('n')}", text[:PASSAGE_CHARS]))
		if re.search(r"\bpower\s?shell\b", str(question or ""), re.IGNORECASE) and re.search(r"\bversion\b", str(question or ""), re.IGNORECASE):
			out.append(("From PowerShell on this computer: its version", f"This computer has Windows PowerShell {found.get('version')}."))
		return out[:most]
