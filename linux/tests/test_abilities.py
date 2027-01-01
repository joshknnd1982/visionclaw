# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""VisionClaw's abilities as they are on Linux (onlinux/abilities.py, looks.py, doings.py), what does the job of a tool there
(onlinux/alike.py) and the notes on the system's keys (onlinux/notes.py), without Linda:

  python3 linux/tests/test_abilities.py ADDON

Every ability is asked for in the user's words, as in VisionClaw, and its answer is read. What it reads is a made-up system: a
folder with the kernel's files, and the answers of the system's own programs in the form their manuals give.

With VISIONCLAW_TEST_SCHEMAS, a folder with the compiled description of Sona's settings, those are read and written too.
"""
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile

ADDON = os.path.abspath(sys.argv.pop(1))
PLUGIN = os.path.join(ADDON, "globalPlugins", "visionClaw")
BASE = os.path.realpath(tempfile.mkdtemp(prefix="vc-abilities-"))
for variable, place in (("HOME", "home"), ("XDG_DATA_HOME", "home/.local/share"), ("XDG_CONFIG_HOME", "home/.config"), ("XDG_CACHE_HOME", "cache")):
	os.environ[variable] = os.path.join(BASE, place)
	os.makedirs(os.environ[variable], exist_ok=True)
HOME = os.environ["HOME"]
os.environ.update(XDG_CURRENT_DESKTOP="Sona", XDG_DATA_DIRS=os.path.join(BASE, "share"), XDG_CONFIG_DIRS=os.path.join(BASE, "etc", "xdg"), LANG="en_GB.UTF-8", USER="ada")
for variable in ("LC_ALL", "LC_TIME"):
	os.environ.pop(variable, None)
SCHEMAS = os.environ.get("VISIONCLAW_TEST_SCHEMAS", "")
if SCHEMAS:
	os.environ.update(GSETTINGS_SCHEMA_DIR=SCHEMAS, GSETTINGS_BACKEND="keyfile")
package = types.ModuleType("visionClaw")
package.__path__ = [PLUGIN]
sys.modules["visionClaw"] = package
sys.modules.setdefault("logHandler", types.SimpleNamespace(log=None))
CLIPBOARD = {"text": "the old text"}


def _copy(text):
	CLIPBOARD["text"] = text


sys.modules["api"] = types.SimpleNamespace(getClipData=lambda: CLIPBOARD["text"], copyToClip=_copy, getForegroundObject=lambda: types.SimpleNamespace(processID=300))
from visionClaw.onlinux import sentences  # noqa: E402

sentences.install()  # as VisionClaw itself does, before anything else of it is loaded
from visionClaw.claw import changes, host, knowledge, lookup, pocket, psabilities, psalike, pscheck, shapes, toolpacks, verify  # noqa: E402
from visionClaw.onlinux import abilities, alike, desktopsettings, doings, facts, looks, notes, programs, x11  # noqa: E402

ROOT = os.path.join(BASE, "root")
STORE = "/nix/store/" + "a" * 32


class SaidNo(Exception):
	pass


SaidNo.__name__ = "UserSaidNo"


def write(path, text="x"):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8", newline="") as f:
		f.write(text)
	return path


def link(path, target):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	os.symlink(target, path)


def process(pid, name, path, parent=1, megabytes=10, state="S"):
	place = os.path.join(ROOT, "proc", str(pid))
	write(os.path.join(place, "stat"), f"{pid} ({name[:15]}) {state} {parent} 1 1 0 -1 4194304 0 0 0 0 5 5 0 0 20 0 1 0 6000 0 0 0")
	write(os.path.join(place, "statm"), f"100 {megabytes * 256} 1 1 0 1 0")
	if path:
		link(os.path.join(place, "exe"), path)


def makeSystem():
	def at(path, text):
		write(os.path.join(ROOT, path), text)
	at("proc/stat", "cpu 1 2 3\nbtime 1798700000\n")
	at("proc/meminfo", "MemTotal: 16000000 kB\nMemAvailable: 8000000 kB\n")
	at("proc/cpuinfo", "processor : 0\nmodel name : Made Up 9000\n")
	at("sys/devices/system/cpu/cpu0/topology/core_id", "0")
	at("sys/devices/system/cpu/cpu1/topology/core_id", "0")
	at("sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq", "4200000\n")
	at("sys/class/power_supply/BAT0/type", "Battery\n")
	at("sys/class/power_supply/BAT0/capacity", "63\n")
	at("sys/class/power_supply/BAT0/status", "Not charging\n")
	at("sys/class/dmi/id/bios_vendor", "Made Up Firmware\n")
	at("sys/class/dmi/id/bios_version", "1.20\n")
	at("sys/class/dmi/id/bios_date", "03/09/2025\n")
	at("sys/class/drm/card0/device/vendor", "0x8086\n")
	at("sys/class/drm/card0/device/uevent", "DRIVER=i915\n")
	at("sys/class/net/lo/operstate", "unknown\n")
	at("sys/class/net/wlan0/operstate", "up\n")
	at("sys/class/net/wlan0/device/uevent", "DRIVER=iwlwifi\n")
	os.makedirs(os.path.join(ROOT, "sys/class/net/wlan0/wireless"))
	at("etc/os-release", 'PRETTY_NAME="Sona Linux 26.05"\n')
	at("etc/passwd", "root:x:0:0:System administrator:/root:/bin/bash\nada:x:1000:100:Ada Example:/home/ada:/bin/bash\nnixbld1:x:30001:30000:x:/var/empty:/sbin/nologin\nkiosk:x:1001:100::/home/kiosk:/run/current-system/sw/bin/nologin\n")
	link(os.path.join(ROOT, "etc/localtime"), "/etc/zoneinfo/Europe/Berlin")
	for number, name in ((9, "sona-26.05.9"), (11, "sona-26.05.11"), (10, "sona-26.05.10")):
		link(os.path.join(ROOT, f"nix/var/nix/profiles/system-{number}-link"), f"{STORE}-nixos-system-{name}")
	process(300, ".pluma-wrapped", f"{STORE}-pluma-1.28.0/bin/.pluma-wrapped", megabytes=90)
	process(301, "brave", f"{STORE}-brave-1.85.2/opt/brave", megabytes=900)
	process(302, "brave", f"{STORE}-brave-1.85.2/opt/brave", 301, 300)
	process(303, "pipewire", f"{STORE}-pipewire-1.4/bin/pipewire")
	process(304, "gone", f"{STORE}-gone-1/bin/gone", state="Z")
	process(2, "kthreadd", "", 0, 0)
	head = "sl local_address rem_address st tx_queue rx_queue tr tm->when retrnsmt uid timeout inode\n"
	at("proc/net/tcp", head + "0: 0100007F:1F90 0100007F:C000 01 0:0 0:0 0 1000 0 111\n1: 0A00000A:C001 08080808:01BB 01 0:0 0:0 0 1000 0 222\n2: 0A00000A:C002 08080808:01BB 01 0:0 0:0 0 0 0 333\n")
	link(os.path.join(ROOT, "proc/301/fd/7"), "socket:[222]")
	link(os.path.join(ROOT, "proc/300/fd/7"), "socket:[111]")


def entry(name, command, place="home/.local/share/applications", more=""):
	return write(os.path.join(BASE, place, f"{name.lower().replace(' ', '-')}.desktop"), f"[Desktop Entry]\nType=Application\nName={name}\nExec={command} %U\n{more}")


UNITS = [{"unit": "cups.service", "load": "loaded", "active": "active", "sub": "running", "description": "CUPS Scheduler"}, {"unit": "sshd.service", "load": "loaded", "active": "inactive", "sub": "dead", "description": "SSH Daemon"},
	{"unit": "gone.service", "load": "not-found", "active": "inactive", "sub": "dead", "description": "gone.service"}, {"unit": "backup.service", "load": "loaded", "active": "failed", "sub": "failed", "description": "My backup"}]
ANSWERS = {
	"systemctl --system list-units": json.dumps(UNITS), "systemctl --user list-units": "[]",
	"systemctl --system list-unit-files": json.dumps([{"unit_file": "cups.service", "state": "enabled"}, {"unit_file": "sshd.service", "state": "disabled"}]), "systemctl --user list-unit-files": "[]",
	"systemctl --system list-timers": json.dumps([{"next": 1798790000000000, "unit": "nix-gc.timer", "activates": "nix-gc.service"}]), "systemctl --user list-timers": "[]",
	"crontab -l": "# mine\n30 7 * * 1 /home/ada/backup\n",
	"journalctl": "\n".join(json.dumps(one) for one in ({"MESSAGE": "the printer is on fire", "SYSLOG_IDENTIFIER": "cupsd", "__REALTIME_TIMESTAMP": "1798700000000000"}, {"MESSAGE": [104, 105], "_COMM": "kernel"})),
	"udevadm info": "E: MEMORY_DEVICE_0_SIZE=17179869184\nE: MEMORY_DEVICE_0_MANUFACTURER=Made Up Memory\nE: MEMORY_DEVICE_1_PRESENT=0\n",
	"lpstat -v": "device for Kitchen: ipp://192.0.2.7/ipp\ndevice for Old: usb://Old/One\n", "lpstat -p": "printer Kitchen is idle.\nprinter Old disabled since Monday -\n",
	"pactl list sinks": "Sink #1\n\tState: SUSPENDED\n\tName: alsa\n\tDescription: Built-in Speakers\n", "pactl list sources": "Source #1\n\tState: RUNNING\n\tDescription: Monitor of Built-in Speakers\nSource #2\n\tState: IDLE\n\tDescription: Headset Microphone\n",
	"powerprofilesctl list": "  performance:\n    PlatformDriver: x\n\n* balanced:\n    PlatformDriver: x\n\n  power-saver:\n    PlatformDriver: x\n",
	"flatpak list": "Made Up Music\t3.2\n", "timedatectl list-timezones": "Europe/Berlin\nEurope/London\nUTC\n", "ip -json": json.dumps([{"ifname": "lo", "addr_info": [{"local": "127.0.0.1"}]}, {"ifname": "wlan0", "addr_info": [{"local": "192.0.2.15"}]}]),
	"nix --extra-experimental-features": f"{STORE}-pluma-1.28.0\t1234 cache.nixos.org-1:{'A' * 86}==\n", "stat --format=%W": "1798600000\n", "locale -a": "C\nen_GB.utf8\nde_DE.utf8\n"}


class Made(unittest.TestCase):
	"""A test with the made-up system in the place of the real one."""
	real = {}

	@classmethod
	def setUpClass(cls):
		cls.real = {"ran": looks.ran, "ROOT": looks.ROOT, "program": host.program, "windows": x11.windows, "process": x11.process, "box": x11.screenBox, "drives": facts.drives, "start": programs.start, "trash": programs.trash}

	@classmethod
	def tearDownClass(cls):
		looks.ran, looks.ROOT, host.program = cls.real["ran"], cls.real["ROOT"], cls.real["program"]
		x11.windows, x11.process, x11.screenBox, facts.drives = cls.real["windows"], cls.real["process"], cls.real["box"], cls.real["drives"]
		programs.start, programs.trash = cls.real["start"], cls.real["trash"]

	def setUp(self):
		self.answers, self.here = dict(ANSWERS), {"journalctl", "pactl", "caja", "grep", "pluma", "brave", "python3"}
		self.calls, self.started, self.questions, self.no = [], [], [], False

		def ran(name, *arguments, seconds=20):
			line = " ".join((name, *arguments))
			self.calls.append(line)
			said = next((text for begins, text in self.answers.items() if line.startswith(begins)), None)
			return said if isinstance(said, tuple) or said is None else (0, said, "")
		looks.ran, looks.ROOT = ran, ROOT
		host.program = lambda name: f"/run/current-system/sw/bin/{name}" if name in self.here else ""
		x11.windows = lambda most=60: ([(1, "letter.txt - Pluma", False), (2, "News - Brave", False)], False)
		x11.process = {1: 300, 2: 301}.get
		x11.screenBox = lambda: (0, 0, 1920, 1080)
		facts.drives = lambda: [("/", "sona", 50 << 30, 200 << 30)]
		programs.start = lambda command, folder=None: self.started.append(command)
		programs._menu.clear()
		shutil.rmtree(os.path.join(HOME, "Trash"), ignore_errors=True)

		def trash(path):
			os.makedirs(os.path.join(HOME, "Trash"), exist_ok=True)
			os.rename(path, os.path.join(HOME, "Trash", os.path.basename(path)))
		programs.trash = trash
		self.desk = {
			("org.sona.desktop.interface", "color-scheme"): "prefer-light", ("org.sona.desktop.interface", "gtk-theme"): "Menta", ("org.sona.desktop.interface", "window-theme"): "Menta", ("org.sona.desktop.interface", "icon-theme"): "sona", ("org.sona.desktop.keyboard", "repeat"): True, ("org.sona.desktop.keyboard", "delay"): 500,
			("org.sona.desktop.keyboard", "rate"): 30, ("org.sona.desktop.mouse", "left-handed"): False, ("org.sona.desktop.mouse", "motion-acceleration"): -1.0, ("org.mate.caja.preferences", "show-hidden-files"): False}

		def read(group, key):
			if (group, key) not in self.desk:
				raise desktopsettings.NoSetting(f"The desktop has no setting {key} under {group}.")
			return self.desk[group, key]
		for name, fake in (("read", read), ("write", lambda group, key, value: self.desk.__setitem__((group, key), value)), ("has", lambda group, key: (group, key) in self.desk)):
			self.addCleanup(setattr, desktopsettings, name, getattr(desktopsettings, name))
			setattr(desktopsettings, name, fake)
		CLIPBOARD["text"] = "the old text"
		self.home = tempfile.mkdtemp(dir=HOME, prefix="u")
		self.own = {name: os.path.join(self.home, name.capitalize()) for name in ("desktop", "documents", "downloads", "music", "pictures", "videos")}
		for path in self.own.values():
			os.makedirs(path)
		self.data, self.linda = os.path.join(self.home, "vcdata"), os.path.join(self.home, "linda")
		self.changes = changes.ChangeLog(os.path.join(self.data, "changes.json"))
		self.plugin = types.SimpleNamespace(changes=self.changes, dataDir=self.data, addonDir=ADDON)
		self.abilities = psabilities.Abilities()
		self.choices = []
		self.tools = types.SimpleNamespace(resolve=lambda name: None, declined=lambda entry: False, suggestion=lambda name, facts=None: psalike.closest(name, facts, lambda one: (host.program(one), "It comes with the system.") if host.program(one) else None),
			hereText=lambda name, facts=None, cancel=None: toolpacks.Tools.hereText(self.tools, name, facts, cancel), aboutText=lambda name, facts=None: toolpacks.Tools.aboutText(self.tools, name, facts), cameFrom=lambda found: "It comes with the system.")

	def doc(self, name, text="x"):
		return write(os.path.join(self.own["documents"], name), text)

	def agree(self, question):
		self.questions.append(question)
		if self.no:
			raise SaidNo

	def places(self):
		judge = pscheck.Where(self.home, self.home, own=list(self.own.values()), work=os.path.join(self.data, "work"), data=self.data, addon=ADDON, nvda=[self.linda], env={}, system=())
		return psabilities.Places(self.own, judge)

	def run_(self, request, slug, lookOnly=False, wish=True, model=None, **here):
		"""The answer to the request, which has to be for this ability."""
		asked = host.asked(request)
		where = dict(psabilities.computerFacts(self.linda if os.path.isdir(self.linda) else "", self.data, ADDON), app="pluma", **here)
		wished = self.abilities.wish(asked, where)
		self.assertTrue(wished, f"no job for: {request}")
		doer = abilities.Doer(self.plugin, lambda function, *args: function(*args), self.agree, self.places)
		runner = psabilities.Runner(self.abilities, self.fail, self.places, here=lambda: where, ask=lambda question, choices: self.choices.append(question) or 0, tools=self.tools, linux=doer,
			llm=(lambda task: types.SimpleNamespace(json=lambda *_given, **_more: model)) if model else None)
		task = types.SimpleNamespace(request=asked, cancel=None)
		text, data, self.changed, self.made = runner.run(task, asked, lookOnly)
		self.assertEqual(data["ability"], slug, request)
		ability = self.abilities.get(slug)
		if wish:
			self.assertEqual(wished["job"], psabilities.LOOK if ability.looks and not psabilities.sinkOf(asked) else psabilities.DO, request)
		return text

	def undo(self, slug=""):
		"""Puts the newest change back, as "undo that" does."""
		change = self.changes.pending()[0]
		self.assertIn(changes.kindOf(change), (changes.ON_LINUX, "file:"))
		return doings.undo(self.plugin, change, self.agree, self.agree)


class Looks(Made):
	"""Each ability that only looks: nothing is asked, and nothing is changed."""

	def answers_(self, request, slug, *expected, **here):
		said = self.run_(request, slug, **here)
		for pattern in expected:
			self.assertRegex(said, pattern, request)
		self.assertNotRegex(said.replace("Windows Defender is a part of Windows, so it is not on this computer.", ""), r"PowerShell command|Windows|registry|Recycle|NVDA\b(?! Coach)", request)
		self.assertEqual((self.questions, list(self.changed), list(self.made)), ([], [], []), request)
		return said

	def test_theComputer(self):
		ps = "use PowerShell to tell me "
		said = self.answers_(ps + "about the battery", "battery-state", r"63 percent", "plugged in", "PowerShell is not a part of this computer")
		self.assertTrue(said.startswith("The battery") or "battery" in said.lower(), said)
		self.answers_("which BIOS is this", "bios-facts", "Made Up Firmware", r"1\.20", "2025-03-09")
		self.answers_(ps + "about the processor", "processor-facts", "Made Up 9000, 1 cores?, 2 logical processors, 4200 megahertz at most")
		self.answers_("which memory modules are there", "memory-modules", "16\\.0 gigabytes", "Made Up Memory", "1 more slot is empty")
		self.answers_("which graphics card do I have", "graphics-card", r"Intel graphics \(i915\)", "1920 by 1080")
		self.answers_(ps + "the free space on the drives", "drives-room", "/ sona: 50.0 gigabytes free of 200.0 gigabytes")
		self.answers_(ps + "when this computer was last started", "last-restart", "2026-1[12]-\\d\\d \\d\\d:\\d\\d")
		self.answers_(ps + "the linux version", "windows-version", "Sona Linux 26.05, with the Linux kernel")
		self.answers["udevadm info"] = ""
		self.answers_("which memory modules are there", "memory-modules", "could not", r"The memory in all is 15\.3 gigabytes")
		shutil.move(os.path.join(ROOT, "sys/class/power_supply/BAT0"), os.path.join(ROOT, "away"))
		self.addCleanup(shutil.move, os.path.join(ROOT, "away"), os.path.join(ROOT, "sys/class/power_supply/BAT0"))
		self.answers_(ps + "about the battery", "battery-state", "no battery")

	def test_programsThatRun(self):
		said = self.answers_("which programs are using the most memory", "busiest-programs", "brave", "pluma", "900.0 megabytes")
		self.assertLess(said.index("brave"), said.index("pluma"))
		self.assertNotIn("gone", said)
		self.answers_("tell me facts about the program pluma", "program-facts", "pluma, number 300", "letter.txt", "1798|2026")
		self.answers_("with PowerShell, is brave still running", "program-running", "brave")
		self.answers_("with PowerShell, is abiword still running", "program-running", "(?i)no .*abiword|not running")
		said = self.answers_("which running programs have a window", "programs-with-windows", "letter.txt - Pluma", "News - Brave")
		self.assertNotIn("pipewire", said)
		self.answers_("which programs are using the network right now", "network-connections", "brave", "1 more connection belongs")
		self.answers_("what file is this program running from", "this-program-facts", r"pluma-1\.28\.0/bin", "package it came in is pluma, version 1.28.0")
		self.answers_("how much memory is this program using", "this-program-memory", "90.0 megabytes")
		self.answers_("is this program signed", "this-program-signature", "pluma, version 1.28.0", "signed by cache.nixos.org-1")
		self.answers["nix --extra"] = f"{STORE}-pluma-1.28.0\n"
		self.answers.pop("nix --extra-experimental-features")
		self.answers_("is this program signed", "this-program-signature", "has no signature: it was made on this computer")
		os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"], "pluma"), exist_ok=True)
		self.answers_("where does this program keep its settings", "this-program-settings-folders", "pluma, last changed")

	def test_servicesAndWhatStarts(self):
		said = self.answers_("which services are running", "services-list", "CUPS Scheduler")
		self.assertNotIn("SSH", said)
		said = self.answers_("which services are stopped", "services-list", "SSH Daemon", "My backup")
		self.assertNotIn("CUPS", said)
		self.answers_("is the cups service running", "service-state", "CUPS Scheduler.*running")
		said = self.answers_("read the errors in the journal", "event-log-errors", "cupsd: the printer is on fire", "kernel: hi")
		self.assertIn("--priority=3", next(line for line in self.calls if line.startswith("journalctl")))
		self.answers_("which scheduled tasks are there", "scheduled-tasks", "nix-gc, one of the system's timers, next on 20\\d\\d-", "30 7 \\* \\* 1 /home/ada/backup, one of your crontab")
		entry("Backup Reminder", "remind", "home/.config/autostart")
		entry("Turned Off", "off", "home/.config/autostart", "Hidden=true\n")
		said = self.answers_("which programs start by themselves when I sign in", "startup-programs", "Backup Reminder")
		self.assertNotIn("Turned Off", said)
		self.answers_("is there a virus scanner", "security-status", "ClamAV, the usual virus scanner for Linux, is not here")
		self.here.add("clamscan")
		self.answers_("is there a virus scanner", "security-status", "ClamAV, a virus scanner for Linux, is here")
		self.answers["systemctl --system list-units"] = (1, "", "Failed to connect to bus.")
		self.answers["systemctl --user list-units"] = (1, "", "Failed to connect to bus.")
		with self.assertRaisesRegex(psabilities.AbilityError, "systemctl did not answer. It said: Failed to connect to bus."):
			self.run_("which services are running", "services-list")

	def test_whatIsInstalled(self):
		entry("Pluma", f"{STORE}-pluma-1.28.0/bin/pluma")
		self.answers_("which programs are installed", "installed-programs", "Pluma, version 1.28.0", "Made Up Music, version 3.2")
		said = self.answers_("list the installed programs with music", "installed-programs", "Made Up Music")
		self.assertNotIn("Pluma", said)
		self.answers_("use PowerShell to list the programs in the main menu", "start-menu-programs", "Pluma")
		said = self.answers_("which updates are installed", "installed-updates", "System version 11, sona-26.05.11, made ")
		self.assertLess(said.index("version 11"), said.index("version 9"))

	def test_networkSoundPrintersPower(self):
		self.answers_("which network adapters are there", "network-adapters", "wlan0", "a Wi-Fi card with the driver iwlwifi", "connected")
		said = self.answers_("use PowerShell to tell me my ip address", "ip-addresses", "192.0.2.15")
		self.assertNotIn("127.0.0.1", said)
		said = self.answers_("which sound devices are there", "sound-devices", "Built-in Speakers, plays sound, asleep until it is used", "Headset Microphone, records sound, not in use")
		self.assertNotIn("Monitor", said)
		self.answers_("which printers are set up", "printers-list", "Kitchen", "Old")
		self.answers["lpstat -v"] = (1, "", "lpstat: No destinations added.")
		self.answers_("which printers are set up", "printers-list", "(?i)no printer")
		self.answers_("which power mode is in use", "power-plan", "The power mode is balanced.")
		self.answers_("which power modes are there", "power-plans-list", "performance, the fastest", "balanced, in use now", "power saver")

	def test_theDesktop(self):
		self.answers_("is the desktop in dark mode or light mode", "colour-mode", "The look is light. It is called Menta.")
		self.answers_("are hidden files shown in the file manager", "hidden-files-shown", "are not shown in the file manager", "Control\\+H")
		self.answers_("are file extensions shown in the file manager", "file-extensions-shown", "shows every file's name whole")
		self.answers_("how fast do keys repeat", "keyboard-repeat", "repeats 30 times a second, after a wait of 500 milliseconds")
		self.answers_("how is my mouse set up", "mouse-settings", "the usual way round", "speed is the usual one")
		self.answers_("which regional format is used", "language-region", "en_GB.UTF-8")
		self.answers_("which time zone is this computer in", "time-zone", "Europe/Berlin")
		self.answers_("which time zones have London", "time-zones-list", "Europe/London")
		self.answers_("what does the XDG_CURRENT_DESKTOP environment variable say", "environment-variable", "Sona")
		self.addCleanup(os.environ.__setitem__, "PATH", os.environ["PATH"])
		os.environ["PATH"] = os.pathsep.join(("/run/wrappers/bin", "/run/current-system/sw/bin"))
		self.answers_("which folders are on my path", "path-folders", "/run/wrappers/bin\n/run/current-system/sw/bin")
		said = self.answers_("which user accounts are on this computer", "user-accounts", "ada, Ada Example, can sign in: yes", "kiosk, can sign in: no")
		self.assertNotIn("nixbld", said)

	def test_lindaAndVisionClaw(self):
		write(os.path.join(self.linda, "nvda.ini"), "[general]\n\tx = 1\n[speech]\n\t[[espeak]]\n")
		write(os.path.join(self.linda, "profiles", "pluma.ini"))
		write(os.path.join(self.linda, "addons", "garden", "manifest.ini"), 'name = garden\nversion = "1.2"\n')
		write(os.path.join(self.linda, "addons", "garden", "globalPlugins", "garden.py"), "import ui\nui.message('roses')\n")
		for at in range(3):
			write(os.path.join(self.data, "logs", f"{at}.log"), "x" * 10)
		self.answers_("which sections does Linda's settings file have", "nvda-config-sections", r"\[general\]", r"\[\[espeak\]\]")
		self.answers_("which configuration profile files are there", "nvda-profiles-list", "pluma.ini")
		self.answers_("list my add-on folders with their versions", "nvda-addon-folders", "garden, version 1.2|garden.*1\\.2")
		self.answers_("list the files of the add-on garden", "nvda-addon-files", "garden.py", "manifest.ini")
		self.answers_("search the code of my installed add-ons for the text roses", "nvda-addon-code-search", "garden.py, line 2")
		self.answers_("how big are your log files", "visionclaw-log-files", "0.log", "10 bytes")
		self.answers_("what takes the most room in your data folder", "visionclaw-data-size", "logs")
		self.answers_("how much room does VisionClaw take up", "visionclaw-files-facts", r"\d+ files")
		process(os.getpid(), "linda", f"{STORE}-python3-3.13/bin/python3.13")
		self.addCleanup(shutil.rmtree, os.path.join(ROOT, "proc", str(os.getpid())))
		self.answers_("what does the system know about Linda itself", "nvda-program-facts", "Linda is running", "python3.13")

	def test_files(self):
		"""VisionClaw's own pocket tools, as on Windows."""
		notes_ = self.doc("notes.txt", "pear\napple\napple\nbudget of May\n")
		self.doc("other.txt", "pear\nplum\n")
		self.doc("table.csv", "name,town\nAda,London\nBob,Bath\n")
		self.doc("facts.json", '{"colour": "red"}')
		self.doc("good.py", "import os\n")
		self.doc(os.path.join("deep", "copy of notes.txt"), "pear\napple\napple\nbudget of May\n")
		self.doc(os.path.join("deep", "large.bin"), "y" * 5000)
		self.answers_("how many lines does notes.txt have", "count-lines", "4 lines, 6 words")
		self.answers_("read the first 2 lines of notes.txt", "first-lines", "pear\napple")
		self.answers_("read the last line of notes.txt", "last-lines", "budget of May")
		self.answers_("sort the lines of notes.txt", "sorted-lines", "apple\nbudget of May\npear")
		self.answers_("how often does each line of notes.txt come, count each line", "line-counts", "apple: 2")
		self.answers_("what is the difference between notes.txt and other.txt", "compare-files", "only in the second file: plum")
		self.answers_("what is the sha256 checksum of notes.txt", "file-checksum", "SHA256 checksum of notes.txt is [0-9A-Fa-f]{64}")
		self.answers_("how big is the file notes.txt", "file-facts", f"notes.txt is {os.path.getsize(notes_)} bytes", "It was made on " + time.strftime("%Y-%m-%d %H:%M", time.localtime(1798600000)))
		self.answers["stat --format=%W"] = "0\n"
		self.answers_("how big is the file notes.txt", "file-facts", "It was made on not given")
		self.answers_("which lines mention budget in notes.txt", "search-in-file", "Line 4: budget of May")
		self.answers_("which files in my documents folder mention budget", "search-text", "notes.txt, line 4")
		self.answers_("read the column town of table.csv", "csv-column", "London", "Bath")
		self.answers_("read the first rows of table.csv", "csv-rows", "Ada")
		self.answers_("what is the value of colour in facts.json", "json-value", "red", model={"key": "colour"})
		self.answers_("check the syntax of good.py", "python-syntax-check", "(?i)no syntax error|can be read")
		self.answers_("which are the largest files in my documents folder", "largest-files", "large.bin, 4.9 kilobytes, in .*deep")
		self.answers_("how much room does my documents folder take up", "folder-size", "holds 7 files")
		self.answers_("find duplicate files in my documents folder", "duplicate-files", "copy of notes.txt")
		self.answers_("break down my documents folder by file type", "files-by-type", r"\.txt: 3")
		self.answers_("which files changed since yesterday in my documents folder", "changed-since", "notes.txt")
		ps = "use PowerShell to "
		self.answers_(ps + "count the files in my documents folder", "count-files", "There are 7 such files", "VisionClaw did this by itself")
		self.answers_(ps + "list files ending in .py in my documents folder", "files-by-name", "good.py")
		self.answers_(ps + "find the newest files in my documents folder", "newest-files", "notes.txt")
		self.answers_(ps + "list what is in my documents folder", "list-folder", "deep, a folder")

	def test_linksOfAChain(self):
		for name, size in (("a.txt", 30), ("b.txt", 20), ("c.log", 10)):
			self.doc(name, "z" * size)
		said = self.answers_("which are the largest files in my documents folder, only the ones whose name has txt, and count them", "largest-files", "That makes 2", model={"text": "txt"})
		said = self.answers_("which are the largest files in my documents folder, sorted by size", "largest-files", "c.log")
		self.assertLess(said.index("c.log"), said.index("a.txt"))
		self.assertEqual({slug for slug in ("first-few", "only-matching", "sort-them", "count-them")} - {ability.slug for ability in self.abilities.stages()}, set())

	def test_tools(self):
		self.doc("notes.txt", "pear\napple\n")
		self.answers_("what is the closest thing to the grep tool", "closest-tool", "grep is on this computer, at /run/current-system/sw/bin/grep")
		self.here.discard("grep")
		said = self.answers_("what is the closest thing to the grep tool", "closest-tool", "grep is not on this computer", "VisionClaw's own tool finds the lines")
		self.assertNotIn("findstr", said)
		self.answers_("what does the tac tool do", "tool-about", "tac ", "It is not on this computer")
		self.assertEqual(toolpacks.wish("is jq on this computer")["tool"], "jq")
		self.answers_("with PowerShell: is jq on my computer", "command-here", "jq is not on this computer", "python3 has a part called json.tool", wish=False)
		with self.assertRaisesRegex(psabilities.AbilityError, "wc is not on this computer.*VisionClaw's own tool counts"):
			self.run_("run the wc tool on notes.txt", "tool-on-file")
		given = []
		self.tools.resolve = lambda name: toolpacks.Found(f"/run/current-system/sw/bin/{name}", "windows")
		flow = types.SimpleNamespace(attemptTool=lambda task, path, args, asked, what, tool="", always=False, quiet=(): given.append((path, args, what, always)) or types.SimpleNamespace(
			ran=True, text="", data={}, kind="ran", category="", done=types.SimpleNamespace(out="2 notes.txt\n", ended="", worked=True)))
		self.fail = lambda: flow
		self.assertIn("wc wrote:\n2 notes.txt", self.run_("run the wc tool on notes.txt", "tool-on-file"))
		self.assertEqual((given[0][0], given[0][3]), ("/run/current-system/sw/bin/wc", False))
		self.assertEqual(given[0][1], [os.path.join(self.own["documents"], "notes.txt")])

	def test_whereAProgramOfTheSystemIs(self):
		tools = toolpacks.Tools(os.path.join(self.data, "tools"))
		self.assertEqual(tools.resolve("grep").how, "windows")
		self.assertIn("It comes with the system.", tools.cameFrom(tools.resolve("grep")))
		tools.forget()
		host.program = lambda name: f"{HOME}/.nix-profile/bin/{name}"
		self.assertEqual(tools.resolve("grep").how, "path")
		self.assertIn("It is not a part of the system", tools.cameFrom(tools.resolve("grep")))

	def test_onlyOnWindows(self):
		for slug, request in {"hide-file-extensions": "hide file extensions in the file manager", "show-file-extensions": "turn on file extensions in the file manager", "registry-value": "use PowerShell to read the registry value Version",
				"taskbar-alignment": "is the taskbar aligned left or in the centre", "modules-list": "which PowerShell modules are there, with PowerShell", "script-policy": "what is the execution policy",
				"powershell-version": "which version of PowerShell do I have", "alias-of": "use PowerShell to say what the alias gci is short for", "command-facts": "what does Get-ChildItem do", "commands-for": "which PowerShell commands are there for printers, with PowerShell"}.items():
			with self.assertRaises(psabilities.AbilityError, msg=slug) as raised:
				self.run_(request, slug)
			said = str(raised.exception)
			self.assertTrue(said.startswith("VisionClaw does not do this on Linux: ") and said.endswith("."), said)
			self.assertIn(abilities.ONLY_WINDOWS[slug][1], said)
		self.assertEqual(self.questions, [])

	def test_theClipboardIsAskedAbout(self):
		self.assertIn("the old text", self.run_("use PowerShell to read the text on the clipboard", "clipboard-text"))
		self.assertIn("It may be private", self.questions[0])
		self.no = True
		with self.assertRaises(SaidNo):
			self.run_("use PowerShell to read the text on the clipboard", "clipboard-text")

	def test_eachIsTried(self):
		"""Every ability has a test here: a new one of the project's own shows up as missing."""
		with open(os.path.abspath(__file__), encoding="utf-8") as f:
			text = re.sub(r"(?s)	def test_eachIsTried.*?\n\n", "", f.read())
		loaded = self.abilities
		self.assertEqual(loaded.problems, {})
		self.assertEqual([slug for slug in loaded.byName if f'"{slug}"' not in text], [])
		self.assertEqual(sorted((set(abilities.TEXTS) | set(abilities.ONLY_WINDOWS) | set(looks.LOOKS) | set(doings.DOINGS) | set(doings.SINKS)) - set(loaded.byName)), [])

	def test_whatIsSaidOfThem(self):
		for slug, ability in self.abilities.byName.items():
			if ability.linux == "windows":
				continue
			self.assertEqual(psabilities.check(ability), [], slug)
			said = " ".join([ability.name, ability.description, ability.one, ability.each, ability.none, ability.lead, ability.about] + [param.about for param in ability.params.values()])
			self.assertNotRegex(said, r"PowerShell|Windows|registry|Microsoft|\.exe|NVDA(?! Coach)|Recycle|Explorer", slug)
		said = self.abilities.infoText()
		self.assertIn("Pack a folder into a zip file", said)
		self.assertNotRegex(said, "PowerShell|Windows")

	def test_anAbilityOfTheUser(self):
		folder = os.path.join(self.home, "abilities")
		write(os.path.join(folder, "mine", "ABILITY.md"), "---\nname: Mine\ndescription: Counts.\ntype: files\nwhen: count my things\npowershell: Get-Date\n---\n")
		loaded = psabilities.Abilities([(folder, psabilities.YOURS)])
		self.assertEqual((loaded.all(), loaded.problems), ([], {"mine": ["It is done with PowerShell, which is only there on Windows."]}))


class Doings(Made):
	"""Each ability that changes something: it asks first, a no changes nothing, and what can be put back is."""

	def does(self, request, slug, asks, says, undone="", no=True):
		if no:
			self.no = True
			before = self.state()
			with self.assertRaises(SaidNo, msg=request):
				self.run_(request, slug)
			self.assertEqual(self.state(), before, request)
			self.no = False
		self.questions.clear()
		before = len(self.changes.pending())
		said = self.run_(request, slug)
		self.assertEqual(len(self.questions), 1, request)
		self.assertRegex(self.questions[0], asks)
		self.assertRegex(said, says)
		self.assertTrue(self.changed, request)
		if undone:
			self.assertIn("undo that", said)
			self.assertRegex(self.undo(), undone)
			self.assertEqual(len(self.questions), 2, request)
			self.assertEqual(len(self.changes.pending()), before)
		return said

	def state(self):
		found = {path: open(path, "rb").read() for path in glob.glob(os.path.join(self.home, "**"), recursive=True) if os.path.isfile(path) and not path.startswith(self.data)}
		return found, sorted(glob.glob(os.path.join(self.home, "**"), recursive=True)), dict(self.desk), dict(CLIPBOARD), list(self.started), self.changes.pending()

	def test_theDesktop(self):
		self.does("turn on dark mode", "dark-mode-on", "Change the look of windows, menus and programs from light, with the look Menta to dark", "is now dark", "is light, with the look Menta again")
		self.assertEqual(self.desk["org.sona.desktop.interface", "color-scheme"], "prefer-light")
		self.desk["org.sona.desktop.interface", "color-scheme"] = "prefer-dark"
		os.makedirs(os.path.join(HOME, ".themes", "Menta"), exist_ok=True)
		self.does("turn on light mode", "light-mode-on", "to light", "is now light")
		self.assertEqual(self.desk["org.sona.desktop.interface", "icon-theme"], "menta")
		self.assertIn("already, so nothing was changed", self.run_("turn on light mode", "light-mode-on"))
		self.does("show hidden files in the file manager", "show-hidden-files", "from off to on", "is now on", "is off again")
		# Sona Files, which Sona has in the place of Caja, keeps no such setting: its key is said, and nothing of Caja's is changed.
		self.here.add("sona-files")
		before = dict(self.desk)
		for request, slug in (("show hidden files in the file manager", "show-hidden-files"), ("are hidden files shown in the file manager", "hidden-files-shown")):
			with self.assertRaisesRegex(desktopsettings.NoSetting, r"Sona Files.*Control\+H"):
				desktopsettings.hidden()
			self.assertRegex(self.run_(request, slug), r"Sona Files.*Control\+H")
		self.assertEqual(self.desk, before)
		self.here.discard("sona-files")
		self.does("set the keyboard repeat delay to 300", "keyboard-repeat-delay", "from 500 milliseconds to 300 milliseconds", "is now 300 milliseconds", "is 500 milliseconds again")
		self.does("set the keyboard repeat rate to 20", "keyboard-repeat-speed", "from 30 times a second to 20 times a second", "20 times a second", "30 times a second again")
		self.does("set the mouse pointer speed to 7", "mouse-pointer-speed", "from the usual one to 7", "is now 7", "the usual one again")
		self.does("swap the mouse buttons", "swap-mouse-buttons", "from the usual way round to swapped", "is now swapped")
		self.assertTrue(self.desk["org.sona.desktop.mouse", "left-handed"])
		self.does("put the mouse buttons back the usual way, mouse buttons the normal way", "unswap-mouse-buttons", "to the usual way round", "is now the usual way round", "is swapped")
		del self.desk["org.sona.desktop.keyboard", "delay"]
		with self.assertRaisesRegex(psabilities.AbilityError, "has no setting delay.*Nothing was changed"):
			self.run_("set the keyboard repeat delay to 300", "keyboard-repeat-delay")

	def test_files(self):
		letters = os.path.join(self.own["documents"], "Letters")
		for name in ("one.txt", ".hidden", os.path.join("deep", "two.txt")):
			write(os.path.join(letters, name), name)
		os.makedirs(os.path.join(letters, "empty"))
		os.makedirs(os.path.join(letters, "onlyfolders", "inner"))
		link(os.path.join(letters, "away"), HOME)
		archive = os.path.join(self.own["documents"], "letters.zip")
		said = self.does("zip up my Letters folder into letters.zip", "zip-files", re.escape(f"Pack the folder {letters} into the new zip file {archive}? The folder stays as it is."), "Packed 3 files into letters.zip.*1 link was left out")
		with zipfile.ZipFile(archive) as packed:
			self.assertEqual(sorted(packed.namelist()), ["Letters/.hidden", "Letters/deep/two.txt", "Letters/empty/", "Letters/one.txt", "Letters/onlyfolders/inner/"], said)
		with self.assertRaisesRegex(psabilities.AbilityError, "is there already, and VisionClaw never writes over something"):
			self.run_("zip up my Letters folder into letters.zip", "zip-files")
		self.assertRegex(self.undo(), "Moved the zip file letters.zip to the trash")
		self.assertTrue(os.path.exists(os.path.join(HOME, "Trash", "letters.zip")))
		ps = "use PowerShell to "
		self.does(ps + "make a text file called hello.txt that says good morning", "make-text-file", "hello.txt with this in it: good morning", "Made the text file hello.txt in", "to the trash")
		self.does(ps + "make a folder called Recipes", "make-folder", "Make the folder .*Recipes", "Made the folder Recipes in", "to the trash")
		notes_ = self.doc("notes.txt", "pear")
		self.does(ps + "copy the file notes.txt to copy.txt", "copy-file", "Copy .*notes.txt to .*copy.txt", "copy.txt", "to the trash")
		self.does(ps + "add the line plum to the end of notes.txt", "append-line", "Add this line to the end of .*notes.txt: plum", "at the end of notes.txt now", "as it was before")
		with open(notes_) as f:
			self.assertEqual(f.read(), "pear")
		said = self.does(ps + "rename notes.txt to list.txt", "rename-file", "Rename .*notes.txt to list.txt", "notes.txt is now called list.txt")
		self.assertEqual((os.path.exists(notes_), self.changes.pending()[0]["setting"]), (False, "file:rename"), said)

	def test_whatIsMadeIsLeftOnceItWasChanged(self):
		self.does("use PowerShell to make a text file called hello.txt that says good morning", "make-text-file", "hello", "Made")
		path = os.path.join(self.own["documents"], "hello.txt")
		with open(path, "a") as f:
			f.write("and more")
		self.assertIn("was changed after VisionClaw made it, so it was left", self.undo())
		self.assertTrue(os.path.exists(path))

	def test_notOutsideTheUsersFolders(self):
		for where in (os.path.join(HOME, ".bashrc"), "/etc/hosts", os.path.join(HOME, ".config", "autostart", "x.desktop")):
			with self.assertRaisesRegex(pocket.PocketError, "not in one of your own folders"):
				doings.makeText(abilities.Job(self.plugin, None, None, self.agree, "", self.places), "x", where)
			with self.assertRaisesRegex(pocket.PocketError, "not in one of your own folders"):
				doings.appendLine(abilities.Job(self.plugin, None, None, self.agree, "", self.places), "x", where)
		places = self.places()
		for name in (".ssh", ".gnupg", ".mozilla", "keyrings", "autostart"):
			self.assertFalse(places.mine(os.path.join(self.own["documents"], name, "x")), name)
		self.assertTrue(places.mine(os.path.join(self.own["documents"], "x")))
		link(os.path.join(self.own["documents"], "out"), "/etc")
		self.assertFalse(places.mine(os.path.join(self.own["documents"], "out", "hosts")))
		self.assertEqual(self.questions, [])

	def test_theClipboardAndWhatWasFound(self):
		self.does("use PowerShell to put hello there on the clipboard", "text-to-clipboard", "in place of what is there: hello there", "on the clipboard now")
		self.assertEqual(CLIPBOARD["text"], "hello there")
		self.doc("a.txt", "z" * 30)
		said = self.does("find the largest files in my documents folder and save the list as sizes.csv", "largest-files", "Write what was found into the new file .*sizes.csv", "written there as a table of text")
		with open(os.path.join(self.own["documents"], "sizes.csv")) as f:
			self.assertRegex(f.read(), r'^"FullName","Length"\n".*a\.txt","30"\n$', said)
		self.assertIn("save-as-file", self.abilities.byName)
		self.does("find the largest files in my documents folder and copy the list to the clipboard", "largest-files", "Put what was found on the clipboard", "on the clipboard now")
		self.assertIn("a.txt", CLIPBOARD["text"])
		self.assertIn("list-to-clipboard", self.abilities.byName)

	def test_onlyLookingChangesNothing(self):
		"""What the request calls a look is never turned into a change."""
		ability = self.abilities.get("dark-mode-on")
		doer = abilities.Doer(self.plugin, lambda function: function(), self.fail, self.places)
		runner = psabilities.Runner(self.abilities, self.fail, self.places, linux=doer)
		before = dict(self.desk)
		text = runner.do(types.SimpleNamespace(cancel=None), [psabilities.Link(ability, {})], "turn on dark mode", lookOnly=True)[0]
		self.assertIn("changes something, so it was not done", text)
		self.assertEqual(self.desk, before)

	def test_programs(self):
		entry("Pluma", "pluma")
		entry("Terminal", "mate-terminal")
		self.here.add("mate-terminal")
		path = self.doc("notes.txt")
		self.does("open notes.txt with pluma", "open-file-with", re.escape(f"Open {path} with pluma, the program at"), "pluma was started with notes.txt")
		self.assertEqual(self.started, [["/run/current-system/sw/bin/pluma", path]])
		self.does("start pluma with the option --new-window", "start-with-arguments", "hand it this, word for word: --new-window", "pluma was started with --new-window")
		self.assertEqual(self.started[-1], ["/run/current-system/sw/bin/pluma", "--new-window"])
		started = len(self.started)
		for request, why in (("start python3 with the option -c", "can run or change anything it is told to"), ("start mate-terminal with the option -e", "can run or change anything"), ("start grep with the option -r", "opens no window of its own")):
			with self.assertRaisesRegex(psabilities.AbilityError, why):
				self.run_(request, "start-with-arguments")
		with self.assertRaisesRegex(psabilities.AbilityError, "could not find a program file called nosuch"):
			self.run_("start nosuch with the option -r", "start-with-arguments")
		self.assertEqual(len(self.started), started)

	def test_whatIsNeverEnded(self):
		for pid, name in ((401, "linda"), (402, "speech-dispatcher"), (403, "marco"), (404, "Xorg"), (405, "systemd")):
			process(pid, name, f"{STORE}-x-1/bin/{name}")
			self.addCleanup(shutil.rmtree, os.path.join(ROOT, "proc", str(pid)))
		process(os.getpid(), "python3.13", f"{STORE}-python3-3.13/bin/python3.13", 406)
		process(406, "session", f"{STORE}-x-1/bin/session")
		self.addCleanup(shutil.rmtree, os.path.join(ROOT, "proc", "406"))
		self.addCleanup(shutil.rmtree, os.path.join(ROOT, "proc", str(os.getpid())))
		killed = []
		self.addCleanup(setattr, os, "kill", os.kill)
		os.kill = lambda pid, how: killed.append(pid)
		for name in ("linda", "pipewire", "speech-dispatcher", "marco", "xorg", "systemd", "session", "python3.13"):
			with self.assertRaisesRegex(psabilities.AbilityError, "VisionClaw does not end .*Nothing was changed"):
				self.run_(f"force close {name}", "end-program")
		self.assertIn("No program called abiword is running", self.run_("force close abiword", "end-program"))
		self.assertEqual((killed, self.questions), ([], []))
		self.no = True
		with self.assertRaises(SaidNo):
			self.run_("force close pluma", "end-program")
		self.assertIn("Its windows: letter.txt - Pluma. What was not saved in it is lost, and this cannot be undone.", self.questions[0])
		self.assertEqual(killed, [])

	@unittest.skipUnless(os.path.isdir("/proc/self"), "the real kernel's files")
	def test_aProgramIsEnded(self):
		looks.ROOT = "/"
		x11.windows = lambda most=60: ([], False)
		for stubborn in (False, True):
			name = f"vcgarden{int(stubborn)}"
			path = os.path.join(self.home, name)
			shutil.copy(os.path.realpath(shutil.which("bash")), path)
			one = subprocess.Popen([path, "-c", ("trap '' TERM; " if stubborn else "") + "echo ready; sleep 30 > /dev/null & wait"], stdout=subprocess.PIPE)
			self.assertEqual(one.stdout.readline(), b"ready\n")
			self.questions.clear()
			said = self.run_(f"force close {name}", "end-program")
			self.assertIn(f"{name} is ended", said)
			self.assertEqual(one.wait(10), -(signal.SIGKILL if stubborn else signal.SIGTERM))
			one.stdout.close()
			self.assertIn(f"End {name} at once?", self.questions[0])

	def test_clockAndFormats(self):
		said = self.run_("set my time zone to Berlin", "set-time-zone")
		self.assertIn("The time zone is Europe/Berlin already", said)
		self.answers["timedatectl set-timezone"] = (1, "", "Failed to set time zone: Access denied")
		self.here.add("sona-manager")
		with self.assertRaisesRegex(psabilities.AbilityError, "was not changed; the system said: Failed to set time zone: Access denied. On Sona .*Sona Manager, Date and Time, choose Time zone"):
			self.run_("set my time zone to London", "set-time-zone")
		self.assertIn("timedatectl set-timezone Europe/London", self.calls)
		self.assertIn("from Europe/Berlin to Europe/London? The system may ask for your password.", self.questions[-1])
		with self.assertRaisesRegex(psabilities.AbilityError, "was not changed"):
			self.run_("set my time zone to Europe/London", "set-time-zone")
		self.assertEqual(len(self.questions), 2)
		with self.assertRaisesRegex(psabilities.AbilityError, "There is no time zone called Atlantis"):
			self.run_("set my time zone to Atlantis", "set-time-zone")
		self.answers["localectl set-locale"] = ""
		self.does("set the regional format to de-DE", "set-region-format", "those of de_DE.UTF-8", "is now set to de_DE.UTF-8")
		self.assertIn("LC_TIME=de_DE.UTF-8", self.calls[-1])
		with self.assertRaisesRegex(psabilities.AbilityError, "The formats of fr-FR are not installed"):
			self.run_("set the regional format to fr-FR", "set-region-format")


class Window(Made):
	def test_controlsFromOutside(self):
		"""What window-controls-outside gives to the helper, and how its answer is said."""
		from visionClaw.claw import native
		asked = []
		node = {"localized": "push button", "name": "Save", "id": "save"}
		look = types.SimpleNamespace(problem="", of=lambda kind: [node] if kind == "node" else [])
		helpers = types.SimpleNamespace(locate=lambda name: None, entry=lambda name: ({},), look=lambda name, window, **more: asked.append((name, window, more["depth"])) or look)
		sys.modules["visionClaw.nativetools"] = types.SimpleNamespace(helpersFor=lambda plugin: helpers, _front=lambda: (77, "letter.txt - Pluma", "pluma", False), ofNvda=lambda program: program == "linda")
		package.nativetools = sys.modules["visionClaw.nativetools"]
		self.addCleanup(sys.modules.pop, "visionClaw.nativetools")
		self.addCleanup(setattr, native, "lookQuestion", native.lookQuestion)
		native.lookQuestion = lambda name, entry, said: f"Look at {said} from outside?"
		self.assertIn("push button: Save; id save", self.run_("which controls does the system report in this window", "window-controls-outside"))
		self.assertEqual((asked, self.questions), ([("uia-tree", 77, looks.LEVELS)], ["Look at letter.txt - Pluma from outside?"]))
		package.nativetools._front = lambda: (77, "Linda", "linda", False)
		with self.assertRaisesRegex(psabilities.AbilityError, "one of Linda's own"):
			self.run_("which controls does the system report in this window", "window-controls-outside")


class Said(Made):
	def test_whatTheNotesSayIsUnderstood(self):
		"""Each way of saying it that the notes give for an ability leads to it."""
		for words, job, slug in (
				("show hidden files", "run_powershell", "show-hidden-files"), ("turn on dark mode", "run_powershell", "dark-mode-on"), ("switch to light mode", "run_powershell", "light-mode-on"), ("is dark mode on", "ps_look", "colour-mode"),
				("are hidden files shown", "ps_look", "hidden-files-shown"), ("swap the mouse buttons", "run_powershell", "swap-mouse-buttons"), ("put the mouse buttons back", "run_powershell", "unswap-mouse-buttons"),
				("set the mouse pointer speed to 4", "run_powershell", "mouse-pointer-speed"), ("are my mouse buttons swapped", "ps_look", "mouse-settings"), ("set the keyboard repeat rate to 30", "run_powershell", "keyboard-repeat-speed"),
				("set the keyboard repeat delay to 500", "run_powershell", "keyboard-repeat-delay"), ("how fast do keys repeat", "ps_look", "keyboard-repeat"), ("which time zones have London", "ps_look", "time-zones-list"),
				("set my time zone to Europe/London", "run_powershell", "set-time-zone"), ("what time zone is this", "ps_look", "time-zone"), ("change the regional format to en-GB", "run_powershell", "set-region-format"), ("list the power modes", "ps_look", "power-plans-list"),
				("find the lines that mention budget in my Documents folder", "ps_look", "search-text"), ("how many lines are in notes.txt", "ps_look", "count-lines"), ("what is the difference between notes.txt and other.txt", "ps_look", "compare-files"),
				("how big is my Music folder", "ps_look", "folder-size"), ("which abilities do you have", "ability_info", ""), ("what can I use instead of awk", "ps_look", "closest-tool"), ("what does the grep command do", "ps_look", "tool-about"),
				("what commands did you run", "ps_history", ""), ("forget the last command", "ps_forget", ""), ("forget all the commands", "ps_forget", "")):
			wished = self.abilities.wish(words)
			self.assertEqual(wished and (wished["job"], wished["ability"]), (job, slug), words)


class Alike(unittest.TestCase):
	def test_theTable(self):
		self.assertEqual(set(alike.LIKE), set(psalike.FAMILIES))
		for name, family in psalike.FAMILIES.items():
			self.assertTrue(family["like"] or family["none"], name)
			for like in family["like"]:
				self.assertIn(like.kind, (psalike.POCKET, psalike.PROGRAM), name)
				self.assertRegex(like.sentence(), r"^\S.*\.$")
				self.assertNotRegex(like.sentence(), r"PowerShell|Windows|NVDA|findstr|certutil|taskkill", name)

	def test_onlyWhatIsHere(self):
		real = host.program
		self.addCleanup(setattr, host, "program", real)
		host.program = lambda name: f"/usr/bin/{name}" if name in ("tar", "ps", "wget") else ""
		self.assertEqual([like.name for like in psalike.closest("bsdtar").here + psalike.closest("top", None, lambda name: None).here], ["ps"])
		self.assertIn("wget fetches something from the internet", psalike.said(psalike.closest("curl")))
		self.assertIn("moves the file to the trash", psalike.said(psalike.closest("rm")))
		self.assertNotIn("Nothing VisionClaw runs", psalike.said(psalike.closest("curl")))

	def test_namesNearlyLikeIt(self):
		folder = tempfile.mkdtemp(dir=BASE)
		write(os.path.join(folder, "gardentool"))
		self.addCleanup(os.environ.__setitem__, "PATH", os.environ["PATH"])
		os.environ["PATH"] = folder
		self.assertEqual(alike.near("gardentol", 3, 0.75), ["gardentool"])


@unittest.skipUnless(SCHEMAS, "VISIONCLAW_TEST_SCHEMAS names no folder with the description of Sona's settings")
class RealSettings(unittest.TestCase):
	"""Sona's own settings as Sona describes them, read and written by GSettings itself (into a file, in the place of dconf)."""

	def test_readAndWritten(self):
		desk = desktopsettings
		self.assertEqual(desk.desktop(), desk.SONA)
		self.assertEqual(desk.repeat(), (True, 500, 30))
		self.assertEqual(desk.mouse(), (False, -1.0))
		self.assertEqual(desk.look(), (None, "Windows XP Luna"))
		os.makedirs(os.path.join(HOME, ".themes", "BlackMATE"))
		self.assertEqual(len(desk.lookValues(True)), 4)
		for values, check in ((desk.repeatDelay(300) + desk.repeatRate(12), lambda: desk.repeat() == (True, 300, 12)), (desk.buttons(True) + desk.pointer(4), lambda: desk.mouse() == (True, 4.0)),
				(desk.lookValues(True), lambda: desk.look()[0] is True), (desk.lookValues(False), lambda: desk.look()[0] is False)):
			for group, key, value in values:
				self.assertEqual(desk.write(group, key, value), value)
			self.assertTrue(check(), values)
		with self.assertRaisesRegex(desk.NoSetting, "has no setting nothing"):
			desk.read("org.sona.desktop.mouse", "nothing")
		with self.assertRaisesRegex(desk.NoSetting, "has no setting key under org.nobody"):
			desk.write("org.nobody", "key", 1)
		# Kept in the computer's memory alone it would be gone at once: that is said, and not taken for done.
		asked, os.environ["GSETTINGS_BACKEND"] = os.environ["GSETTINGS_BACKEND"], "dconf"
		try:
			with self.assertRaisesRegex(desk.NoSetting, "dconf does not answer"):
				desk.write("org.sona.desktop.mouse", "left-handed", False)
		finally:
			os.environ["GSETTINGS_BACKEND"] = asked


class Notes(unittest.TestCase):
	"""The notes an answer is taken from: on Linux none of them gives the keys of Windows for the system."""

	def test_everySectionThatIsReplacedIsThere(self):
		for name, sections in notes.SECTIONS.items():
			with open(os.path.join(PLUGIN, "claw", "knowledge", f"{name}.md"), encoding="utf-8") as f:
				text = f.read()
			for heading in sections:
				self.assertEqual(len(re.findall(rf"^#+ {re.escape(heading)}\s*$", text, re.MULTILINE)), 1, (name, heading))

	def test_eachNoteHasOneForWindows(self):
		for path in glob.glob(os.path.join(PLUGIN, "onlinux", "knowledge", "*.md")):
			self.assertTrue(os.path.isfile(os.path.join(PLUGIN, "claw", "knowledge", os.path.basename(path))), path)

	def test_keysOfTheSystem(self):
		for name in ("windows-keyboard", "windows-accessibility", "app-explorer"):
			text = re.sub(r"(?s)<!--.*?-->", "", host.note(os.path.join(PLUGIN, "claw", "knowledge", f"{name}.md")))
			self.assertNotRegex(text, r"(?i)Windows\+|Narrator|Recycle|Control\+Escape|Ease of Access", name)
		keys = host.note(os.path.join(PLUGIN, "claw", "knowledge", "windows-keyboard.md"))
		for key in ("Alt+F1", "Super+D", "Control+Alt+L", "Alt+F2", "Super+B", "Super+N", "Control+Alt+T"):
			self.assertIn(key, keys)
		# Asked about one of Windows' own keys, it is said that Sona has nothing on it, and not what it does on Windows: also where
		# the desktop's own list of keys cannot be read, which is asked first (test_deskkeys.py).
		pool = lookup.fromSections(knowledge.Knowledge().everything())
		for key in ("Windows+L", "Super+L", "Windows+R", "Super+Shift+S"):
			said = lookup.quoted("\n".join(passage.line(400) for passage in lookup.about(f"what happens when I press {key}", pool, limit=3)))
			self.assertIn("do nothing on the Sona desktop", " ".join(said.split()), key)

	def test_theKeysOfEditing(self):
		keys = shapes._windowsKeyNotes()
		for deed, key in (("copy", "control+c"), ("cut", "control+x"), ("paste", "control+v"), ("undo", "control+z"), ("save", "control+s"), ("select", "control+a")):
			self.assertEqual(verify.keyFor(deed, keys), key)

	def test_questions(self):
		pool = lookup.fromSections(knowledge.Knowledge().everything())
		for question, answer in (("how do I lock the computer", r"Control\+Alt\+L"), ("how do I open the main menu", r"Alt\+F1"), ("how do I show the desktop", r"Super\+D"), ("what does Super+D do", "desktop"), ("how do I rename a file", "F2"),
				("how do I show hidden files", r"Control\+H"), ("how do I run a command", r"Alt\+F2"), ("how do I open a terminal", r"Control\+Alt\+T"), ("how do I open the start menu", r"Alt\+F1"), ("how do I open the file manager", r"Super\+E"), ("how do I switch tabs in the file manager", r"Control\+Tab"), ("how do I find a file in the file manager", r"Control\+F"),
				("how do I select several files", "Space"), ("how do I go to a USB drive in the file manager", r"Alt\+[GP]"), ("where does Linda keep its settings", r"\.config/linda")):
			said = lookup.quoted("\n".join(passage.line(230) for passage in lookup.about(host.asked(question), pool, limit=3)))
			self.assertNotRegex(said, r"(?i)side pane", question)
			self.assertRegex(said, answer, question)
			self.assertNotRegex(said, r"Windows\+|Ease of Access", question)


makeSystem()
if __name__ == "__main__":
	unittest.main(verbosity=2)
