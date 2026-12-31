# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Command-line work in the user's own words, whatever the tool, as plain logic.

The owner, 2026-12-22, after asking about Android's adb "and other command line and powershell stuff to make my terminal life
easier": "you should not have to add this individual feature. visionclaw code must be smart enough to know that this is what I
want, based on my prompts", and: "this proves that visionclaw code must be a lot smarter. make it so." So nothing here is about one
tool: plain code sees that words ask for the command line, by a tool's name (one that is well known, or any console program Windows
finds on this computer) or by what they say ("in the terminal", "a command that ..."). Two jobs come of it:

  command_line   have it done, without a question first ("just do it. then give user the results", the owner the same day). A command
                 that is typed as one ("adb devices", "ipconfig /all") is run as it stands, by plain code; for anything said in other
                 words Goose, VisionClaw's agent for such work, chooses and runs the commands one at a time. Each is read and judged by
                 plain code (claw/goose.py) before it runs, and what deletes, installs, publishes or changes a phone or another
                 computer is asked about
  command_help   a question about a command or tool answered by the user's model, and nothing is run

What VisionClaw's own abilities, PowerShell and tools do already stays with them: they stand before these jobs in claw/planner.py.
Where the words only may mean it, a model is offered the jobs (LOOSE, claw/router.py). cmdtools.py does the work. No NVDA imports.
"""
import os
import re
import struct

from . import finder, goose, gooserun, host, namedpath, psalike, toolpacks

DO, HELP = "command_line", "command_help"
JOBS = (DO, HELP)
PLACE = "Command line"

# Programs people work from a command line, by the name that is typed. Only names: whether one is here is asked of Windows each time.
TOOLS = frozenset((
	"adb fastboot scrcpy ffmpeg ffprobe ffplay yt-dlp youtube-dl exiftool pandoc 7z 7za magick imagemagick nmap curl wget netsh "
	"ipconfig netstat ping pathping tracert traceroute nslookup systeminfo sfc dism chkdsk diskpart schtasks tasklist taskkill robocopy xcopy icacls "
	"powercfg wmic wevtutil bcdedit winget choco scoop wsl ssh scp sftp rsync rclone aria2c jq sqlite3 docker kubectl npm npx pip pip3 "
	"rustc cargo dotnet javac gcc cmake chmod chown sudo apt apt-get brew systemctl openssl certutil tesseract sox lame flac mkvmerge "
	"espeak-ng git gh pnputil driverquery gpupdate getmac whoami vlc-cli mpv mediainfo qpdf pdftotext liblouis lou_translate ls").split())
if host.LINUX:
	TOOLS |= frozenset((
		"nix nix-env nix-shell nix-store nixos-rebuild nixos-version home-manager journalctl loginctl nmcli bluetoothctl pactl wpctl playerctl brightnessctl "
		"lsblk lsusb lspci lscpu lsof df du ps ip ss uname uptime grep sed awk gawk tar unzip zip xz gzip mkdir rmdir ln stat md5sum sha256sum diff "
		"gsettings dconf gio xdg-open notify-send spd-say xrandr xdotool wmctrl fwupdmgr").split())
# A tool's name that is an everyday word as well counts only as psalike says: where the words mark it as a tool.
_WORD = r"(?:[A-Za-z][A-Za-z0-9_+-]*|7z[ar]?)(?:\.exe)?"
_MEANS = re.compile(rf"(?=\b(?P<how>use|using|with|through|via|over|by|run|try|in|do an?)\s+(?:the\s+|my\s+)?(?P<name>{_WORD})(?![\w.-]))", re.IGNORECASE)
_SHOULD = re.compile(rf"\b(?P<name>{_WORD}) (?:should|can|could|will) do(?: (?:it|that|this))?\W*$", re.IGNORECASE)
_FIRST = re.compile(rf"^(?:run\s+|try\s+)?(?P<name>{_WORD})(?=\s+(?!(?:is|are|was|were|has|does|can|and|or)\b)\S|$)", re.IGNORECASE)
_OPTION = re.compile(rf"(?<![\w.-])(?P<name>{_WORD})\s+(?:--?[A-Za-z]|/[A-Za-z?]+\b)", re.IGNORECASE)
# Where the work is to be done, whatever tool does it.
_LINE = re.compile(
	r"\b(?:command[- ]?line|command prompt|cmd(?:\.exe)?|(?:windows |my |the |a )?terminal|(?:unix|linux|bash|shell|console|dos|cli|terminal) commands?|"
	r"(?:in|from|at|through|via|on) (?:the |a |my )?(?:shell|console|cli|bash))\b", re.IGNORECASE)
_COMMAND = re.compile(
	r"\b(?:a|the|what|which|any|one|some|is there a|what's the|whats the|what is the)\s+(?:\w+\s+)?commands?\s+(?:to|for|that|which|line|shows?|lists?|says?|does|do|will|would|can|tells?|gives?|makes?|starts?|stops?|turns?|changes?|deletes?|copies|moves?|finds?|checks?|sets?|prints?|clears?|flushes)\b",
	re.IGNORECASE)
_ASKS = re.compile(
	r"^\W*(?:and |so |but |ok |okay |hey |hi )*(?:how\b|what(?:'?s| is| are| does| do| would| command| can)?\b|why\b|which\b|when (?:do|should|would)\b|explain\b|teach me\b|is there\b|are there\b|"
	r"tell me (?:about|how|what \S+(?: \S+)? (?:does|is|means|do)\b)|show me how\b|help me understand\b|do i need\b|can (?:i|you explain)\b|should i\b|describe\b)", re.IGNORECASE)
# What is about something else although a word of it fits: NVDA's and VisionClaw's own commands, a voice's, a window's bar of
# commands, the airport's terminal, a terminal that is only opened or closed, something to be remembered, written or looked up.
_NOT = re.compile(
	r"\bnvda(?:'s)?\b(?!\\)|\bvisionclaw(?:'s)?\b|\bjaws\b|\bnarrator\b|\bgoose\b|\badd-?ons?\b|\bskills?\b|\bchains?\b|\b(?:voice|input|script|gesture|braille) commands?\b|"
	r"\bcommands? (?:bar|key|button)\b|\bpython console\b|\bairports?\b|\b(?:bus|train|ferry|flight|plane|coach|ship)\b.*\bterminal\b|\bterminal (?:velocity|illness|cancer|[a-e0-9])\b|^\W*(?:remember|forget|memori[sz]e|note down)\b|"
	r"\b(?:search|look) (?:the web|the internet|online)\b|\bgoogle\b(?!\.\w)|\bin chief\b", re.IGNORECASE)
_ONLY_OPENS = re.compile(
	r"^(?:open|start|launch|run|show(?: me)?|bring up|close|quit|exit|switch to|go to|minimi[sz]e|maximi[sz]e|restore|focus|find)\s+(?:up\s+)?(?:an?\s+|the\s+|my\s+|(?:new|another|windows|developer|admin|administrator|elevated|git)\s+)*"
	r"(?:command prompt|terminal|cmd(?:\.exe)?|console|shell|powershell|command line)(?:\s+(?:window|tab|app|program))?(?:\s+(?:as (?:an )?admin(?:istrator)?|for me|now|again))*$", re.IGNORECASE)
# A program to be written is Goose's or the script writer's own job.
_WRITES = re.compile(r"^(?:write|make|build|create|code|develop)\s+(?:me\s+)?(?:an?|another|the)?\s*(?:[\w#+'-]+\s+){0,4}(?:program|app|application|game|script|website|utility|tool)\b", re.IGNORECASE)
# Said of a tool that VisionClaw's own tools answer: whether it is here, getting it, what does the same job.
_ABOUT_HAVING = re.compile(
	r"^(?:is|are|do|have|does|which|what|get|download|install|fetch|find|remove|uninstall|delete|show|list)\b.*\b(?:on (?:this|my) (?:computer|pc|machine|laptop)|installed)\W*$|\b(?:like|download|install|get|remove|uninstall)\W*$|"
	r"\binstead of\b|\bdo i have\b|\bhave i got\b", re.IGNORECASE)
_TELLS = re.compile(r"^(?:my|the|this|that|it|i(?!(?:'d| would)? (?:need|want|like)\b)|there|these|those|we|he|she|they)\b", re.IGNORECASE)
LOOSE = (
	r"\b(?:commands?|cmd|terminal|console|shell|cli|prompt|" + "|".join(sorted((re.escape(name) for name in TOOLS if len(name) > 2), key=len, reverse=True)) + r")\b")


def isConsole(path):
	"""Whether a program's file is one for the command line, from its own first bytes: the subsystem of a Windows program (3, the
	console; Microsoft Learn, "PE Format", read on 2026-12-22)."""
	if host.LINUX:
		from ..onlinux import programs
		return programs.isConsole(path)
	try:
		with open(path, "rb") as f:
			head = f.read(64)
			if head[:2] != b"MZ" or len(head) < 64:
				return False
			f.seek(struct.unpack_from("<I", head, 60)[0])
			pe = f.read(96)
		return pe[:4] == b"PE\0\0" and len(pe) >= 94 and struct.unpack_from("<H", pe, 24 + 68)[0] == 3
	except (OSError, struct.error):
		return False


def _locate(name):
	from . import psabilities  # psabilities reads the abilities when it is imported: only where a word has to be looked for
	return psabilities.programPath(name)


_seen = {}


def _here(name, locate):
	"""Whether a word is the name of a console program Windows finds on this computer. Kept while NVDA runs, for a word is asked
	about many times in one request."""
	low = name.lower()
	if locate is not _locate:
		found = locate(name)
		return bool(found) and isConsole(found)
	if low not in _seen:
		found = locate(name) if len(low) > 1 else None
		_seen[low] = bool(found) and isConsole(found)
	return _seen[low]


def _bare(name):
	return re.sub(r"\.exe$", "", str(name or ""), flags=re.IGNORECASE)


def _known(name):
	low = _bare(name).lower()
	from . import anytool
	return low in TOOLS or anytool.mine(low) or (low in psalike.names() and low not in psalike.AMBIGUOUS and low not in psalike.SOFT and low not in _EVERYDAY)


def _typed(rest):
	"""Whether what follows a program's name looks typed for it rather than said: nothing, an option, a number, a file, a sign."""
	return not rest.strip() or re.search(r"(?:^|\s)(?:--?[A-Za-z]|/[A-Za-z?]+\b|\d+\b|[|>&*])|\w\.\w|[=\\*]", rest) is not None


def toolIn(text, asks=False, locate=_locate):
	"""The command-line tool the words name, or "": a well-known one, or any console program Windows finds here. An everyday
	word counts only where it stands as the means ("use X to", "with X", "run X -a"). asks: in a question, the name alone counts."""
	said = " ".join(str(text or "").split())
	for pattern in (_OPTION, _MEANS):
		for found in pattern.finditer(said):
			name = found.group("name")
			if _known(name) or name.lower() not in _EVERYDAY and (pattern is _OPTION or found.group("how").lower() not in ("in", "by")) and _here(_bare(name), locate):
				return _bare(name)
	found = _SHOULD.search(said)
	if found and _known(found.group("name")):
		return _bare(found.group("name"))
	found = _FIRST.match(said)
	if found and " " in said and found.group("name").lower() not in _EVERYDAY and (
			_bare(found.group("name")).lower() in TOOLS or _typed(said[found.end():]) and (_known(found.group("name")) or _here(_bare(found.group("name")), locate))):
		return _bare(found.group("name"))
	named = psalike.toolNamed(said)
	if named and named.lower() not in _EVERYDAY:
		return named
	if asks:
		for word in re.findall(_WORD, said):
			if _known(word):
				return _bare(word)
	return ""


# Words that begin a request or follow "with", "use" and "run" every day, and that are console programs of Windows or of a tool pack too.
_EVERYDAY = frozenset((
	"the a an my your this that these those it its me you i we they he she one two all any some every each other another more most less "
	"print sort find help time date more tree label choice where start open close read write say tell show list set get put go turn make move "
	"copy delete remove rename click press type play stop pause search look check change switch add use run try and or not no yes to for of on "
	"in at by from up down out off over what which who when why how is are do does can could would should will please then next now also just "
	"replace compare expand fold join link split cut head tail cat echo test true false sleep who id info man less touch paste factor env sum "
	"convert at change clip fc format mode net path query reset route sc shutdown subst title ver vol waitfor write magnify notepad word excel "
	"speech voice braille mouse keyboard windows screen page button control edge chrome firefox brave music sound volume wifi bluetooth "
	"clear kill install link touch watch yes nice timeout env expr fold comm patch diff tar strings script sync stat tee view reset expect pr zip unzip new old big small first last quick describe explain summarize summarise fix save undo redo keep finish lock restart node java").split())


if host.LINUX:
	# Programs that many Linux computers have and whose names are everyday words: "browse mode", "take me to", "display the next one".
	_EVERYDAY |= frozenset((
		"accept access alert align animate appear apply arrow ask assign attach banner batch bind bounce box browse build bundle calculator calendar cancel capture card check "
		"clean code collect color column combine compose composite control count crop cycle date deep delay deliver detach dir disable display domain draw eject emerge enable "
		"enter equation erase evaluate exchange exit export factor file filter finger flash flip flock follow fortune free game games get gather group grow guide hash help hello host "
		"identify images import info insert inspect install invert join last launch lead learn letter light line list listen load lock log login look loop mail make mark match "
		"measure melt merge message mix modify money monitor montage mount move music name nap network next nice notes number object open options order pack page pager paint part pass "
		"password patch pick picture pin pinky place plain plan plot pop post pressure primes print probe process profile project pull push quote random rank rate reach read "
		"reader reboot recall record recover red reduce relay relocate rename render repeat report resize resolve rest restore return rev review revoke rotate round safe sample scale scan schedule "
		"scroll see seed select send sending serve service session shape shift short shred shuffle sign simple single size skill slide snap snapshot solve songs spell spin spread stack standby "
		"start state steer strip study style submit suspend swap swipe switch table take talk task teach three title top toggle toilet trace train transform translate trim troff "
		"tune twist two unite unpack update upload users value verify view visual wait walk wall web weather widget window wipe word words worm wrap zoom").split())


def wish(text, chosen=False, locate=_locate):
	"""What a request asks of the command line: {"job": DO or HELP, "tool", "what"}, or None. chosen: a model chose the job, so
	the words need not be sure."""
	said = goose.plain(text)
	if not said:
		return None
	if toolpacks.wish(text) is not None:
		return None  # a tool that is to be installed, updated or removed, or which there are: no command to be run
	before = finder.command(said)
	if before:
		# "Run the ip address command again": one that was worked out before (claw/finder.py), however it is spoken of.
		return {"job": DO, "tool": "", "what": before[0].asked[0] if before[0].asked else before[0].name, "again": [thing.name for thing in before]}
	if ready(text):
		return {"job": DO, "tool": ready(text).split()[0], "what": said, "command": ready(text), "ready": True}
	# "Which git branch am I on, check for me" is no question about git: it is to be looked at.
	asks = bool(_ASKS.match(said)) and not _CHECK.search(said)
	if not asks and literal(text, locate) and not _NOT.search(said) and not _ONLY_OPENS.match(said):
		return {"job": DO, "tool": _bare(literal(text, locate).split()[0]), "what": said, "command": literal(text, locate)}
	if chosen:
		return {"job": HELP if asks else DO, "tool": toolIn(said, asks, locate), "what": said}
	named = namedpath.find(said)
	words = (named.before + " " + named.after).strip() if named else said
	if _NOT.search(words) or _ONLY_OPENS.match(said) or _WRITES.match(said) or _ABOUT_HAVING.search(words):
		return None
	line = _LINE.search(words) is not None
	if asks:
		# PowerShell is no program of Linux, and a question how something is done with it is still one about commands.
		if line or _COMMAND.search(words) or toolIn(words, True, locate) or host.LINUX and re.search(r"\b(?:with|using) power ?shell\b", words, re.IGNORECASE):
			return {"job": HELP, "tool": toolIn(words, True, locate), "what": said}
		return None
	if _TELLS.match(words):
		return None  # "The terminal says access denied" tells something; what is wanted, the user's model is asked.
	tool = toolIn(words, False, locate)
	if not tool and _PHONE.search(words):
		tool = "adb"  # "pull the newest photo off my Android over USB"
	if not tool and not line and not _COMMAND.search(words):
		return None
	return {"job": DO, "tool": tool, "what": said}


def ofScreenReader(text):
	"""Whether the words are about a key, NVDA, speech or braille, which no command line has anything to do with (measured with Qwen3.5 9B on
	2026-12-22: it took "shut that chatty speech up" and "the shortcut for reading from here" for commands)."""
	return toolIn(text, True) == "" and re.search(
		r"\b(?:short ?cuts?|hot ?keys?|keystrokes?|which key|what key|nvda|screen reader|speech|chatty|voice|braille|synthesi[sz]er|read(?:ing)? (?:from here|aloud|out loud))\b", goose.plain(text), re.IGNORECASE) is not None


def insists(text):
	"""The job, where the words name as the means a tool that none of VisionClaw's own abilities uses, or ask for its command; None else."""
	said = goose.plain(text)
	from . import anytool
	if anytool.wish(text) is not None:
		return None
	means = {_bare(found.group("name")).lower() for found in _MEANS.finditer(said)}
	if literal(text) and not _NOT.search(said) and not _ONLY_OPENS.match(said):
		return DO
	job = jobOf(text)
	if not _NOT.search(said) and not _ONLY_OPENS.match(said) and (_BY_COMMAND.search(said) and not _ASKS.match(said) or job == DO and _CHECK.search(said)):
		return DO
	if job == DO and any(name in TOOLS and name not in toolpacks.NATIVE for name in means):
		return DO
	return HELP if job == HELP and re.search(r"\bcommands?\b", said, re.IGNORECASE) and any(
		word.lower() in TOOLS and word.lower() not in ("ls",) for word in re.findall(_WORD, said)) else None


def maybe(text):
	"""The job a model is offered where the words may mean the command line, DO or HELP, or None."""
	said = goose.plain(text)
	if not said or _NOT.search(said) or _ONLY_OPENS.match(said) or not (jobOf(text) or re.search(LOOSE, said, re.IGNORECASE)):
		return None
	return HELP if _ASKS.match(said) else DO


# Words of a sentence, which no command has outside its quotes: then it is a wish, and not the command itself.
_PROSE = frozenset((
	"the my a an for of to me with this that these those from please then how much many what which is are was were and or in into on it its your you i if when so using "
	"about every each there here who where why does do not should could would last first all").split())
_CHECK = re.compile(r"[,;.]? *\b(?:check|look|see|find out|run it|do it)(?: (?:it|that))?(?: (?:in|on|from) (?:the |a )?(?:terminal|command line|command prompt))?(?: for me| please| now)*$", re.IGNORECASE)
_BY_COMMAND = re.compile(r"\b(?:with|by|using) (?:a |the |some )?commands?\b|\b(?:on|in|from|at) (?:the |a )?(?:command line|terminal|command prompt|command window)\b", re.IGNORECASE)
_PHONE = re.compile(r"^(?:pull|push|copy|get|grab|send|put|install|uninstall|list|show|back up|restart|reboot|take)\b.*\b(?:android|phone|tablet)\b.*\b(?:usb|adb|cable)\b", re.IGNORECASE)
_RUN_IT = re.compile(r"^(?:run|execute|do|type|enter|try)\s+(?:(?:the|this)\s+)?(?:command(?:\s+line)?\s*:?\s+|:\s*)?(?=\S)|^(?:in|on|from|at) the (?:command line|terminal|command prompt|shell)[,:]?\s+(?:(?:run|execute|type|enter)\s+)?", re.IGNORECASE)
_CMDLET = re.compile(r"^(?:Get|Set|New|Remove|Test|Start|Stop|Select|Sort|Where|Out|Write|Read|Import|Export|Convert|ConvertTo|ConvertFrom|Find|Copy|Move|Rename|Clear|Add|Compare|Measure|Format|Resolve|Restart|"
	r"Enable|Disable|Invoke|Show|Wait|Expand|Compress|Update|Join|Split|Group|Push|Pop|Register|Unregister|Suspend|Resume|Tee|Trace|Use)-[A-Za-z]{3,}\b", re.IGNORECASE)


def literal(text, locate=_locate):
	"""The command the user typed out as one, word for word, with nothing changed in it, or "". It begins with a tool or a
	command of PowerShell, and holds no words of a sentence outside its quotes."""
	said = goose._LEAD.sub("", str(text or "").strip()).strip()
	from . import psforms  # it reads PowerShell's own rules when it is imported
	if psforms.handsScript(said):
		return ""  # "Run this PowerShell: ..." is a script handed over, which has a job of its own (ps_script).
	said = _RUN_IT.sub("", said, count=1).strip()
	for mark in ("`", "\"", "'"):
		if len(said) > 2 and said[0] == mark == said[-1] and mark not in said[1:-1]:
			said = said[1:-1].strip()
	first = re.match(r"\S+", said)
	if not said or "\n" in said or first is None or len(said) > 1000:
		return ""
	name = _bare(first.group(0))
	bare = re.sub(r"\"[^\"]*\"|'[^']*'", " ", said[first.end():])
	if len(bare.split()) > 40 or {word.lower().strip(".,;:!?") for word in bare.split()} & _PROSE:
		return ""
	if _CMDLET.match(said):
		return said
	if not re.fullmatch(_WORD, name) or name.lower() in _EVERYDAY and not re.search(r"(?:^|\s)(?:--?[A-Za-z]|/[A-Za-z?]+\b)", bare):
		return ""
	return said if name.lower() in TOOLS or _typed(bare) and (_known(name) or _here(name, locate)) and said != first.group(0) else ""


def isCmdlet(command):
	return _CMDLET.match(str(command or "")) is not None


def onlyItself(tool):
	"""Whether nothing on Windows does the same job as a tool, so that without it nothing is tried: adb, exiftool. For grep and the like
	Goose takes what is closest here, and says so."""
	return tool.lower() in TOOLS and tool.lower() not in psalike.names()


# --- What plain code knows of a phone's tools, read on developer.android.com/tools/adb, /studio/debug/dev-options and /studio/run/win-usb, and in the
# pages audio.md and keyboard.md of scrcpy 5.1, on 2026-12-23. None of it was tried with a phone.

_MY_PHONE = r"(?:my |the |this )?(?:android(?:'s)? )?(?:phone|tablet|device)(?:'s)?"
_HERE_ON = r"(?:on|through|from|over|to) (?:this |my |the )?(?:computer|pc|laptop|speakers?|headphones?)(?:(?:'s)? (?:speakers?|headphones?))?"
_READY = (
	(re.compile(r"^(?:list|show|which|what|find|check(?: for)?)\b(?: me)? (?:my |the |all )?(?:connected |android )*(?:phones?|devices?|tablets?)(?: (?:are|is) connected| that are connected)?(?: (?:with|using|through|over|by) (?:adb|usb))+$", re.IGNORECASE), "adb devices -l"),
	(re.compile(rf"^(?:play|hear|listen to|get|send|forward|let me hear)\b.*\b{_MY_PHONE} (?:sound|audio|talkback)\b.*\b{_HERE_ON}$|^(?:play|hear|listen to|let me hear)\b.*\b(?:sound|audio|talkback)\b.*\b(?:from|of|on) {_MY_PHONE} {_HERE_ON}$", re.IGNORECASE), "scrcpy --no-window"),
	(re.compile(rf"^(?:play|hear|listen to|let me hear)\b {_MY_PHONE} {_HERE_ON}$", re.IGNORECASE), "scrcpy --no-window"),
	(re.compile(r"^(?:is|are) (?:my |the |any )?(?:android )?(?:phones?|tablets?|devices?) (?:connected|there|ready|found|seen)(?: (?:to|with|by|in|over|through) (?:adb|usb))+\W*$|^(?:does|can) adb (?:see|find|reach) (?:my |the |any )?(?:android )?(?:phones?|tablets?|devices?)\W*$", re.IGNORECASE), "adb devices -l"),
	(re.compile(r"^(?:open|start|give me|get me|show(?: me)?|launch|run)\s+(?:up\s+)?(?:an?\s+|the\s+|my\s+)?adb shell(?: on my (?:phone|tablet))?$", re.IGNORECASE), "adb shell"),
	(re.compile(r"^(?:open|start|give me|get me|show(?: me)?|run)\s+(?:an?\s+|the\s+|my\s+)?adb logcat$", re.IGNORECASE), "adb logcat"),
	(re.compile(rf"^(?:work|control|use|operate|type on|drive)\b {_MY_PHONE} (?:with|from|using) (?:this |my |the )?(?:(?:computer|pc|laptop)(?:'s)?(?: keyboard)?|keyboard)$", re.IGNORECASE), "scrcpy --keyboard=uhid"),
)


def ready(text):
	"""The whole command for a few everyday wishes about a phone, or "": then no model has to work it out."""
	said = goose.plain(text)
	return next((command for pattern, command in _READY if pattern.search(said)), "")


# What waits for typing when it is run with nothing after its name, and what takes a place to go to and then waits.
_TALKS = frozenset("python python3 py node sqlite3 ftp nslookup powershell pwsh cmd bash wsl irb ghci gdb".split())
_GOES_IN = frozenset(("ssh", "sftp", "telnet"))
TYPING, RUNS = "typing", "runs"


def stays(command):
	"""Whether a typed command needs a window of its own: TYPING where it waits for what the user types, RUNS where it goes on until it is ended, "" else."""
	words = str(command or "").split()
	if not words:
		return ""
	name, rest = _bare(words[0]).lower(), words[1:]
	if name in _TALKS and not rest:
		return TYPING
	if name in _GOES_IN and len([word for word in rest if not word.startswith("-")]) == 1 and not re.search(r"\s-(?:V|Q)\b", command):
		return TYPING
	if name == "ping" and any(word.lower() in ("-t", "/t") for word in rest):
		return RUNS
	if name == "scrcpy":
		return "" if any(re.match(r"--(?:help|version|list-)|-[hv]\Z", word) for word in rest) else RUNS
	if name == "adb":
		while rest and rest[0].startswith("-"):
			rest = rest[2 if rest[0] in ("-s", "-t", "-H", "-P", "-L") else 1:]
		if rest[:1] == ["shell"] and all(word.startswith("-") for word in rest[1:]):
			return TYPING
		if rest[:1] == ["logcat"] and not any(re.match(r"-(?:d|t|T|c|g|G|S|h|L)\Z|--(?:help|clear|last|statistics)", word) for word in rest):
			return RUNS
	return ""


def opened(command, kind):
	"""Said once such a command has its window."""
	tool = command.split()[0]
	if kind == TYPING:
		return f"{command} waits for what you type, so it is open in a window of its own now. Type there and press Enter; NVDA reads what it answers. To leave it, type exit and press Enter, or close the window with Alt+F4."
	more = " Its sound comes out of this computer, and no longer out of the phone." if command == "scrcpy --no-window" else (
		" The phone's own window comes up beside it: while that is in front, what you press on this keyboard goes to the phone, as from a keyboard connected to it." if tool == "scrcpy" and "--no-window" not in command else "")
	return f"{command} runs in a window of its own until you end it.{more} To end it, go to that window with Alt+Tab, press Control+C, and close it with Alt+F4."


PHONE_TOOLS = ("adb", "scrcpy")
NO_PHONE = (
	"adb finds no phone. On the phone, turn on USB debugging first. Open Settings, then About phone, and press Build number seven times, until it says that you are a developer; on a Samsung phone, Build number is under "
	"Software information. Go back, open System and then Developer options, and turn on USB debugging. Then connect the phone with a USB cable, unlock it, and choose Allow when it asks about this computer. Some phones also need a "
	"driver from their maker before Windows lets adb reach them.")
NOT_ALLOWED = "The phone is connected, but it has not allowed this computer yet. Unlock the phone: it asks whether to allow USB debugging. Choose Allow, and then ask again."
OFFLINE = "The phone is connected, but it does not answer. Unlock it, take the cable out and put it in again, and then ask again."
SEVERAL = "More than one phone is connected. Take one out, or name the one you mean in the command: adb -s, then its name from the list of adb devices, then the rest."
# What needs no phone, or is there to connect one.
_NO_PHONE_NEEDED = re.compile(r"\b(?:pair|connect|wireless(?:ly)?|wi-?fi|version|help|start-server|kill-server|install adb|server)\b", re.IGNORECASE)


def phoneTrouble(text):
	"""What plain code can say about why a phone's tool did not reach the phone, from what it wrote; "" where it says nothing of the kind."""
	said = str(text or "")
	listed = re.search(r"List of devices attached[^\n]*\n(?P<rest>.*)", said.replace("\r", "") + "\n", re.DOTALL)
	states = re.findall(r"^\S+[ \t]+(device|unauthorized|offline|no permissions|recovery|sideload|authorizing)\b", listed.group("rest"), re.MULTILINE) if listed else []
	if re.search(r"device unauthorized|\bunauthorized\b", said) and "device" not in states:
		return NOT_ALLOWED
	if re.search(r"device offline", said) or states and set(states) == {"offline"}:
		return OFFLINE
	if "more than one device" in said:
		return SEVERAL
	if re.search(r"no devices(?:/emulators)? found|Could not find any ADB device|device '[^']*' not found", said) or listed and not states:
		return NO_PHONE
	return ""


def wantsPhone(what):
	"""Whether a job for adb needs a phone that is connected."""
	return _NO_PHONE_NEEDED.search(str(what or "")) is None


def jobOf(text):
	found = wish(text)
	return found["job"] if found else None


# --- What is said and what is handed on ---

def missing(tool):
	"""Said where the words name a tool that is nowhere on this computer: nothing is run, and nothing is downloaded."""
	if tool.lower() in ("ffmpeg", "ffprobe"):
		return f"{tool} is not on this computer. VisionClaw can download FFmpeg, after a question: say, get FFmpeg for video. Then ask for this again. Nothing was run."
	return (
		f"{tool} is not on this computer: Windows finds no program of that name, and it is not in your own folders or where programs are installed. Nothing was run, and VisionClaw does "
		f"not download it by itself. To read how to get it, say: search the web for {tool} download.")


NEEDS_GOOSE = (
	"Working that out is a job for Goose, VisionClaw's agent for the command line, and Goose is not set up here. To set it up, say: set up Goose. Or type the command itself, and "
	"VisionClaw runs it at once.")


def doing(what, model):
	"""Said when the work begins; nothing is asked."""
	return f"Doing this on the command line: {what.rstrip('.')}. Goose chooses the commands with your model, {model}."


def typedQuestion(judged, command):
	"""Before a command the user typed is run that deletes, installs, reaches further or cannot be explained."""
	text = re.sub(r"\bGoose wants to run a command(?: that only looks)?\.?", lambda _found: f"You asked for this command: {command}.", judged.question)
	# What the user typed is not said to them twice.
	text = re.sub(r",? and this is it, word for word: .*?(?= It is asked about| You let Goose run|$)", "", text, count=1, flags=re.DOTALL)
	return re.sub(r" You let Goose run by itself, but this one is asked about, because", " It is asked about because", text).replace("Goose wants to", "This would")


def typedRefusal(why):
	return why.replace("Goose wanted to run a command that", "You asked for a command that").replace("Goose wanted to", "This would")


def came(command, done, seconds):
	"""What a typed command gave, whole, and how it ended. done: psrun.Done."""
	out = gooserun.readable(done.out).strip("\n")
	wrong = "\n".join(dict.fromkeys(gooserun.readable(text).strip() for text in [one.get("message", "") for one in done.errors] + list(done.native) + [done.err] if str(text or "").strip()))
	if done.ended == "stopped":
		return "You stopped the command." + (f" Until then it said:\n{out}" if out.strip() else "")
	if done.ended == "timeout":
		return f"The command was still running after {seconds} seconds, so VisionClaw ended it." + (f" Until then it said:\n{out}" if out.strip() else " It had said nothing.")
	if done.ended == "too-much":
		return f"The command wrote more than VisionClaw takes, so it was ended. It began:\n{out}"
	if done.ended:
		return f"The command did not run. {done.problem or wrong}".strip()
	number = done.nativeExit if done.nativeExit is not None else done.exit
	parts = [out if out.strip() else "" if wrong else f"The command {command} ran and said nothing."]
	if wrong:
		parts.append(("It reported an error: " if done.errors and not out.strip() else "It also reported:\n") + wrong)
	if number:
		parts.append(f"It ended with the number {number}, which mostly means that something went wrong.")
	return "\n".join(part for part in parts if part)


def brief(what, tool, path, shell, builtIn=False, use=""):
	"""What Goose is handed: the user's own words, whole, and the facts plain code knows. use: what a tool that plain code chose is for. No example."""
	facts = [goose.SHELL_WORDS.get(shell, "Commands run in Windows PowerShell, not in bash") + "."]
	if tool and path:
		facts.append(f"The program {tool} is on this computer: {path}" + (f" It is there to {use}, so use it for this." if use else ""))
	elif tool and not builtIn:
		facts.append(f"Windows finds no program called {tool}. Look once whether it is here under another name; if it is not, stop and say so. Install and download nothing.")
	return (
		f"{what}\n\nThis is work on the command line of this computer, not a program to be written. Run the commands that do exactly this, one at a time, "
		"look at what each says, and do nothing beyond it. Write no file unless that is what was asked for. "
		+ " ".join(facts) + " At the end say in a few short plain sentences what came out, with every number and name exactly as the commands gave them.")


HELP_TASK = (
	"The user asks about a command, a command-line tool or the terminal of their computer. They work it by keyboard and hear it through a screen reader. "
	"Answer in a few short sentences. Where a command answers it, write the command whole on a line of its own, and then always say in one or two sentences what it does and which part of "
	"what it writes answers the question: a command alone is no answer. Say it plainly where a command "
	"deletes or changes something. Where you are not sure, say so.")
# Asked once more where the model gave the bare command: Qwen3 14B did, inside NVDA on 2026-12-22, though it was told to say what it does.
HELP_MORE = (
	"The user asks about a command, and hears your answer through a screen reader. You are given the command that answers their question. Say in one or two short sentences what it does, and "
	"which part of what it writes answers the question. Say it plainly where it deletes or changes something. Do not write the command again.")
ONLY_COMMAND = "Your model gave only the command and did not say what it does."
FROM_MODEL = "This is from what your model knows; nothing was run or looked up."


def unmarked(text):
	"""What a model wrote about a command, without Markdown's marks for code and with every sign of the command itself."""
	lines = [re.sub(r"(?<!`)`([^`\n]+)`(?!`)", r"\1", line).strip() for line in str(text or "").splitlines() if not line.strip().startswith("```")]
	return "\n".join(line for line in lines if line)


def explains(text):
	"""Whether an answer about a command has a sentence in it, and is not the command alone."""
	return any(len(line.split()) >= 4 and re.search(r"\w[\"')\u201d]?[.!?\u3002\u061f\u0964]", line) is not None and re.search(r"[.!?\u3002\u061f\u0964][\"')\u201d]?$", line) is not None for line in str(text or "").splitlines()) or re.search(
		r"[\u3040-\u30ff\u4e00-\u9fff]{4}", str(text or "")) is not None


_HOW_TO = re.compile(r"^(?:how (?:do|can|could|would|should) (?:i|we|you)|what(?:'s| is) the (?:command|way) (?:to|for))\s+(?P<rest>.+)$", re.IGNORECASE)


def doIt(what):
	"""The words that have VisionClaw do what a question asks about, said after the answer; "" where they would not lead there."""
	found = _HOW_TO.match(goose.plain(what))
	rest = found.group("rest").strip() if found else ""
	from . import anytool
	return f"To have VisionClaw do it, say: {rest}." if rest and ((wish(rest) or {}).get("job") == DO or anytool.wish(rest) is not None) else ""


def helpFacts(tool, path, builtIn=False):
	return "" if not tool or builtIn else f"The program {tool} is on this computer." if path else f"Windows finds no program called {tool} on this computer."
