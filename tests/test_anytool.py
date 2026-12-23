# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Any command-line tool the user names, through winget (claw/anytool.py, tooltools.py; the owner, 2026-12-23): what winget writes read in several languages, the
question, installing, updating and removing, the words, and what plain code knows of an Android phone's tools (claw/cmdline.py).
winget is a stand-in that writes what the real one wrote that day; nothing is installed, removed or downloaded, and nothing goes online."""
import os
import shutil
import sys
import tempfile
import types

import eval_tools
import harness  # noqa: F401
from visionClaw.claw import anytool, cmdline, toolpacks
from visionClaw.claw import task as taskModule

base = os.path.realpath(tempfile.mkdtemp(prefix="visionclaw-test-anytool-"))
SHA = "4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6"
YTDLP = f"""Found yt-dlp [yt-dlp.yt-dlp]
Version: 2026.12.12
Publisher: yt-dlp
Publisher Url: https://github.com/yt-dlp
Moniker: yt-dlp
Description: yt-dlp is a feature-rich command-line audio/video downloader with support for thousands of sites.
Homepage: https://github.com/yt-dlp/yt-dlp
License: Unlicense
License Url: https://github.com/yt-dlp/yt-dlp/blob/HEAD/LICENSE
Release Notes:
  Version: this is a line of the notes, and no version
Installer:
  Installer Type: portable
  Installer Url: https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp.exe
  Installer SHA256: {SHA}
  Offline Distribution Supported: true
  Dependencies: 
    - Package Dependencies: 
        DenoLand.Deno
        yt-dlp.FFmpeg
""".replace("\n", "\r\n")
SEARCH = """Name           Id                              Version  Match
---------------------------------------------------------------------
ExifTool       OliverBetz.ExifTool             13.70    
ExifGlass      PhapDieuDuong.ExifGlass         1.10.0.0 Tag: exiftool
ExifTool - Dev OliverBetz.ExifTool.Development 12.65    
""".replace("\n", "\r\n")


def reading():
	facts = anytool.readShow(YTDLP, "yt-dlp.yt-dlp")
	assert facts["id"] == "yt-dlp.yt-dlp" and facts["name"] == "yt-dlp" and facts["version"] == "2026.12.12" and facts["publisher"] == "yt-dlp" and facts["licence"] == "Unlicense", facts
	assert facts["type"] == "portable" and facts["url"].endswith("/yt-dlp.exe") and facts["sha256"] == SHA and facts["brings"] == ["DenoLand.Deno", "yt-dlp.FFmpeg"] and facts["line"], facts
	assert anytool.readShow(YTDLP, "other.tool") is None and anytool.readShow("No package found matching input criteria.\r\n") is None and anytool.readShow("") is None
	# In every language winget speaks: the labels as microsoft/winget-cli has them.
	for version, publisher, homepage, licence, kind, url, sha in (
			("Version:", "Herausgeber:", "Startseite:", "Lizenz:", "Installertyp:", "Installer-URL:", "Sha256-Installer:"),
			("Version\xa0:", "Publisher\xa0:", "Page d’accueil :", "Licence\xa0:", "Type du programme d’installation\xa0:", "URL du programme d’installation\xa0:", "SHA256 du programme d’installation\xa0:"),
			("Versión:", "Editor:", "Página principal:", "Licencia:", "Tipo de instalador:", "Dirección URL del instalador:", "Instalador SHA256:"),
			("Versão:", "Fornecedor:", "Página inicial:", "Licença:", "Tipo de instalador:", "URL do instalador:", "Instalador SHA256:"),
			("バージョン:", "公開元:", "ホーム ページ:", "ライセンス:", "インストーラーの種類:", "インストーラーの URL:", "インストーラーの SHA256:"),
			("Версия:", "Издатель:", "Домашняя страница:", "Лицензия:", "Тип установщика:", "URL-адрес установщика:", "SHA256 установщика:"),
			("版本:", "发布者:", "主页:", "许可证:", "安装程序类型：", "安装程序 URL：", "安装程序 SHA256：")):
		text = f"Gefunden jq [jqlang.jq]\r\n{version} 1.8.2\r\n{publisher} jqlang\r\n{homepage} https://github.com/jqlang/jq\r\n{licence} MIT License\r\nX:\r\n  {kind} portable\r\n  {url} https://github.com/a/jq.exe\r\n  {sha} {SHA}\r\n"
		facts = anytool.readShow(text, "jqlang.jq")
		assert facts and (facts["version"], facts["publisher"], facts["licence"], facts["homepage"], facts["type"], facts["url"], facts["sha256"]) == (
			"1.8.2", "jqlang", "MIT License", "https://github.com/jqlang/jq", "portable", "https://github.com/a/jq.exe", SHA), (version, facts)
	rows = anytool.readSearch(SEARCH)
	assert [(row["id"], row["version"]) for row in rows] == [("OliverBetz.ExifTool", "13.70"), ("PhapDieuDuong.ExifGlass", "1.10.0.0"), ("OliverBetz.ExifTool.Development", "12.65")] and rows[1]["match"] == "Tag: exiftool", rows
	sure, near = anytool.fitting(rows, "exiftool")
	assert [row["id"] for row in sure] == ["OliverBetz.ExifTool"] and len(near) == 2, (sure, near)
	assert anytool.readSearch("Name Id Version\n----------------\nlazygit JesseDuffield.lazygit 0.68.0\n")[0]["id"] == "JesseDuffield.lazygit" and anytool.readSearch("No package found.") == []
	assert anytool.fitting([{"name": "Zoom Workplace", "id": "Zoom.Zoom", "version": "7", "match": "Moniker: zoom"}], "zoom")[0]


def questions():
	facts = anytool.readShow(YTDLP)
	text = anytool.question(facts, anytool.known("yt-dlp"))
	assert text.startswith("Install yt-dlp, version 2026.12.12? It is there to save video and sound from many websites.") and "23 MB" in text and "github.com" in text and "Unlicense" in text and "ffmpeg, 196 MB" in text, text
	assert "it goes online" in text and "To remove it again, say: remove yt-dlp." in text and "have not checked" not in text and "checksum" in text, text
	# A tool that was not checked is said to be that, with winget's own words about it.
	text = anytool.question(dict(facts, name="fzf", id="junegunn.fzf", about="A finder. " * 60, type="wix", brings=[]), None, "Because.", "Windows asks you for permission.")
	assert text.startswith("Because. Install fzf, version 2026.12.12?") and "have not checked this tool" in text and "described so: A finder." in text and len(text) < 1300 and "Windows asks you for permission." in text and "say: remove fzf." in text, text
	assert "Update yt-dlp from version 1 to 2026.12.12?" in anytool.question(facts, anytool.known("yt-dlp"), old="1")
	for tool in anytool.KNOWN:
		assert anytool.known(tool.commands[0]) is tool and anytool.known(tool.source) is tool and (tool.what or tool.source in anytool._WHY), tool.source
		assert not any(word in anytool.question(facts, tool).lower() for word in ("click", "see the", "sandbox")), tool.source
	for words, name in (("convert letter.docx to markdown", "Pandoc"), ("take the text out of this picture", "Tesseract"), ("join two PDF files", "QPDF"), ("show the exif data of my photos", "ExifTool"), ("list my running programs", None),
			("play my phone's sound on this computer", "scrcpy"), ("download the video at https://example.org/x", "yt-dlp"), ("unpack notes.7z", "7-Zip"), ("what is my ip address", None)):
		assert getattr(anytool.suited(words), "name", None) == name, (words, anytool.suited(words))


def words():
	"""Both sets as they stand after the rules made from them; and that no older request is taken is held by the other tests of the planner's words."""
	for name, least in (("requests-tools-held", 50), ("requests-tools-held2", 48)):
		right, _many = eval_tools.score(name)
		assert right >= least, (name, right)
	wish = anytool.wish
	assert wish("install adb and yt-dlp")["tools"] == ["adb", "yt-dlp"] and wish("update adb")["update"] and not wish("install adb")["update"]
	assert wish("winget install sharkdp.fd")["tool"] == "sharkdp.fd" and wish("install lazygit")["guess"] and not wish("install the command line tool lazygit")["guess"]
	for text in ("install it", "install my Garden program", "install the add-on Weather", "get grep", "install ghidra", "install goose", "get node", "install windows", "install report.pdf", "remove the last word", "add a line about java"):
		assert wish(text) is None, (text, wish(text))


def commands():
	for command, kind in (("adb shell", "typing"), ("adb -s R5CT shell", "typing"), ("adb shell ls /sdcard", ""), ("adb logcat", "runs"), ("adb logcat -d", ""), ("adb devices", ""), ("scrcpy --no-window", "runs"), ("scrcpy --list-displays", ""),
			("ssh me@example.org", "typing"), ("ssh me@example.org uptime", ""), ("python", "typing"), ("python -V", ""), ("python x.py", ""), ("ping -t 1.1.1.1", "runs"), ("ping 1.1.1.1", ""), ("sqlite3", "typing"), ("", "")):
		assert cmdline.stays(command) == kind, (command, cmdline.stays(command))
	assert "no longer out of the phone" in cmdline.opened("scrcpy --no-window", cmdline.RUNS) and "this keyboard goes to the phone" in cmdline.opened("scrcpy --keyboard=uhid", cmdline.RUNS)
	for text, command in (("list my phones with adb", "adb devices -l"), ("play my phone's sound on this computer", "scrcpy --no-window"), ("use my phone with this keyboard", "scrcpy --keyboard=uhid"), ("play some music", ""), ("use my phone", ""),
			("read my phone number", ""), ("turn down the sound of my computer", "")):
		assert cmdline.ready(text) == command, (text, cmdline.ready(text))
	head = "List of devices attached\r\n"
	for said, wanted in ((head + "\r\n", cmdline.NO_PHONE), (head + "R5\tdevice\r\n", ""), (head + "R5             device product:a model:b\r\n", ""), (head + "R5\tunauthorized\r\n", cmdline.NOT_ALLOWED), (head + "R5\toffline\r\n", cmdline.OFFLINE),
			(head + "R5\tdevice\r\nR6\tunauthorized\r\n", ""), ("adb.exe: no devices/emulators found", cmdline.NO_PHONE), ("adb.exe: more than one device/emulator", cmdline.SEVERAL), ("adb.exe: device unauthorized.", cmdline.NOT_ALLOWED),
			("* daemon not running; starting now at tcp:5037\r\n* daemon started successfully\r\n" + head + "\r\n", cmdline.NO_PHONE), ("Success", ""), ("", "")):
		assert cmdline.phoneTrouble(said) == wanted, (said, cmdline.phoneTrouble(said))
	assert cmdline.wantsPhone("copy the newest photo off my phone") and not cmdline.wantsPhone("pair my phone over wifi with adb")


class Windows(toolpacks.System):
	def env(self, name):
		return {"LOCALAPPDATA": os.path.join(base, "local"), "ProgramFiles": os.path.join(base, "programs"), "SystemRoot": os.path.join(base, "windows")}.get(name, "")

	def machinePath(self):
		return []

	userPath = processPath = machinePath


class Winget:
	"""winget as it wrote that day. have: packages by name, each what `winget show` says; what is installed is made as a file, and taken away again."""

	def __init__(self):
		self.calls, self.fail, self.have, self.found = [], "", {"yt-dlp.yt-dlp": YTDLP}, ""

	def __call__(self, path, arguments, cancel=None, timeout=60, **more):
		assert os.path.basename(path) == "winget.exe" and os.path.isabs(path)
		self.calls.append(arguments)
		done = types.SimpleNamespace(out="", err="", exit=0, ended="")
		if arguments[0] == "search":
			done.out = self.found
			return done
		ident = arguments[arguments.index("--id") + 1]
		tool = os.path.join(base, "local", "Microsoft", "WinGet", "Packages", ident + "_Microsoft.Winget.Source", ident.split(".")[-1].lower() + ".exe")
		if arguments[0] == "show":
			done.out = self.have.get(ident, "No package found matching input criteria.")
		elif self.fail:
			done.exit, done.out = 1, self.fail
		elif arguments[0] in ("install", "upgrade"):
			assert arguments[1:7] == ["--id", ident, "--exact", "--source", "winget", "--version"] and "--disable-interactivity" in arguments, arguments
			os.makedirs(os.path.dirname(tool), exist_ok=True)
			open(tool, "w").close()
		elif arguments[0] == "uninstall":
			os.remove(tool)
		return done


def fromWordsToAnswer():
	"""tooltools.py with stand-ins for NVDA: asked every time, installed, found, updated, removed, and the list of it."""
	sys.modules["config"] = types.SimpleNamespace(conf={"visionClaw": {}})
	import visionClaw
	visionClaw.taketools = sys.modules["visionClaw.taketools"] = types.SimpleNamespace(kitFor=lambda plugin: types.SimpleNamespace(infoText=lambda: "", ours=lambda ident: False))
	from visionClaw import tooltools
	os.makedirs(os.path.join(base, "local", "Microsoft", "WindowsApps"))
	open(os.path.join(base, "local", "Microsoft", "WindowsApps", "winget.exe"), "w").close()
	winget, asked, answers = Winget(), [], []
	plugin = types.SimpleNamespace(tools=toolpacks.Tools(os.path.join(base, "data", "tools"), system=Windows(), run=winget, wait=lambda cancel, seconds: False), dataDir=os.path.join(base, "data"))

	def ask(question, choices):
		asked.append(question)
		wanted = answers.pop(0)
		return next(index for index, choice in enumerate(choices) if wanted in choice)

	plugin.clawAsk = ask
	made = {}
	tooltools.register(lambda name, description, fn, fields, **options: made.update({name: fn}), plugin, lambda *a, **k: None, None, None, lambda question: ask(question, ["yes", "No"]) == 0 or (_ for _ in ()).throw(RuntimeError("no")))

	def say(words, *said):
		asked.clear()
		answers[:] = said
		wish = toolpacks.wish(words)
		assert wish, words
		task = taskModule.Task(words)
		try:
			return made[wish["job"]](task, words)
		except Exception as e:
			return f"{type(e).__name__}: {e}"
		finally:
			assert not answers, (words, "not asked for", answers)

	installs = lambda: [call for call in winget.calls if call[0] in ("install", "upgrade", "uninstall")]  # noqa: E731
	assert say("install yt-dlp", "No") == anytool.SAID_NO and not installs() and "Install yt-dlp" in asked[0]
	result = say("install yt-dlp", "Yes, install it")
	assert result.startswith("yt-dlp 2026.12.12 is installed. Its command is yt-dlp. To use it, ") and len(installs()) == 1 and "2026.12.12" in installs()[0], result
	entry = plugin.tools.data()["tools"][-1]
	assert entry["id"] == "winget:yt-dlp.yt-dlp" and entry["request"] == "install yt-dlp" and entry["commands"] == ["yt-dlp"] and os.path.isfile(entry["path"]), entry
	assert "is on this computer already" in say("install yt-dlp") and not asked and len(installs()) == 1
	assert say("is yt-dlp installed").startswith("Yes, yt-dlp is on this computer") and say("is pandoc installed").startswith("No, pandoc is not on this computer. To have it installed, say: install pandoc.")
	listed = say("what command line tools can you install")
	assert "VisionClaw installed yt-dlp, version 2026.12.12" in listed and "adb, to let this computer talk to an Android phone" in listed and "What you type: yt-dlp." in listed, listed
	assert "is up to date" in say("update yt-dlp") and not asked
	winget.have["yt-dlp.yt-dlp"] = YTDLP.replace("2026.12.12", "2027.1.2")
	result = say("update yt-dlp", "Yes, update it")
	assert "from version 2026.12.12 to 2027.1.2" in asked[0] and result == "yt-dlp is now version 2027.1.2." and installs()[-1][0] == "upgrade", (asked, result)
	assert len(anytool.Shelf(plugin.tools).ours()) == 1
	result = say("uninstall yt-dlp", "yes")
	assert result == "yt-dlp was removed from this computer." and installs()[-1][:3] == ["uninstall", "--id", "yt-dlp.yt-dlp"] and not anytool.Shelf(plugin.tools).ours(), result
	assert "is not on this computer, and VisionClaw did not install it" in say("remove yt-dlp")
	# An install that did not come about is said with winget's own words, and nothing is written down.
	winget.fail = "The installer hash does not match; this cannot be overridden."
	result = say("install yt-dlp", "Yes, install it")
	assert "yt-dlp was not installed. winget said: The installer hash does not match" in result and not anytool.Shelf(plugin.tools).ours(), result
	winget.fail = ""
	# A tool plain code does not know: found by its name, said to be unchecked; several are chosen among; a program with windows is not taken for a tool.
	winget.found = "Name    Id                    Version\n-------------------------------------\nlazygit JesseDuffield.lazygit 0.68.0\n"
	winget.have["JesseDuffield.lazygit"] = YTDLP.replace("yt-dlp [yt-dlp.yt-dlp]", "lazygit [JesseDuffield.lazygit]")
	result = say("install lazygit", "Yes, install it")
	assert "have not checked this tool" in asked[0] and result.startswith("lazygit 2026.12.12 is installed."), (asked, result)
	assert cmdline.wish("run lazygit --version")["command"] == "lazygit --version", "a tool installed a moment ago is one of the command line's"
	assert say("remove lazygit", "yes") == "lazygit was removed from this computer."
	winget.found = "Name Id        Version\n----------------------\nZoom Zoom.Zoom 7.1\n"
	winget.have["Zoom.Zoom"] = "Found Zoom [Zoom.Zoom]\nVersion: 7.1\nPublisher: Zoom\nDescription: Meetings.\nInstaller:\n  Installer Type: msi\n  Installer Url: https://zoom.us/x.msi\n  Installer SHA256: " + SHA + "\n"
	result = say("install zoom")
	assert not asked and "installs only those" in result and "say: install the command line tool zoom" in result, result
	winget.found = "Name  Id       Version\n----------------------\nbat   sharkdp.bat 1.0\nbat   other.bat 2.0\n"
	winget.have["other.bat"] = YTDLP.replace("yt-dlp [yt-dlp.yt-dlp]", "bat [other.bat]")
	assert "You chose none" in say("install the command line tool bat", "None of these") and "winget has 2 tools called bat" in asked[0]
	result = say("install the command line tool bat", "other.bat", "No")
	assert result == anytool.SAID_NO and len(asked) == 2, result
	winget.found = ""
	assert "knows no tool called qqzz" in say("install the command line tool qqzz") and "winget said nothing about Pandoc" in say("install pandoc")
	os.remove(os.path.join(base, "local", "Microsoft", "WindowsApps", "winget.exe"))
	assert "winget, Windows' own package manager, is not on this computer" in say("install yt-dlp")


try:
	for part in (reading, questions, words, commands, fromWordsToAnswer):
		part()
		print(f"  {part.__name__}: OK")
finally:
	shutil.rmtree(base, ignore_errors=True)
print("OK")
