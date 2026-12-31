# VisionClaw: AI screen descriptions and agentic control for NVDA
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Any command-line tool the user names, put on this computer through winget, Windows' own package manager, as plain logic.

The owner, 2026-12-23: "visionclaw plus goose must be able to help the user easily run terminal commands such as android ADB, and
install such tools as well, among other useful headless cli tools." Asked the same day which tools VisionClaw may install, he chose
"Any tool in winget (Recommended)": the user names any tool, VisionClaw finds it in winget, reads out the facts and asks; of a tool that
was not checked the question says so. And of the ones in KNOWN he said yes to VisionClaw offering them by itself where a job needs one
that is missing, each asked about every time. So nothing here is about one tool: KNOWN only holds what plain code cannot read from winget.

What stays: always one question, whatever the settings say; only winget, by its full path with a list of arguments and no shell; the version
that was asked about is the one installed; everything installed is in tools.json, and VisionClaw removes only what it installed. Nothing is looked
up or downloaded unless the user asked for a tool or for work that needs one. A script or a command a model wrote never installs anything by this way.

Read on 2026-12-23: winget 1.30.310's own help on the owner's computer (show, search, install, upgrade, uninstall); what `winget show` says of
every package in KNOWN, its licence and what it brings along, and the size of each download from the server's own header; the labels of `winget
show` in every language winget speaks, in microsoft/winget-cli (Localization/Resources); for Android's tools developer.android.com/tools/adb and
/studio/debug/dev-options, for scrcpy doc/audio.md and doc/keyboard.md of its version 5.1. No NVDA imports."""
import glob
import os
import re

from . import goose, host, languages, psalike, revtools, toolpacks

SHOW_SECONDS, INSTALL_SECONDS, REMOVE_SECONDS = 90, 1800, 300
YES, UPDATE, NO = "Yes, install it", "Yes, update it", "No"
NONE = "None of these"
MAX_OFFERED = 6
MAX_SAID = 300
PREFIX = "winget:"


class Tool:
	"""One tool as plain code knows it. source: its name in winget; name: as it is said; commands: what is typed; what: what it is for, after "to";
	mb: the download, as it was when it was read; words: what people call it besides; brings: what is installed with it, in words; online: said of a tool
	that goes online by itself; places: where its installer puts it; suits: words of a job that this tool does, where the user names none."""

	__slots__ = ("source", "name", "commands", "what", "mb", "words", "brings", "online", "places", "suits", "checked")

	def __init__(self, source, name, commands, what, mb=0, words="", brings="", online="", places=(), suits="", checked=True):
		self.source, self.name, self.commands, self.what, self.mb = source, name, tuple(commands), what, mb
		self.words, self.brings, self.online, self.places, self.suits, self.checked = words, brings, online, tuple(places), suits, checked


_VC = "Microsoft's Visual C++ runtime, where it is not here yet"
_DOCUMENT = r"(?:documents?|books?|docx?|word|markdown|md|epub|html?|odt|rtf|latex|tex|text files?)"
KNOWN = (
	Tool("Google.PlatformTools", "Android's platform tools, with adb", ("adb", "fastboot"), "let this computer talk to an Android phone: list it, copy files, install apps, read its log", 8,
		r"(?:the )?android(?:'s)? (?:platform[- ]|sdk |command[- ]line |debug(?:ging)? )*(?:tools?|bridge)|(?:the )?platform[- ]tools|android adb|adb (?:and|with) fastboot",
		places=(r"{local}\Android\Sdk\platform-tools",)),
	Tool("Genymobile.scrcpy", "scrcpy", ("scrcpy",), "play an Android phone's sound on this computer and work the phone with this keyboard; it also shows the phone's screen in a window", 11,
		suits=r"\b(?:play|hear|listen to|get|send|forward)\b.*\b(?:phone|tablet|android)(?:'s)?\b.*\b(?:sound|audio|talkback)\b.*\b(?:on|through|from|over|to) (?:this|my|the) (?:computer|pc|laptop|speakers?|headphones?)|"
			r"\b(?:work|control|use|type on)\b.*\b(?:phone|tablet|android)\b.*\b(?:with|from|using) (?:this|my|the) (?:computer|pc|laptop|keyboard)"),
	Tool("yt-dlp.yt-dlp", "yt-dlp", ("yt-dlp",), "save video and sound from many websites", 23, r"youtube[- ]dl(?:p)?|yt dlp", "ffmpeg, 196 MB, from the yt-dlp project, and Deno, 42 MB, by Deno Land",
		"Each time it is used it goes online, to the website you name. What you may save from a website is between you and that website.",
		suits=r"\b(?:download|save|grab|get)\b.*\b(?:video|audio|sound|song|music|playlist|podcast|episode)s?\b.*(?:https?://|www\.|\byoutu)"),
	Tool("eSpeak-NG.eSpeak-NG", "eSpeak NG", ("espeak-ng",), "speak text, or turn it into a sound file", 12, r"e?speak(?:[- ]ng)?", _VC, places=(r"{programs}\eSpeak NG",)),
	Tool("MediaArea.MediaInfo", "MediaInfo", ("mediainfo",), "say what is in a sound or video file: how long it is, its kind and its quality", 5, r"media ?info",
		suits=r"\b(?:bit ?rate|codec|sample rate|frame rate|resolution)\b.*\b(?:videos?|audio|sound|songs?|recording|mp3|mp4|mkv|wav|flac|files?)\b"),
	Tool("JohnMacFarlane.Pandoc", "Pandoc", ("pandoc",), "convert documents, such as Word, LibreOffice, Markdown, web pages and EPUB books, from one kind into another", 44,
		places=(r"{local}\Pandoc", r"{programs}\Pandoc"), suits=rf"\b(?:convert|turn|change)\b.*\b{_DOCUMENT}\b.*\b(?:to|into|as)\b.*\b{_DOCUMENT}\b"),
	Tool("UB-Mannheim.TesseractOCR", "Tesseract", ("tesseract",), "read the text in a picture and write it into a file", 48, r"tesseract(?:[- ]?ocr)?", places=(r"{programs}\Tesseract-OCR", r"{local}\Programs\Tesseract-OCR"),
		suits=r"\bocr\b|\btext\b.*\b(?:in|from|out of|off)\b.*\b(?:pictures?|images?|scans?|photos?|pngs?|jpe?gs?|tiffs?)\b"),
	Tool("QPDF.QPDF", "QPDF", ("qpdf",), "split, join, turn and repair PDF files", 11, places=(r"{programs}\qpdf*\bin",),
		suits=r"\b(?:split|merge|join|combine|rotate|repair|take .{0,20}pages? out of|extract .{0,20}pages?)\b.*\bpdfs?\b"),
	Tool("OliverBetz.ExifTool", "ExifTool", ("exiftool",), "read and change the facts kept in photos and other files, such as when and where a picture was taken", 11, r"exif ?tool",
		places=(r"{programs}\ExifTool", r"{local}\Programs\ExifTool"), suits=r"\b(?:exif|metadata)\b.*\b(?:photos?|pictures?|images?|jpe?gs?|files?)\b|\b(?:photos?|pictures?|images?|jpe?gs?)\b.*\b(?:exif|metadata)\b"),
	Tool("7zip.7zip", "7-Zip", ("7z",), "pack and unpack archives of many kinds, also ones with a password", 2, r"(?:7|seven)[- ]?zip|7z", places=(r"{programs}\7-Zip",),
		suits=r"\b(?:unpack|extract|open|unzip|list|test)\b.*\b(?:7z|rar|tar|tgz|gz|iso|cab)\b"),
	Tool("BurntSushi.ripgrep.MSVC", "ripgrep", ("rg",), "search the text of many files very fast", 2, r"rip ?grep"),
	Tool("jqlang.jq", "jq", ("jq",), "read and change data files in the form called JSON", 1, suits=r"\bjson\b"),
	Tool("SQLite.SQLite", "SQLite", ("sqlite3",), "read and change databases kept in one file", 5, r"sqlite ?3?(?: tools?)?", suits=r"\bsqlite\b|\.sqlite3?\b"),
	Tool("Rclone.Rclone", "rclone", ("rclone",), "copy files to and from cloud storage that you set up yourself", 30, online="When it is used it goes online, to the storage you set up in it."),
	Tool("Git.Git", "Git" if host.LINUX else "Git for Windows", ("git",), "keep every version of a folder's files, so that a change can be put back", 0, r"git(?: for windows)?", places=(r"{programs}\Git\cmd", r"{local}\Programs\Git\cmd")),
	Tool("GitHub.cli", "GitHub's program", ("gh",), "work with projects on GitHub", 0, r"(?:the )?git ?hub(?:'s)? (?:cli|command[- ]line(?: tool| program)?|program)", online="When it is used it goes online, to github.com, where you sign in yourself.",
		places=(r"{programs}\GitHub CLI",)),
) + tuple(
	# What builds the languages (claw/languages.py), which the owner said yes to on 2026-12-22.
	Tool(package["source"], package["name"], commands, "", round(package["size"] / 1048576), words, checked=True)
	for package, commands, words in (
		(languages.PACKAGES[languages.NODE], ("node", "npm", "npx"), r"node(?:\.?js)?"),
		(languages.PACKAGES[languages.JAVA], ("java", "javac"), r"(?:open ?)?jdk(?: ?21)?|java(?: 21)?"),
		(languages.PACKAGES[languages.GO], ("go",), r"golang|go(?: language| compiler)"),
		(languages.PACKAGES[languages.CSHARP], ("dotnet",), r"(?:the )?(?:dot ?net|\.net)(?: ?10)?(?: sdk| kit)?"),
		(languages.PACKAGES[languages.RUST], ("rustup", "cargo", "rustc")[1 if host.LINUX else 0:], r"rust(?:up)?"),
		(languages.PACKAGES[languages.C], ("clang", "clang++"), r"llvm(?:[- ]mingw)?|clang"),
	))
_WHY = {package["source"]: package["why"] for package in languages.PACKAGES.values()}


def _phrase(what):
	text = " ".join(str(what or "").lower().split()).strip(" .!?\"'`")
	return re.sub(r"^(?:the|a|an|that|this|my|some)\s+", "", text)


def known(what):
	"""The Tool in KNOWN that a name, a command or what people call it means, or None."""
	text = _phrase(what)
	bare = psalike._bare(text)
	if not text:
		return None
	for tool in KNOWN:
		if bare in tool.commands or bare in (tool.source.lower(), tool.name.lower()) or tool.words and re.fullmatch(tool.words, text):
			return tool
	return None


def suited(what):
	"""The Tool that does what a job on the command line asks for, where the words name no tool, or None."""
	text = " ".join(str(what or "").split())
	return next((tool for tool in KNOWN if tool.suits and re.search(tool.suits, text, re.IGNORECASE)), None)


_IDENT = re.compile(r"[A-Za-z0-9][\w+-]*(?:\.[\w+-]+)+\Z")
_NAME = re.compile(r"[A-Za-z0-9][\w.+-]{1,40}\Z")


def isIdent(what):
	"""Whether a word is a package's own name in winget, such as jqlang.jq, and no file's name."""
	return _IDENT.match(str(what or "")) is not None and re.search(r"[A-Za-z]{2}", what) is not None and not re.search(r"\.(?:exe|msi|zip|apk|com|net|org|io|dev|txt|pdf|docx?|py|js|html?|deb|rpm|dmg)\Z", what, re.IGNORECASE)


def mayBe(what):
	"""Whether a word can be a tool's name at all."""
	return _NAME.match(str(what or "")) is not None


# --- What the user's words ask for ---

# What is typed for the tools VisionClaw installed here, of which some are known to nobody but winget: with these the words that use or remove one are understood.
_mine = set()


def mine(name):
	"""Whether VisionClaw installed a tool that is typed so, on this computer."""
	return str(name or "").lower() in _mine


_LINE = r"(?:command[- ]?line|cli|terminal|console|headless)"
_THING = r"(?:tools?|utilit(?:y|ies)|programs?|commands?|packages?)"
_TAIL = r"(?:\s+(?:for me|too|as well|again|first|here|(?:on|onto|to|from|off) (?:this|my|the) (?:computer|pc|laptop|machine|system)|(?:with|using|from|through|via) winget|to (?:the|its) (?:newest|latest|current|last) version|so (?:that )?(?:i|we) can\b.*))*"
_DOES = re.compile(
	r"^(?P<verb>get rid of|(?:re)?install|download(?: and install)?|set ?up|get|fetch|grab|add|have|update|upgrade|remove|uninstall|delete)\s+(?:me\s+)?(?P<what>.+?)" + _TAIL + "$", re.IGNORECASE)
# The same said round the tool's name: "put adb on this computer", "take adb off", "bring yt-dlp up to date", "winget install jqlang.jq", and "... remove it" after it.
_ROUND = (
	(re.compile(r"^put\s+(?P<what>.+?)\s+(?:on|onto) (?:this|my|the) (?:computer|pc|laptop|machine|system)(?: for me| too| again)*$", re.IGNORECASE), "install"),
	(re.compile(r"^take\s+(?P<what>.+?)\s+off(?: (?:this|my|the) (?:computer|pc|laptop|machine|system))?(?: again)?$", re.IGNORECASE), "remove"),
	(re.compile(r"^(?:bring|get)\s+(?P<what>.+?)\s+up to date$|^is\s+(?P<other>.+?)\s+(?:still )?(?:up to date|the (?:newest|latest) version)\W*$", re.IGNORECASE), "update"),
	(re.compile(r"^winget (?:install|add)\s+(?:--?id\s+)?(?P<what>[\w.+-]+)(?:\s+(?:-e|--exact|--silent|-h|(?:--source|-s)\s+winget))*$", re.IGNORECASE), "install"),
)
_THEN_IT = re.compile(r"^(?P<before>.{2,80}?)[\s,.;]+(?:(?:so|and|please|then|can you)\s+)*(?P<verb>remove|uninstall|delete|install|download|get|update) it$", re.IGNORECASE)
_MIND = re.compile(r"^(?:would you )?mind (?P<verb>install|download|remov|uninstall|updat|upgrad|delet|gett|sett)ing\b", re.IGNORECASE)
_WHOLE = {"remov": "remove", "updat": "update", "upgrad": "upgrade", "delet": "delete", "gett": "get", "sett": "set"}
_WANTS = re.compile(r"^i(?:'d| would)? (?:need|want|like)(?: to (?:have|get))?\s+(?P<what>.+?)" + _TAIL + "$", re.IGNORECASE)
_HERE = re.compile(
	r"^(?:is|are|do i have|have i got|do you have|have you got|did you (?:install|download|get)|check (?:if|whether))\s+(?P<what>.+?)(?:\s+(?:is|are))?(?:\s+(?:installed|here|ready|set up|there|downloaded))?" + _TAIL + r"\W*$", re.IGNORECASE)
_AWAY = ("remove", "uninstall", "delete", "get rid of")
_NEWER = ("update", "upgrade")
_MARKED = re.compile(rf"\b{_LINE}\b|\b(?:tool|utility)s? (?:called|named)\b", re.IGNORECASE)


def _names(what, marked):
	"""The tools a stretch of words names, by what is typed or by winget's own name; [] where any of it is no tool's name."""
	from . import cmdline  # it reads what the tools of a command line are called, and asks this module in turn
	if known(what) is not None:
		return [known(what).commands[0]]
	bare = re.sub(rf"^(?:(?:the|a|an|this|that)\s+)?(?:{_LINE}\s+)?(?:{_THING}\s+)?(?:(?:called|named)\s+)?|(?:\s+{_LINE})?(?:\s+{_THING})?$", "", str(what).strip(" .!?\"'`"), flags=re.IGNORECASE)
	found = []
	for part in re.split(r"\s*(?:,|\band\b|\bplus\b)\s*", bare):
		low = psalike._bare(part)
		if known(part) is not None:
			found.append(known(part).commands[0])
		elif isIdent(part):
			found.append(part)
		elif mine(low):
			found.append(low)
		elif low in cmdline.TOOLS and low not in toolpacks.COMMANDS and not revtools.named(low) or marked and mayBe(part) and low not in cmdline._EVERYDAY and low not in toolpacks.COMMANDS:
			found.append(low)
		elif part:
			return []
	return list(dict.fromkeys(found))


def wish(text):
	"""What a request asks about a tool by its name, in the form of toolpacks.wish, with "tools" for several and "update"; or None. "guess": only the word
	install says that a tool may be meant, so what winget says of it has to say so too."""
	said = goose.plain(text)
	if not said or len(said.split()) > 16:
		return None
	mind = _MIND.match(said)
	if mind:
		said = _WHOLE.get(mind.group("verb").lower(), mind.group("verb")) + said[mind.end():]
	after = _THEN_IT.match(said)
	if after:
		# "I no longer need tesseract, uninstall it": the tool is named before.
		named = next((word.strip(".,;:!?") for word in after.group("before").split() if known(word.strip(".,;:!?")) is not None and word.lower() not in psalike.AMBIGUOUS), "")
		said = f"{after.group('verb')} {named}" if named else said
	inWinget = re.match(r"(?:use|using|with) winget(?: to|,)?\s+(?=\S)", said, re.IGNORECASE)
	if inWinget:
		said = said[inWinget.end():] + " with winget"
	found, verb = None, ""
	for pattern, does in _ROUND:
		found = found or pattern.match(said)
		verb = does if found and not verb else verb
	if found:
		# Any word may stand there: only a tool's name counts.
		what = found.group("what") or found.group("other")
		if not _names(what, False) and not re.match(r"winget\b", said, re.IGNORECASE):
			found, verb = None, ""
	if not found:
		found = None if _HERE.match(said) else _DOES.match(said)
		if found:
			verb = " ".join(found.group("verb").lower().split())
		else:
			found = _WANTS.match(said) or _HERE.match(said)
	if not found:
		return None
	marked = _MARKED.search(said) is not None or re.search(r"\b(?:with|using|from|through|via) winget\b|^winget\b", said, re.IGNORECASE) is not None
	what, guess = found.group("what") or found.group("other"), False
	names = _names(what, marked)
	if not names and re.match(r"(?:re)?install\b", said, re.IGNORECASE) and mayBe(what) and not isIdent(what):
		from . import cmdline
		names = [what.lower()] if what.lower() not in cmdline._EVERYDAY and what.lower() not in psalike.names() and not revtools.named(what) and what.lower() not in _OWN and not re.search(r"\.\w+$", what) else []
		guess = bool(names)
	# "Get go", "I want java": an everyday word is a tool only where it is to be installed or removed.
	if not names or not re.search(r"install|download|set|up", verb or said) and not marked and any(name in psalike.AMBIGUOUS for name in names):
		return None
	if not verb and _HERE.match(said):
		job = toolpacks.TOOLS_INFO
	else:
		job = toolpacks.REMOVE_TOOL if verb in _AWAY else toolpacks.GET_TOOL
	return {"job": job, "tool": names[0], "tools": names, "pack": False, "all": False, "update": verb in _NEWER, "guess": guess}


# What VisionClaw installs itself by jobs of its own, or is.
_OWN = frozenset("goose visionclaw nvda ffmpeg janas engine updates update everything it this that them coreutils pyinstaller python windows".split())


# --- What winget says ---

# The labels of `winget show`, in every language winget speaks.
_LABELS = {
	"version": ("version", "versión", "versione", "バージョン", "버전", "versão", "версия", "版本"),
	"publisher": ("publisher", "herausgeber", "editor", "editore", "公開元", "게시자", "fornecedor", "издатель", "发布者", "發行者"),
	"homepage": ("homepage", "startseite", "página principal", "page d’accueil", "home page", "ホーム ページ", "홈페이지", "página inicial", "домашняя страница", "主页", "首頁"),
	"licence": ("license", "lizenz", "licencia", "licence", "licenza", "ライセンス", "라이선스", "licença", "лицензия", "许可证", "授權"),
	"about": ("description", "beschreibung", "descripción", "descrizione", "説明", "설명", "descrição", "описание", "描述"),
	"type": ("installer type", "installertyp", "tipo de instalador", "type du programme d’installation", "tipo di programma di installazione", "インストーラーの種類", "설치 관리자 유형", "тип установщика", "安装程序类型", "安裝程式類型"),
}
_BY_LABEL = {label: key for key, labels in _LABELS.items() for label in labels}


def _words(text):
	return str(text or "").replace("\r\n", "\n").replace("\r", "\n")


def readShow(text, ident=""):
	"""What `winget show` says of one package: {"id", "name", "version", "publisher", "licence", "homepage", "about", "type", "url", "sha256", "brings"}, or None
	where it says none. Read by its form and its labels, whatever language winget speaks."""
	facts, lines = {}, _words(text).split("\n")
	for number, line in enumerate(lines):
		if "id" not in facts:
			head = re.match(r"\s*(.*\S)\s*\[([^\[\]\s]+)\]\s*$", line)
			if head and _IDENT.match(head.group(2)) and (not ident or head.group(2).lower() == ident.lower()):
				facts.update(id=head.group(2), name=re.sub(r"^\S+\s+", "", head.group(1)))
			continue
		label, colon, value = line.replace("\uff1a", ":", 1).partition(":")
		key = _BY_LABEL.get(" ".join(label.replace("\xa0", " ").split()).lower()) if colon else None
		if key and key not in facts and (not line[:1].isspace() or key == "type") and value.strip():
			facts[key] = value.strip()
		elif key == "about" and key not in facts:
			facts[key] = next((other.strip() for other in lines[number + 1:number + 4] if other.strip()), "")
		if re.search(r"\b[0-9a-fA-F]{64}\s*$", line):
			facts["sha256"] = line.split()[-1].lower()
			link = re.search(r"https?://\S+", lines[number - 1])
			facts["url"] = link.group(0) if link else ""
	brings, inside = [], None
	for line in lines:
		if re.match(r"\s+- .*[:\uff1a]\s*$", line):
			inside = len(line) - len(line.lstrip())
		elif inside is not None and line.strip():
			first = line.split()[0]
			if len(line) - len(line.lstrip()) > inside and _IDENT.match(first):
				brings.append(first)
			else:
				inside = None
	if "id" not in facts or not re.match(r"\S+\Z", facts.get("version", "")):
		return None
	# Whether the list itself says that this is a tool for the command line: it comes without an installer, or is described as one.
	facts["line"] = "portable" in facts.get("type", "").lower() or re.search(r"\bcli\b|\bcommand[- ]line\b|\bterminal\b|\bconsole\b", str(text), re.IGNORECASE) is not None
	return dict({key: "" for key in ("publisher", "licence", "homepage", "about", "type", "url", "sha256")}, brings=brings, **facts)


def readSearch(text):
	"""The packages `winget search` lists, best first: [{"id", "name", "version", "match"}]. Read by its columns, and where those do not fit by the form of a
	package's name."""
	lines = _words(text).split("\n")
	rule = next((number for number, line in enumerate(lines) if re.match(r"-{5,}\s*$", line)), 0)
	if not rule:
		return []
	starts, rows = [found.start() for found in re.finditer(r"(?<!\S)\S", lines[rule - 1].lstrip("\b\\|/- "))], []
	for line in lines[rule + 1:]:
		parts = [line[start:end].strip() for start, end in zip(starts, starts[1:] + [None])] if len(starts) >= 3 else []
		if len(parts) < 3 or not _IDENT.match(parts[1]) or " " in parts[2]:
			found = re.match(r"(?P<name>.+?)\s+(?P<id>[A-Za-z0-9][\w+-]*(?:\.[\w+-]*[A-Za-z][\w+-]*)+)\s+(?P<version>\S+)\s*(?P<match>.*)$", line)
			parts = [found.group("name"), found.group("id"), found.group("version"), found.group("match")] if found else []
		if parts:
			rows.append({"name": parts[0], "id": parts[1], "version": parts[2], "match": parts[3].strip() if len(parts) > 3 else ""})
	return rows


def fitting(rows, name):
	"""(those of the packages found that are the tool of this name, the others that are near it)."""
	low = str(name or "").lower()
	plain = lambda text: re.sub(r"[^a-z0-9]", "", str(text or "").lower())  # noqa: E731
	sure = [row for row in rows if low in (row["id"].lower(), row["name"].lower()) or plain(row["id"].split(".", 1)[-1]) == plain(low) or plain(row["name"]) == plain(low) or re.search(
		rf":\s*{re.escape(low)}(?:\.exe)?\s*$", row["match"], re.IGNORECASE) and not re.match(r"(?i)tag\b", row["match"])]
	# A package that is the tool itself goes before one that only carries its command.
	exact = [row for row in sure if low in (row["id"].split(".")[-1].lower(), row["name"].lower())]
	return exact or sure, [row for row in rows if row not in sure]


# --- What is asked and said ---

def _begin(text):
	"""The beginning of what a maker says of a tool, in whole sentences."""
	text = " ".join(str(text or "").split())
	if len(text) <= MAX_SAID:
		return text
	ends = [found.end() for found in re.finditer(r"[.!?](?=\s)", text[:MAX_SAID])]
	return text[:ends[-1]] if ends else text[:MAX_SAID].rsplit(" ", 1)[0] + ", and more"


def _host(url):
	found = re.match(r"https?://([^/\s]+)", str(url or ""))
	return found.group(1) if found else ""


def _site(url):
	return re.sub(r"^https?://(?:www\.)?|/+$", "", str(url or ""))


def question(facts, tool=None, why="", uac="", old=""):
	"""What is asked before a tool is installed or updated. facts: readShow's; tool: the Tool plain code knows, or None; why: said first; old: the version that is here."""
	name = tool.name if tool is not None else facts["name"] or facts["id"]
	what = (_WHY.get(tool.source) or f"It is there to {tool.what}.") if tool is not None else ""
	size = f"{tool.mb} MB, " if tool is not None and tool.mb else ""
	brings = tool.brings if tool is not None and facts["brings"] else ", ".join(facts["brings"])
	portable = "portable" in facts["type"].lower()
	lines = [
		(why + " " if why else "") + (f"Update {name} from version {old} to {facts['version']}?" if old else f"Install {name}, version {facts['version']}?") + (" " + what if what else ""),
		("" if tool is not None else "VisionClaw's makers have not checked this tool; all that is known of it is what winget's list says. "
			+ (f"There it is described so: {_begin(facts['about'])} " if facts["about"] else "")) +
		f"Its maker is {facts['publisher'] or 'not named'}" + (f", its website {_site(facts['homepage'])}" if facts["homepage"] else "") + (
			f", and its licence {facts['licence']}" if facts["licence"] else ", and the list names no licence") + ".",
		f"Windows' own package manager, winget, downloads it, {size}" + (f"from {_host(facts['url'])}, " if facts["url"] else "") +
		"and compares it with the checksum in its list: that shows that the file arrived whole, and not what it does." + (f" It brings along {brings}." if brings else ""),
		("It gets a folder of its own, no installer runs, and its command may be added to the PATH." if portable else "Its installer runs without a window of its own, and may add it to the PATH and to the Start menu."
			+ (f" {uac}" if uac else "")),
	]
	if tool is not None and tool.online:
		lines.append(tool.online)
	lines.append(f"To remove it again, say: remove {called(facts, tool)}.")
	return "\n".join(line.strip() for line in lines)


def called(facts, tool=None):
	"""The word that names a tool in what the user says next."""
	return tool.commands[0] if tool is not None else str(facts["id"]).split(".")[-1].lower()


def pick(name, sure, near):
	"""(the question, its answers) where winget has several tools for a name, or none of exactly that name."""
	rows = (sure or near)[:MAX_OFFERED]
	said = f"winget has {len(sure)} tools called {name}. Which one do you mean?" if sure else f"winget has no tool called {name}. These are near it. Do you mean one of them?"
	return said, [f"{row['name']}, {row['id']}, version {row['version']}" for row in rows] + [NONE]


def nothing(name):
	return f"winget, Windows' own package manager, knows no tool called {name}, so nothing was downloaded. To look for it yourself, say: search the web for {name} download."


def noTool(facts):
	"""Said where only the word install pointed at a tool, and winget's list has a program with windows under that name."""
	name = facts["name"] or facts["id"]
	return (
		f"winget has {name}, but nothing in its list says that this is a command-line tool, and VisionClaw installs only those. Nothing was downloaded. If it is one all the same, say: "
		f"install the command line tool {called(facts)}. Else say: search the web for {name} download.")


def noFacts(name):
	return f"winget said nothing about {name}. Mostly that means that this computer is not online. Nothing was downloaded."


def here(name, path):
	return f"{name} is on this computer already, at {path}. Nothing was downloaded."


def notHere(name):
	return f"{name} is not on this computer. To have it installed, say: install {name}. VisionClaw asks you first."


def newest(name, version):
	return f"{name} is up to date: winget's newest is version {version}, which is the one that is here."


def notOurs(name, path):
	return f"{name} is on this computer, at {path}, but VisionClaw did not install it, so VisionClaw does not change it. " + (
		"What the system brought is updated with the system; what you installed yourself is in Sona Manager." if host.LINUX else "To update or remove it yourself: Windows Settings, Apps, Installed apps.")


def needs(name):
	return f"What you asked for needs {name}, which is not on this computer."


NO_WINGET = "winget, Windows' own package manager, is not on this computer, and it is the only way VisionClaw installs a tool. Nothing was downloaded."
SAID_NO = "You said no, so nothing was downloaded."


def asking(name):
	return f"VisionClaw asks winget, Windows' own package manager, about {name}."


def installed(facts, tool, commands, path):
	"""Said once it is here: what it is called on the command line, and what the user can say now."""
	name = tool.name if tool is not None else facts["name"] or facts["id"]
	if not path:
		return (
			f"winget says that {name} {facts['version']} is installed, but VisionClaw does not find its command yet. It may be found after NVDA was started again, or after the next sign-in to Windows.")
	many = ", ".join(commands[:-1]) + " and " + commands[-1] if len(commands) > 1 else commands[0]
	first = commands[0]
	use = {"adb": "say: list my phones with adb", "scrcpy": "say: run scrcpy --no-video"}.get(first) or f"say what you want done, and add: with {first}. To learn about it, say: how do I use {first}"
	return f"{name} {facts['version']} is installed. " + (f"Its command is {many}." if len(commands) == 1 else f"Its commands are {many}.") + f" To use it, {use}."


def cannot(name, done):
	"""Said where it is not there afterwards. done: psrun.Done."""
	ended = getattr(done, "ended", "")
	why = {"stopped": " You stopped it. If its installer had already begun, it may still finish.", "timeout": " It did not finish in time and was ended.", "no-start": " Windows did not start winget."}.get(ended, "")
	said = "" if ended else toolpacks._said(done)
	return f"{name} was not installed.{why}" + (f" winget said: {said}" if said else "")


# --- What is here ---

class Shelf:
	"""The tools that came through winget on one computer: looked for, asked about, installed, removed. tools: toolpacks.Tools, whose list tools.json and whose way to run
	winget and to ask Windows it uses."""

	def __init__(self, tools):
		self.tools = tools

	def _run(self, arguments, cancel, seconds):
		winget = self.tools.winget()
		if not winget or self.tools.run is None:
			return None
		return self.tools.run(winget, arguments, cancel=cancel, timeout=seconds)

	def facts(self, ident, cancel=None):
		"""readShow's facts of the package that winget has now, or None."""
		done = self._run(["show", "--id", ident, "--exact", "--source", "winget", "--accept-source-agreements", "--disable-interactivity"], cancel, SHOW_SECONDS)
		return readShow(getattr(done, "out", ""), ident)

	def search(self, name, cancel=None):
		done = self._run(["search", name, "--source", "winget", "--accept-source-agreements", "--disable-interactivity"], cancel, SHOW_SECONDS)
		return readSearch(getattr(done, "out", ""))

	# Where a tool is.

	def _packages(self, source="*"):
		return os.path.join(self.tools.system.env("LOCALAPPDATA"), "Microsoft", "WinGet", "Packages", (glob.escape(source) + "_*") if source != "*" else "*")

	def find(self, name, tool=None):
		"""The path of a tool's program: where Windows looks now, where it will look for a program started from now on, winget's own folder, and where its
		installer puts it; or None."""
		bare = psalike._bare(name)
		if not mayBe(bare):
			return None
		self.tools.forget()
		found = self.tools.resolve(bare)
		if found is not None:
			return found.path
		env = self.tools.system.env
		local = env("LOCALAPPDATA")
		if local:
			link = os.path.join(local, "Microsoft", "WinGet", "Links", bare + ".exe")
			if os.path.isfile(link):
				return link
			for depth in ("", "*", os.path.join("*", "*")):
				there = sorted(glob.glob(os.path.join(self._packages(tool.source if tool is not None else "*"), depth, bare + ".exe")))
				if there:
					return there[-1]
		parts = {"programs": env("ProgramW6432") or env("ProgramFiles"), "local": local}
		for pattern in (tool or known(bare) or Tool("", "", (), "")).places:
			if parts[re.search(r"{(\w+)}", pattern).group(1)]:
				there = sorted(path for path in glob.glob(os.path.join(pattern.format(**parts), bare + ".exe")) if os.path.isfile(path))
				if there:
					return there[-1]
		# Last of all, a tool that came from a GitHub releases page into VisionClaw's own tools folder (claw/gittool.py).
		from . import gittool
		return gittool.pathOf(self.tools, bare)

	def commands(self, facts, tool=None):
		"""What a package that is here brought to type: [names]; from winget's own folder where it has no installer, else what plain code knows of it."""
		names = [name for name in (tool.commands if tool is not None else ()) if self.find(name, tool)]
		if names:
			return names
		found = []
		for depth in ("", "*", os.path.join("*", "*")):
			found += [os.path.splitext(os.path.basename(path))[0].lower() for path in sorted(glob.glob(os.path.join(self._packages(facts["id"]), depth, "*.exe")))]
			if found:
				break
		own = called(facts, tool)
		return ([own] if own in found else []) + [name for name in dict.fromkeys(found) if name != own][:8] if found else [own] if self.find(own) else []

	# The list of what was installed.

	def tell(self):
		"""Tell the reading of the words what is here: when VisionClaw starts, and after each change."""
		from . import gittool
		_mine.clear()
		_mine.update(str(name).lower() for entry in self.ours() for name in entry.get("commands") or ())
		_mine.update(gittool.commands(self.tools))

	def ours(self):
		"""The entries of tools.json that VisionClaw installed by this way and did not remove."""
		seen, found = set(), []
		for entry in reversed(self.tools.data()["tools"]):
			ident = str(entry.get("id") or "")
			if ident.startswith(PREFIX) and ident not in seen:
				seen.add(ident)
				if entry.get("state") == toolpacks.INSTALLED:
					found.insert(0, entry)
		return found

	def oursOf(self, what):
		"""The entry a name means, or None."""
		tool, text = known(what), _phrase(what)
		for entry in self.ours():
			if tool is not None and entry.get("source") == tool.source or text in [str(entry.get("source", "")).lower(), str(entry.get("name", "")).lower()] + [str(name).lower() for name in entry.get("commands") or ()]:
				return entry
		return None

	def install(self, facts, tool=None, request="", cancel=None, update=False):
		"""Install or update a package whose question was answered with yes. (worked, sentences)."""
		name = tool.name if tool is not None else facts["name"] or facts["id"]
		if not self.tools.winget():
			return False, NO_WINGET
		done = self._run(
			["upgrade" if update else "install", "--id", facts["id"], "--exact", "--source", "winget", "--version", facts["version"], "--silent", "--accept-package-agreements", "--accept-source-agreements",
				"--disable-interactivity"], cancel, INSTALL_SECONDS)
		commands = self.commands(facts, tool)
		worked = bool(commands) if not update else getattr(done, "exit", 1) == 0
		if not worked and getattr(done, "exit", 1) != 0:
			return False, cannot(name, done) if not update else f"{name} was not updated." + (f" winget said: {toolpacks._said(done)}" if toolpacks._said(done) else "")
		path = self.find(commands[0], tool) if commands else ""
		self.tools.data()["tools"].append({
			"id": PREFIX + facts["id"], "name": name, "version": facts["version"], "route": "winget", "source": facts["id"], "when": self.tools.today(), "request": request, "commands": commands, "path": path or "",
			"state": toolpacks.INSTALLED})
		self.tools.save()
		self.tell()
		return True, f"{name} is now version {facts['version']}." if update else installed(facts, tool, commands, path)

	def removeQuestion(self, entry):
		return (
			f"Remove {entry['name']} from this computer? VisionClaw installed it on {entry.get('when', 'an earlier day')}. winget uninstalls it. What came along with it stays, because other programs may use it. "
			"You can have it installed again any time.")

	def remove(self, entry, cancel=None):
		"""Uninstall what VisionClaw installed, and look again. (worked, sentences)."""
		if not self.tools.winget():
			return False, "winget is not on this computer, so VisionClaw cannot uninstall it. To remove it yourself: Windows Settings, Apps, Installed apps."
		done = self._run(["uninstall", "--id", entry["source"], "--exact", "--silent", "--accept-source-agreements", "--disable-interactivity"], cancel, REMOVE_SECONDS)
		path, waited = str(entry.get("path") or ""), 0.0
		# An installer may take its own folder away a moment after winget is back (seen with Coreutils on 2026-11-20).
		while path and os.path.isfile(path) and waited < toolpacks.SETTLE_SECONDS and self.tools.wait(cancel, toolpacks.SETTLE_STEP):
			waited += toolpacks.SETTLE_STEP
		self.tools.forget()
		if os.path.isfile(path) if path else getattr(done, "exit", 1) != 0:
			said = toolpacks._said(done)
			return False, f"{entry['name']} is still on this computer." + (f" winget said: {said}" if said else "")
		entry["state"], entry["removed"] = toolpacks.REMOVED, self.tools.today()
		self.tools.save()
		self.tell()
		return True, f"{entry['name']} was removed from this computer."

	def used(self, name):
		"""Keep that a tool of VisionClaw's was used today."""
		entry = self.oursOf(name)
		if entry is not None and entry.get("lastUsed") != self.tools.today():
			entry["lastUsed"] = self.tools.today()
			self.tools.save()

	def infoText(self):
		"""What came by this way, and what can: for the question which tools VisionClaw installed or can get."""
		lines = []
		for entry in self.ours():
			commands = ", ".join(entry.get("commands") or ()) or "none found"
			lines.append(
				f"VisionClaw installed {entry['name']}, version {entry.get('version')}, through winget on {entry.get('when')}" + (f", because you asked: \"{entry['request']}\"" if entry.get("request") else "")
				+ f". What you type: {commands}. " + (f"Last used on {entry['lastUsed']}. " if entry.get("lastUsed") else "") + f"To remove it, say: remove {(entry.get('commands') or [entry['name']])[0]}.")
		free = [tool for tool in KNOWN if tool.what and not self.find(tool.commands[0], tool)]
		if free:
			lines.append("VisionClaw can install these when you ask, each after a question: " + "; ".join(f"{tool.commands[0]}, to {tool.what}" for tool in free) + ".")
		lines.append("Any other command-line tool that winget has can be installed too: say install, the words command line tool, and its name. Such a tool was not checked by VisionClaw's makers, and the question says so.")
		return "\n".join(lines)


def shelf(tools):
	"""The shelf of this computer: winget's, and on Linux that of Nix."""
	if host.LINUX:
		from ..onlinux import nixtools
		return nixtools.Shelf(tools)
	return Shelf(tools)
