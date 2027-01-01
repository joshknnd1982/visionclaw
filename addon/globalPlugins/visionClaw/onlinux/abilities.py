# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - VisionClaw's abilities (claw/psabilities.py) without PowerShell. The same abilities, with the same words
# that ask for them and the same fields: what VisionClaw's own pocket tools do is done as on Windows; what a PowerShell text
# finds out there is found out by looks.py, and what one changes is done by doings.py, after a question. Here is what each
# ability is called and says on Linux where the Windows words would be false, and what takes a request through its links.
#
# An ability that is about Windows itself stays, so that asking for it is answered: that this is only there on Windows.

import csv
import io
import re

from ..claw import debuglog, host, pocket
from . import doings, looks

ONLY_WINDOWS = {
	"hide-file-extensions": ("hiding the endings of files", "The file manager here always shows a file's whole name, which is also what tells you a program from a text."),
	"show-file-extensions": ("showing the endings of files as a setting", "The file manager here always shows a file's whole name, with its ending."),
	"registry-value": ("reading the registry", "Linux has none: programs keep their settings in files, most of them in the folder .config of your home folder."),
	"taskbar-alignment": ("saying whether the taskbar's buttons are at the left or in the centre", "That is a setting of Windows 11. The bar of this desktop has its own settings."),
	"modules-list": ("listing the modules of PowerShell", "PowerShell is not a part of this computer."),
	"script-policy": ("saying which PowerShell scripts may run", "PowerShell is not a part of this computer."),
	"powershell-version": ("saying which PowerShell this computer has", "PowerShell is not a part of this computer. Commands run in bash here."),
	"alias-of": ("saying what a short name stands for in PowerShell", "PowerShell is not a part of this computer. To hear what a command of Linux does, ask what it does, by its name."),
	"command-facts": ("saying what a PowerShell command does", "PowerShell is not a part of this computer. To hear what a command of Linux does, ask what it does, by its name."),
	"commands-for": ("finding PowerShell commands", "PowerShell is not a part of this computer. Say in your own words what you want done on the command line, and Goose works it out with your model."),
}

_STARTED = "{ProcessName}, number {Id}: its file is {Path:or}. Started {StartTime:or}. It uses {WorkingSet64:size}. Its windows: {MainWindowTitle:or}. It is {Responding}."
# {ability: what is different on Linux}. "when" is added to the words that ask for it; "params" replaces the fields named; the rest stands in place of the Windows text.
TEXTS = {
	"battery-state": {"none": "The system reports no battery."},
	"bios-facts": {"none": "The system names no BIOS."},
	"busiest-programs": {},
	"clipboard-text": {"name": "Read the text on the clipboard", "about": "The clipboard may hold private text, so this is asked about. Linda's own command says the clipboard too: NVDA+c."},
	"colour-mode": {"name": "Say whether the desktop is dark or light", "description": "Says whether windows, menus and programs are set to a dark or a light look, and which.", "shows": ["Mode", "Look"],
		"one": "The look is {Mode}. It is called {Look}.", "about": "The look changes nothing for speech or braille; it matters to someone with some sight, and to a sighted person who helps at the screen. Sona Manager, Display, has the whole looks to choose from."},
	"drives-room": {"each": "{DriveLetter} {FileSystemLabel}: {SizeRemaining:size} free of {Size:size}"},
	"environment-variable": {"about": "A terminal may have variables that Linda was not started with."},
	"event-log-errors": {"name": "Read the latest errors of the system's journal", "description": "Reads the latest errors from the journal of the system, or from that of your own programs.",
		"when": ["system journal", "errors in the journal", "journal errors", "journalctl"], "each": "{TimeCreated}, {ProviderName}: {Message}", "none": "That journal has no errors.",
		"params": ["log | one of System, Application | whose journal: the system's, or that of your own programs | default System"], "about": "The journal is what systemd keeps of all that programs report. Read are the messages marked as an error or worse, the newest first."},
	"file-extensions-shown": {"name": "Say whether the file manager shows the endings of files", "description": "Says whether the file manager shows the endings of file names, such as .txt.", "shows": [], "one": ""},
	"graphics-card": {"description": "Names the graphics cards, with their drivers.", "each": "{Name}; the screen is {VideoModeDescription:or}", "none": "The system names no graphics card."},
	"hidden-files-shown": {"name": "Say whether the file manager shows hidden files", "description": "Says whether the file manager shows files and folders whose names begin with a dot.",
		"one": "Files and folders whose names begin with a dot are {Hidden} in the file manager. Control+H changes that for the window you are in.", "about": "On Linux a file is hidden when its name begins with a dot."},
	"installed-programs": {"description": "Lists the programs that are installed and have a place in the main menu, all of them or those with a word in their name, each with its version.",
		"each": "{DisplayName}, version {DisplayVersion:or}", "none": "No installed program has that in its name.",
		"about": "Programs of the command line without a place in the menu are not in this list: ask whether one is on this computer, by its name. Nothing is installed or removed."},
	"installed-updates": {"name": "List the versions of the system that are kept", "description": "Lists the versions of the whole system NixOS keeps, the latest first: each update and each change of its settings makes one.",
		"when": ["system updates", "updates of the system", "versions of the system", "system versions", "generations", "sona updates"], "each": "{HotFixID}, {Description}, made {InstalledOn}", "count": ("version", "versions"),
		"none": "This computer keeps no list of its updates that VisionClaw can read.", "about": "The start menu of the computer offers these versions, so that you can go back to one. Sona's own command sona undo goes back to the one before."},
	"ip-addresses": {},
	"keyboard-repeat": {"description": "Says how fast a key repeats while it is held down and how long it waits before it starts.", "shows": ["Repeat", "KeyboardSpeed", "KeyboardDelay"],
		"one": "A key that is held down {Repeat} {KeyboardSpeed} times a second, after a wait of {KeyboardDelay} milliseconds.", "about": "A longer wait helps where keys repeat before you let go."},
	"language-region": {"description": "Says which regional format programs use for dates and numbers.", "one": "The regional format is {DisplayName}, {Name}."},
	"last-restart": {"name": "Say when the computer was last started", "one": "The computer was last started on {LastBootUpTime}. It is now {LocalDateTime}."},
	"memory-modules": {"none": "The system tells the memory modules one by one only where it could read them at its start, and here it could not."},
	"mouse-settings": {"one": "The mouse buttons are {SwapMouseButtons:swapped}. The pointer's speed is {MouseSensitivity}.", "about": "What is said is what the desktop is set to now."},
	"network-adapters": {"none": "The system reports no network adapter."},
	"network-connections": {"none": "No program of yours has a connection to another computer open.", "about": "It says which programs hold a connection, not how much they send; nothing goes online for it."},
	"nvda-addon-code-search": {}, "nvda-addon-files": {}, "nvda-addon-folders": {}, "nvda-config-sections": {}, "nvda-profiles-list": {},
	"nvda-program-facts": {"name": "Say what the system knows about NVDA itself", "when": ["linda itself", "linda running from", "linda runs from", "memory does linda use", "memory is linda using", "linda from outside"], "description": "Says where NVDA runs from, its version, when it was started and how much memory it uses.",
		"one": "NVDA is running. Its program file is {Path:or}. Its version is {Version:or}. It was started on {Started:or}. It uses {Memory:size} of memory.",
		"about": "This is what the system knows of NVDA as a program. What NVDA has and uses inside, such as its synthesizer, add-ons and settings, is asked of NVDA itself, in plain words. VisionClaw never ends or restarts NVDA."},
	"path-folders": {},
	"power-plan": {"name": "Say the power mode", "description": "Says which power mode the computer uses now.", "when": ["power mode", "power profile"], "lead": "", "none": "The system named no power mode."},
	"power-plans-list": {"name": "List the power modes", "description": "Lists the power modes this computer has, and which is in use.", "when": ["power modes", "power profiles", "list the power modes", "power modes are there"], "lead": "", "none": "The system named no power mode.",
		"about": "Sona Manager, Power, has them to choose from."},
	"printers-list": {},
	"processor-facts": {"one": "{Name}, {NumberOfCores} cores, {NumberOfLogicalProcessors} logical processors, {MaxClockSpeed}."},
	"program-facts": {"description": "Says where a running program's file is, when it was started, how much memory it uses, the titles of its windows and what it is doing.", "params": ["name | name | the program's name | after: the program, about program, about"], "each": _STARTED,
		"about": "The name is the program file's own, as firefox or pluma, or the name the main menu has for it."},
	"program-running": {"params": ["name | name | the program's name | before: running, is running"], "about": "The name is the program file's own, as firefox or pluma, or the name the main menu has for it."},
	"programs-with-windows": {"when": ["running programs have", "programs have a window"], "none": "The system named no program with a window.", "about": "A program's name here is its file's name, which is what to say when asking about one program. Alt+Tab moves between these windows."},
	"scheduled-tasks": {"name": "List what runs at set times", "description": "Lists what the system and you have running by itself at set times: systemd's timers and your crontab.", "when": ["systemd timers", "timers of the system", "cron jobs", "crontab", "runs at set times"],
		"each": "{TaskName}, one of {TaskPath}, {State}", "count": ("thing", "things"), "none": "Nothing runs at set times.", "about": "VisionClaw only lists them; it never makes or changes one."},
	"security-status": {"name": "Say whether there is a virus scanner", "description": "Says whether a virus scanner is on this computer and whether it is watching.", "when": ["virus scanner", "clamav", "virus scan"], "shows": [], "one": "", "none": "The system says nothing about a virus scanner.", "about": "VisionClaw only reads this and never changes a security setting."},
	"service-state": {}, "services-list": {"description": "Lists the services of the system and your own that are running, or those that are stopped."},
	"sound-devices": {"description": "Lists the speakers, headphones and microphones there are now.", "each": "{FriendlyName}, {Status}", "none": "The system reports no sound device.", "about": "VisionClaw only lists them and never turns a sound device on or off with a command."},
	"start-menu-programs": {"name": "List the programs of the main menu", "description": "Lists the programs the main menu has.", "when": ["main menu programs", "programs of the main menu", "programs in the main menu", "apps in the main menu"]},
	"startup-programs": {"name": "List what starts by itself when you sign in", "description": "Lists the programs the desktop starts by itself when you sign in.", "when": ["start with linux", "start with sona", "start with the system", "start with the desktop"],
		"count": ("program starts with the desktop", "programs start with the desktop"), "none": "Nothing starts by itself with the desktop.", "about": "VisionClaw only lists them. Turning one off is done in Sona Manager, under Startup. What starts with the computer itself are services: ask which services are running."},
	"this-program-facts": {"name": "Say what the system knows about the program in front", "description": "Says which file the program in front runs from, the package it came in, its version and when it was started.",
		"one": "This program runs from {Path:or}. The package it came in is {Product:or}, version {Version:or}. It was started on {Started:or}.", "none": "The system gave nothing for the program in front.",
		"about": "This is what the system says about the program's file. It helps when looking up why a program is hard to use: its name and version are what to search or report with."},
	"this-program-memory": {"none": "The system gave nothing for the program in front."},
	"this-program-settings-folders": {"none": "No folder with this program's name is where programs usually keep their settings. It may keep them under its maker's name, or beside its own file.",
		"about": "Looks in the folders .config and .local/share of your home folder, and among the hidden folders of the home folder itself, for folders that have the program's name in theirs. Nothing in them is read or changed. VisionClaw does not change a program's settings file: the kinds of file differ from program to program, and a wrong line can stop a program from starting."},
	"this-program-signature": {"description": "Says whether the package the program in front came in is signed, and by whom.", "shows": [], "one": "", "none": "The system gave nothing for the program in front.",
		"about": "On Linux a program's own file has no signature; the package it comes in has. A signature says who made the package and that it was not changed since; it does not say that a program is safe or accessible."},
	"time-zone": {}, "time-zones-list": {"name": "List the time zones there are", "description": "Lists the time zones the system knows, all of them or those with a word in their name, each with the name to say when setting it.", "none": "There is no time zone with that in its name.",
		"about": "The first name on each line is the one to say when setting the zone. They are named after a large city, as Europe/London."},
	"user-accounts": {"each": "{Name}, can sign in: {Enabled:yesno}"},
	"visionclaw-data-size": {}, "visionclaw-files-facts": {"about": "Most of the room is the models. Which models are stored, and removing those no longer used, is asked in plain words or done in the models window, NVDA+Alt+M. The programs that came with VisionClaw's package, such as the engine, are not counted."},
	"visionclaw-log-files": {},
	"window-controls-outside": {"name": "List the controls the system itself reports in this program", "description": "Lists what AT-SPI, the system's own interface for screen readers, reports in the window of the program in front, three levels deep.",
		"when": ["at-spi tree", "at-spi report", "controls the system reports", "controls does the system report", "from outside linda"], "each": "{LocalizedControlType:or}: {Name:or}; id {AutomationId:or}",
		"none": "The system reported no controls for this program's window. A program that draws its window itself often tells screen readers nothing.",
		"about": "One of VisionClaw's helpers, a program of its own beside NVDA, asks AT-SPI. At most 300 controls are named. Only names and kinds are read, never what is typed in a field. Controls without a name are the ones NVDA cannot name either."},
	"windows-version": {"name": "Say which system this is", "description": "Says the name and version of the system and of its kernel.", "when": ["version of linux", "linux version", "which linux", "version of sona", "sona version", "kernel version"], "one": "{Caption}, with the Linux kernel {Version}, for {OSArchitecture} processors."},
	# What changes something.
	"dark-mode-on": {"name": "Switch the desktop to a dark look", "description": "Sets windows, menus and programs to a dark look.", "about": "On the Sona Desktop it is the whole look Dark of Sona Manager, Display. Nothing changes for speech or braille. Say undo that to put back the look you had."},
	"light-mode-on": {"name": "Switch the desktop to a light look", "description": "Sets windows, menus and programs to a light look.", "about": "On the Sona Desktop it is the whole look Light of Sona Manager, Display. Nothing changes for speech or braille. Say undo that to put back the look you had."},
	"show-hidden-files": {"name": "Show hidden files in the file manager", "description": "Sets the file manager to show files and folders whose names begin with a dot.", "about": "Say undo that to have them hidden again. Control+H shows or hides them only in the window you are in."},
	"keyboard-repeat-delay": {"description": "Sets how long a held key waits before it starts to repeat, in milliseconds.", "params": ["delay | int 100 to 3000 | the wait in milliseconds, such as 500"], "about": "500 milliseconds, half a second, is the usual wait. It counts at once. Say undo that to put it back."},
	"keyboard-repeat-speed": {"description": "Sets how many times a second a key repeats while it is held down.", "params": ["speed | int 1 to 100 | how many times a second, such as 30"], "about": "30 times a second is usual. It counts at once. Say undo that to put it back."},
	"mouse-pointer-speed": {"description": "Sets how fast the mouse pointer moves, from 1, the slowest, to 10.", "params": ["speed | int 1 to 10 | the speed, from 1 to 10"], "about": "It counts at once. Say undo that to put it back."},
	"swap-mouse-buttons": {"about": "It counts at once. NVDA's own commands that press a mouse button for you follow what the desktop uses. Say undo that to put it back."},
	"unswap-mouse-buttons": {"about": "It counts at once. Say undo that to put it back."},
	"end-program": {"params": ["name | name | the program's name | after: force close, force quit, kill, end; before: is hung, is frozen, is not responding, hangs, has frozen"],
		"about": "Every running copy of that name is ended, and the program gets three seconds at most to do so by itself. To close a program the gentle way, say close and its name: that asks the program itself, and it can ask about unsaved work. VisionClaw never ends NVDA, what the desktop needs or what sound needs."},
	"open-file-with": {"description": "Opens one of your files with the program you name, instead of the program the desktop would use for it.", "params": ["program | program | the program's name, such as pluma | after: with, in, using"],
		"about": "The program is found by the name of its file; the document is found by its name in your own folders; neither is a path a model wrote. Only programs that open a window are started this way."},
	"start-with-arguments": {"params": ["program | program | the program's name, such as firefox | after: start, launch, run, open"], "about": "The argument is handed over exactly as you said it, and no command line reads it; what the program does with it is the program's own. Only programs that open a window are started this way: a command is run on the command line."},
	"set-time-zone": {"params": ["zone | string | the time zone's name, such as the names the list of time zones gives | after: zone to, to"], "about": "The name of a large city in the zone is enough, such as London. Where the system refuses the change, VisionClaw says so, and where the zone is set instead."},
	"set-region-format": {"name": "Set the regional format", "description": "Sets how programs write dates, times and numbers, by a language and country code such as en-GB.", "about": "It changes how dates and numbers are written, and so how NVDA reads them; it does not change the language of programs or of NVDA. Where the system refuses the change, VisionClaw says so, and where it is set instead."},
	"zip-files": {"about": "Hidden files are packed too; what a link leads to is left out. Nothing is written over a zip file that is there."},
	"make-text-file": {}, "make-folder": {}, "copy-file": {}, "rename-file": {"about": "Nothing is renamed over a file that is there."}, "append-line": {"about": "Say undo that to have the line taken off again."}, "text-to-clipboard": {},
	"save-as-file": {}, "list-to-clipboard": {},
	"file-facts": {"one": "{Name} is {Length:size}. It was last changed on {LastWriteTime}. It was made on {CreationTime:or}."},
	"command-here": {"description": "Says whether a command-line tool of a given name is on this computer, and what is closest to it where it is not."},
}
_ELSEWHERE = re.compile(r"PowerShell|Windows|registry|Registry|Microsoft|File Explorer|Get-|Set-|HKCU|AppData|\.exe\b")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _plain(text):
	"""What an ability says about itself, without the sentences that are about Windows or PowerShell."""
	return " ".join(sentence for sentence in _SENTENCE.split(text or "") if not _ELSEWHERE.search(sentence))


def fit(ability):
	"""An ability as it is on Linux: (the ability, "") or (None, why it is not used). Called where the abilities are loaded."""
	from ..claw import psforms
	slug, own = ability.slug, TEXTS.get(ability.slug, {})
	ability.powershell = ability.stage = ""
	if slug in ONLY_WINDOWS:
		ability.linux, ability.facts, ability.shows, ability.params, ability.one, ability.each, ability.none, ability.lead = "windows", "", [], {}, "", "", "", ""
		ability.about = host.notHere(*ONLY_WINDOWS[slug])
		return ability, ""
	elif slug in doings.SINKS:
		ability.linux = "end"
	elif slug in looks.LOOKS or slug in doings.DOINGS:
		ability.linux = "look" if slug in looks.LOOKS else "do"
	elif not (ability.pocket or ability.facts or ability.native):
		return None, "It is done with PowerShell, which is only there on Windows."
	for line in own.get("params", ()):
		param = psforms.parseParam(line)
		ability.params[param.name] = param
	ability.when += own.get("when", [])
	for name in ("shows", "count"):
		if name in own:
			setattr(ability, name, own[name])
	for name in ("name", "description", "one", "each", "none", "lead"):
		setattr(ability, name, host.asOnLinux(own.get(name, getattr(ability, name))))
	for param in ability.params.values():
		param.about = host.asOnLinux(param.about or "")
	ability.about = host.asOnLinux(own["about"] if "about" in own else _plain(ability.about))
	return ability, ""


class Job:
	"""What a look or a doing may need besides the ability's own values."""

	def __init__(self, plugin, task, onMain, agree, request, places):
		self.plugin, self.onMain, self.agree, self.places = plugin, onMain, agree, places
		self.request, self.cancel = " ".join(str(request or "").split()), getattr(task, "cancel", None)

	def mine(self, path):
		return self.places().mine(path)

	def front(self):
		"""The number of the program whose window is in front, or 0."""
		import api
		try:
			return int(self.onMain(lambda: api.getForegroundObject().processID) or 0)
		except Exception:
			return 0


def table(rows, shows):
	"""Rows as a table of text (CSV), as PowerShell's ConvertTo-Csv writes it."""
	out = io.StringIO()
	writer = csv.DictWriter(out, fieldnames=list(shows) or list(rows[0] if rows else ()), extrasaction="ignore", quoting=csv.QUOTE_ALL, lineterminator="\n")
	writer.writeheader()
	writer.writerows(rows)
	return out.getvalue()


class Doer:
	"""Takes the links of a request through what does them here (psabilities.Runner.do)."""

	def __init__(self, plugin, onMain, agree, places):
		self.plugin, self.onMain, self.agree, self.places = plugin, onMain, agree, places

	def do(self, task, links, request, data, notes):
		"""(text for the user, plain facts, what changed, files made, None), as Runner.do gives it."""
		from ..claw import psabilities
		source = links[0].ability
		job = Job(self.plugin, task, self.onMain, self.agree, request, self.places)
		data = dict(data, how="linux", risk=source.risk)
		if source.linux == "windows":
			raise psabilities.AbilityError(host.notHere(*ONLY_WINDOWS[source.slug]))
		try:
			if source.linux == "do":
				text, changed, made = doings.DOINGS[source.slug](job, **links[0].values)
				return "\n".join([text] + [note for note in notes if note]), data, changed, made, None
			return self._found(job, links, data, notes)
		except pocket.Stopped:
			return "Stopped. Nothing was changed.", data, (), (), None
		except (pocket.PocketError, OSError) as e:
			debuglog.log("abilities", f"{source.slug}: {type(e).__name__}: {e}")
			said = str(e)
			failed = psabilities.AbilityError(said + ("" if source.looks or "nothing was changed" in said.lower() else " Nothing was changed."))
			failed.tried = source.slug  # counted among how it went here
			raise failed

	def _found(self, job, links, data, notes):
		from ..claw import psabilities
		source, ends = links[0], [link for link in links if link.ability.sink]
		between = [link for link in links[1:] if not link.ability.sink]
		if source.ability.linux == "look":
			found = looks.LOOKS[source.ability.slug](job, **source.values)
			for link in between:
				if found.rows is None:
					raise psabilities.AbilityError(f"{source.ability.name} gives text, not rows, so {link.ability.name} cannot follow it.")
				found.rows = pocket.STAGES[link.ability.pocket](found.rows, **link.values)
		else:
			found = psabilities.runPocket([source] + between, job.cancel)
		data["rows"] = len(found.rows or ()) if found.rows is not None else int(bool(found.text))
		notes = list(found.notes) + [note for note in notes if note]
		if not ends:
			return psabilities.said(links, found.rows, found.text, notes), data, (), (), None
		if not (found.rows or found.text):
			return psabilities.said([source] + between, found.rows, found.text, notes) + "\nSo nothing was written anywhere.", data, (), (), None
		shows = next((link.ability.shows for link in reversed([source] + between) if link.ability.shows), [])
		changed, made, said = [], [], []
		for end in ends:
			text, one, files = doings.SINKS[end.ability.slug](job, table(found.rows, shows) if found.rows is not None else found.text + "\n", **end.values)
			said, changed, made = said + [text], changed + one, made + files
		return "\n".join(said + notes), data, changed, made, None


def infoText(abilities, here=None):
	"""What VisionClaw can do by itself on this computer, in sentences, for the user who asks (Abilities.infoText)."""
	from ..claw import psabilities, scope
	sources = [ability for ability in abilities.sources() if ability.linux != "windows"]
	looking = sorted(ability.name for ability in sources if ability.looks)
	changing = sorted(ability.name for ability in sources if not ability.looks)
	near = sorted(ability.name for ability in sources if here and not ability.scope.everywhere and scope.fits(ability.scope, here)[0])
	return " ".join(part for part in (
		f"VisionClaw has {len(sources)} abilities of its own on this computer. Ask for one in plain words; you never need to read or write a command.",
		f"{len(looking)} only look and change nothing: {psabilities._listed(looking)}.",
		f"{len(changing)} change something, and each is said in plain words and asked about before it is done: {psabilities._listed(changing)}." if changing else "",
		f"What one of them finds can go on to: {psabilities._listed(sorted(ability.name for ability in abilities.stages()))}." if abilities.stages() else "",
		f"Made for where you are now: {psabilities._listed(near)}." if near else "",
		"Where you name a tool such as grep, VisionClaw asks you and then uses it.") if part)
