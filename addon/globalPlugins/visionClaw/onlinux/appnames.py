# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - programs by the names Linda knows them by, which is the name of a program's file, as NVDA's is on
# Windows ("soffice.bin", "caja"). VisionClaw's plain code has tables of such names: what a program is called when the user is
# told of it, which one the user means, and what kind of program it is. This is what those tables have besides on Linux; each
# takes it at its own place (claw/computer.py, profiles.py, codeplan.py, chatfront.py, chatsend.py, planning.py, scope.py, learn.py).
#
# No name is from memory: linux/tests/test_nix.py looks each of them up in the package that brings it (PACKAGES).
#
# No Linda dependencies.

from ..claw import host

WRITER = "soffice.bin"  # every document of LibreOffice; the window's title says which kind it is
# The Desktop of Sona Linux, a list of what is in the user's Desktop folder, and Sona Files, the same list for any other folder:
# one program (sona-tools/sona-desktop in github.com/sona-linux/Sona, read on 2027-01-01), so Linda has one name for both. The
# window's title says which it is; the name sona-files is taken too, should a later Linda tell them apart. Since the last days of 2026 Sona has Sona Files in the place of Caja, also in MATE there.
DESKTOP = "sona-desktop"
# What a window of Sona Files is called in a list of windows, where "the desktop" must not mean it (filesApp).
FILES = "sona-files"
_FILES_TITLE = " - Files"
SONA = (DESKTOP, FILES)
FILE_MANAGERS = (*SONA, "caja", "nautilus", "nemo", "thunar", "dolphin", "pcmanfm", "pcmanfm-qt")
EDITORS = ("pluma", "gedit", "gnome-text-editor", "mousepad", "kwrite", "kate")
TERMINALS = ("mate-terminal", "gnome-terminal-server", "kgx", "konsole", "xfce4-terminal", "xterm")
CALCULATORS = ("mate-calc", "gnome-calculator", "kcalc")
MONITORS = ("mate-system-monitor", "gnome-system-monitor")
SETTINGS = ("mate-control-center", "gnome-control-center", "systemsettings")
READERS = ("atril", "evince", "okular")
MAIL = ("evolution", "thunderbird", "geary", "claws-mail")
BROWSERS = ("chromium", "vivaldi-bin", "epiphany")

# {program: (its name, what people call it where its name does not say it, one of claw/scope.py's kinds)}
KNOWN = {
	WRITER: ("LibreOffice", "", "office suite"),
	DESKTOP: ("Sona Desktop and Files", "file manager", "file manager"), FILES: ("Sona Files", "file manager", "file manager"),
	"caja": ("Caja", "file manager", "file manager"), "nautilus": ("Files", "file manager", "file manager"), "nemo": ("Nemo", "file manager", "file manager"),
	"thunar": ("Thunar", "file manager", "file manager"), "dolphin": ("Dolphin", "file manager", "file manager"),
	"pcmanfm": ("PCManFM", "file manager", "file manager"), "pcmanfm-qt": ("PCManFM", "file manager", "file manager"),
	"engrampa": ("Engrampa", "archive manager", "file manager"),
	"pluma": ("Pluma", "text editor", "text editor"), "gedit": ("gedit", "text editor", "text editor"), "gnome-text-editor": ("Text Editor", "", "text editor"),
	"mousepad": ("Mousepad", "text editor", "text editor"), "kwrite": ("KWrite", "text editor", "text editor"), "kate": ("Kate", "text editor", "text editor"),
	"mate-terminal": ("MATE Terminal", "", "terminal"), "gnome-terminal-server": ("Terminal", "", "terminal"), "kgx": ("Console", "terminal", "terminal"),
	"konsole": ("Konsole", "terminal", "terminal"), "xfce4-terminal": ("Xfce Terminal", "", "terminal"), "xterm": ("XTerm", "terminal", "terminal"),
	"mate-calc": ("MATE Calculator", "", "system utility"), "gnome-calculator": ("Calculator", "", "system utility"), "kcalc": ("KCalc", "calculator", "system utility"),
	"mate-system-monitor": ("MATE System Monitor", "task manager", "system utility"), "gnome-system-monitor": ("System Monitor", "task manager", "system utility"),
	"mate-control-center": ("MATE Control Center", "settings", "system settings"), "gnome-control-center": ("Settings", "", "system settings"),
	"systemsettings": ("System Settings", "", "system settings"),
	"atril": ("Atril", "document viewer", "pdf reader"), "evince": ("Document Viewer", "", "pdf reader"), "okular": ("Okular", "document viewer", "pdf reader"),
	"evolution": ("Evolution", "", "email client"), "geary": ("Geary", "", "email client"), "claws-mail": ("Claws Mail", "", "email client"),
	"chromium": ("Chromium", "", "browser"), "vivaldi-bin": ("Vivaldi", "", "browser"), "epiphany": ("Web", "epiphany", "browser"),
	# nixpkgs calls Telegram Desktop's program Telegram, other systems telegram-desktop.
	"telegram": ("Telegram", "", "chat or messaging"), "telegram-desktop": ("Telegram", "", "chat or messaging"), "pidgin": ("Pidgin", "", "chat or messaging"),
	"mpv": ("mpv", "", "media player"), "celluloid": ("Celluloid", "", "media player"), "rhythmbox": ("Rhythmbox", "", "media player"), "audacious": ("Audacious", "", "media player"),
	"remmina": ("Remmina", "", "remote desktop"), "mate-panel": ("the panel", "", "windows shell"),
}
# What the user says, and the programs it may be. The one that is on this computer is meant; the first, which Sona Linux brings
# or offers, where none is found.
MEANT = {
	("word", "microsoft word", "ms word", "excel", "microsoft excel", "powerpoint", "power point", "libreoffice", "writer", "libreoffice writer", "calc", "libreoffice calc", "impress", "libreoffice impress"): (WRITER,),
	("file explorer", "windows explorer", "explorer", "file manager", "the file manager"): FILE_MANAGERS,
	("notepad", "text editor", "the text editor"): EDITORS,
	("command prompt", "the command prompt", "terminal", "windows terminal", "powershell"): TERMINALS,
	("calculator",): CALCULATORS, ("task manager", "system monitor"): MONITORS, ("settings", "control center", "control centre"): SETTINGS,
	("acrobat", "adobe reader", "document viewer", "pdf reader"): READERS, ("outlook",): MAIL,
	("vivaldi",): ("vivaldi-bin",), ("telegram",): ("telegram", "telegram-desktop"),
}
# Programs of these that no free package of nixpkgs has, and why.
ELSEWHERE = {
	DESKTOP: "Sona's own program, in sona-tools.nix of github.com/sona-linux/Sona.", FILES: "The same, as its windows are called here.",
	"vivaldi-bin": "Vivaldi's package is not free, so nixpkgs keeps no list of its files; the name is in nixpkgs' own file for it.",
	"telegram-desktop": "The name of Telegram Desktop's program outside nixpkgs.",
	"pidgin": "nixpkgs took Pidgin 2 out on 2026-10-24, with GTK 2; who has it from elsewhere has it under this name.",
}
# {package of nixpkgs: the programs of these that are in it}, for the test.
PACKAGES = {
	"libreoffice-unwrapped": (WRITER,), "caja": ("caja",), "nautilus": ("nautilus",), "nemo": ("nemo",), "thunar": ("thunar",), "kdePackages.dolphin": ("dolphin",), "pcmanfm": ("pcmanfm",),
	"pcmanfm-qt": ("pcmanfm-qt",), "engrampa": ("engrampa",), "pluma": ("pluma",), "gedit": ("gedit",), "gnome-text-editor": ("gnome-text-editor",), "mousepad": ("mousepad",),
	"kdePackages.kate": ("kate", "kwrite"), "mate-terminal": ("mate-terminal",), "gnome-terminal": ("gnome-terminal-server",), "gnome-console": ("kgx",), "kdePackages.konsole": ("konsole",),
	"xfce4-terminal": ("xfce4-terminal",), "xterm": ("xterm",), "mate-calc": ("mate-calc",), "gnome-calculator": ("gnome-calculator",), "kdePackages.kcalc": ("kcalc",),
	"mate-system-monitor": ("mate-system-monitor",), "gnome-system-monitor": ("gnome-system-monitor",), "mate-control-center": ("mate-control-center",),
	"gnome-control-center": ("gnome-control-center",), "kdePackages.systemsettings": ("systemsettings",), "atril": ("atril",), "evince": ("evince",), "kdePackages.okular": ("okular",),
	"evolution": ("evolution",), "geary": ("geary",), "claws-mail": ("claws-mail",), "chromium.browser": ("chromium",), "epiphany": ("epiphany",),
	"telegram-desktop.unwrapped": ("telegram",), "mpv-unwrapped": ("mpv",), "celluloid": ("celluloid",), "rhythmbox": ("rhythmbox",), "audacious": ("audacious",),
	"remmina": ("remmina",), "mate-panel": ("mate-panel",),
}
PROPER = {app: name for app, (name, _also, _kind) in KNOWN.items()}
KINDS = {app: kind for app, (_name, _also, kind) in KNOWN.items()}


def isFiles(app, title):
	"""Whether a window is one of Sona Files, and not Sona's Desktop, which is a window of the same program."""
	return app in SONA and str(title or "").endswith(_FILES_TITLE)


def filesApp(app, title):
	"""The program of a window in a list of windows: FILES for one of Sona Files, "" for another window of that program which is
	not the Desktop, such as Run, and else as it is."""
	return FILES if isFiles(app, title) else "" if app == DESKTOP and title != "Desktop" else app


def _here(programs):
	return next((name for name in programs if len(programs) > 1 and host.program(name)), programs[0])


def meant():
	"""{what the user says: the program}."""
	return {word: app for words, programs in MEANT.items() for app in (_here(programs),) for word in words}


def windowNames():
	"""{program: what people call it, in small letters}, for finding a window by it: claw/computer.py's APP_NAMES. A name with a
	dot or a hyphen in it stands there a second time as plain words, which is how a window's program is compared."""
	found = {app: " ".join(filter(None, (also, name.lower()))) for app, (name, also, _kind) in KNOWN.items() if app != DESKTOP}
	return found | {" ".join("".join(char if char.isalnum() else " " for char in app).split()): said for app, said in found.items()}
