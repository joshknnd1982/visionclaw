# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what an ability (claw/psabilities.py) finds out here, in the place of its PowerShell text. Every look
# only reads: the kernel's files, the files of the desktop, and what a few of the system's own programs say when they are asked
# (systemctl, journalctl, lpstat, pactl, powerprofilesctl, flatpak, udevadm), each with arguments written here and no shell.
# No question is asked for one, as for VisionClaw's own pocket tools, but where what is read may be private.
#
# A look is a function look(job, **the ability's values) that gives a pocket.Found with rows that have the ability's columns,
# or with text. job has what a look may need besides: cancel, onMain, agree, plugin, request, front (abilities.py). ROOT is the
# folder the kernel's files are read under; the tests put made-up ones there.

import datetime
import glob
import importlib
import json
import os
import re
import subprocess
import time

from ..claw import host, pocket
from ..claw.pocket import Found, PocketError
from . import desktopsettings, facts, processes, programs, x11

ROOT = "/"
SECONDS = 20
_LANGUAGE = {"LC_ALL": "C.UTF-8", "LANGUAGE": "C", "SYSTEMD_COLORS": "0", "SYSTEMD_PAGER": "", "PAGER": "cat"}


def _at(path):
	return os.path.join(ROOT, path)


def ran(name, *arguments, seconds=SECONDS):
	"""(how it ended, what it wrote, what it said about it) of one of the system's own programs, or None where it is not here."""
	path = host.program(name)
	if not path:
		return None
	try:
		done = subprocess.run([path, *arguments], stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds, env={**os.environ, **_LANGUAGE})
	except subprocess.TimeoutExpired:
		raise PocketError(f"{name} gave no answer in {seconds} seconds.")
	except OSError as e:
		raise PocketError(f"{name} did not start: {e}.")
	return done.returncode, done.stdout.decode("utf-8", "replace"), " ".join(done.stderr.decode("utf-8", "replace").split())


def _asked(name, *arguments, what=""):
	"""What the program wrote. Raises PocketError where it is not here or ended with an error."""
	found = ran(name, *arguments)
	if found is None:
		raise PocketError(f"{name}, the program that knows {what or 'this'}, is not on this computer.")
	if found[0] != 0:
		raise PocketError(f"{name} did not answer" + (f". It said: {found[2].rstrip('.')}." if found[2] else "."))
	return found[1]


def _json(name, *arguments, what=""):
	try:
		found = json.loads(_asked(name, *arguments, what=what) or "[]")
	except ValueError:
		raise PocketError(f"What {name} answered could not be read.")
	return found if isinstance(found, list) else []


def _when(seconds):
	return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(seconds))) if seconds else ""


def _first(path):
	return " ".join(facts._read(_at(path)).split())


# --- The computer ---

def battery(job):
	for folder in sorted(glob.glob(os.path.join(glob.escape(_at("sys/class/power_supply")), "*"))):
		said = {name: facts._read(os.path.join(folder, name)).strip() for name in ("type", "scope", "capacity", "status")}
		if said["type"] == "Battery" and said["scope"] != "Device" and said["capacity"].isdigit():
			number = {"Discharging": "1", "Not charging": "2", "Full": "3", "Charging": "6"}.get(said["status"], said["status"])
			return Found([{"EstimatedChargeRemaining": said["capacity"], "BatteryStatus": number}])
	return Found([])


def bios(job):
	made = _first("sys/class/dmi/id/bios_date")
	found = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", made)  # the month comes first (SMBIOS, type 0)
	row = {"Manufacturer": _first("sys/class/dmi/id/bios_vendor"), "SMBIOSBIOSVersion": _first("sys/class/dmi/id/bios_version"),
		"ReleaseDate": f"{found.group(3)}-{found.group(1)}-{found.group(2)}" if found else made}
	return Found([row] if row["Manufacturer"] or row["SMBIOSBIOSVersion"] else [])


def processor(job):
	most = _first("sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq")
	name, cores = facts.processorName(ROOT), facts.processorCores(ROOT)
	return Found([{"Name": name or "A processor the system does not name", "NumberOfCores": cores[0] if cores else os.cpu_count() or 1, "NumberOfLogicalProcessors": cores[2] if cores else os.cpu_count() or 1,
		"MaxClockSpeed": f"{round(int(most) / 1000)} megahertz at most" if most.isdigit() else "its highest speed is not said"}])


_SLOT = re.compile(r"^E?:?\s*MEMORY_DEVICE_(\d+)_(PRESENT|SIZE|MANUFACTURER|TYPE)=(.*)$")


def memoryModules(job):
	"""What the system read of the memory at its start: udev keeps it for everyone (systemd's dmi_memory_id); the tables
	themselves only the administrator may read."""
	found = ran("udevadm", "info", "--query=property", "--path=/devices/virtual/dmi/id")
	slots = {}
	for line in (found[1] if found and found[0] == 0 else "").splitlines():
		slot = _SLOT.match(line.strip())
		if slot:
			slots.setdefault(int(slot.group(1)), {})[slot.group(2)] = slot.group(3).strip()
	rows = [{"Capacity": slots[number]["SIZE"], "Manufacturer": slots[number].get("MANUFACTURER", "")} for number in sorted(slots) if slots[number].get("SIZE", "0") not in ("", "0")]
	if rows:
		empty = sum(1 for slot in slots.values() if slot.get("PRESENT") == "0" or slot.get("SIZE") == "0")
		return Found(rows, notes=[f"{empty} more {'slot is' if empty == 1 else 'slots are'} empty."] if empty else [])
	total = facts.memory(ROOT)[1]
	return Found([], notes=[f"The memory in all is {total / (1 << 30):.1f} gigabytes."])


def graphicsCards(job):
	try:
		left, top, right, bottom = x11.screenBox()
		shown = f"{right - left} by {bottom - top}"
	except Exception:
		shown = ""
	rows = []
	for name in facts.graphics(ROOT):
		driver = re.search(r"\((\S+)\)$", name)
		version = _first(f"sys/module/{driver.group(1)}/version") if driver else ""
		rows.append({"Name": name, "DriverVersion": version, "VideoModeDescription": shown})
	return Found(rows)


def drivesRoom(job):
	return Found([{"DriveLetter": folder, "FileSystemLabel": label, "Size": total, "SizeRemaining": free} for folder, label, free, total in facts.drives()])


def lastRestart(job):
	return Found([{"LastBootUpTime": _when(processes.booted(ROOT)), "LocalDateTime": _when(time.time())}])


def version(job):
	return Found([{"Caption": facts.system(ROOT), "Version": facts.kernel(), "BuildNumber": "", "OSArchitecture": os.uname().machine if hasattr(os, "uname") else ""}])


# --- Programs that run ---

def _windows():
	"""{the number of a program: the titles of its windows}, {} where the windows cannot be asked for."""
	try:
		found = {}
		for ident, title, _minimized in x11.windows(200)[0]:
			found.setdefault(x11.process(ident), []).append(title)
		return found
	except x11.Unavailable:
		return {}


def _rows(found, windows=None):
	windows = _windows() if windows is None else windows
	return [{"ProcessName": process.name, "Id": process.pid, "Path": process.path, "StartTime": _when(process.started), "WorkingSet64": process.memory,
		"MainWindowTitle": "; ".join(windows.get(process.pid, ())), "Responding": processes.state(process)} for process in found]


def busiest(job, count=10):
	return Found(_rows(sorted(processes.running(ROOT), key=lambda process: -process.memory)[:count], {}))


def programFacts(job, name):
	return Found(_rows(processes.called(name, ROOT)))


def withWindows(job):
	windows = {}
	for ident, title, _minimized in x11.windows(200)[0]:  # raises Unavailable in Wayland, with a sentence of its own
		windows.setdefault(x11.process(ident), []).append(title)
	found = [process for process in map(lambda pid: processes.one(pid, ROOT), windows) if process is not None]
	return Found(sorted(_rows(found, windows), key=lambda row: row["ProcessName"]))


def _inFront(job, app):
	"""The program in front: by its number where it still is in front, else by its name."""
	front = processes.one(job.front(), ROOT) if job.front() else None
	if front is not None and front.name.lower() == str(app).lower():
		return [front]
	found = processes.called(app, ROOT)
	windows = _windows()
	return sorted(found, key=lambda process: process.pid not in windows)


def _flatpak(pid):
	"""The name of the Flatpak app a process belongs to, or "": what Flatpak writes into the box of each (flatpak-metadata(5))."""
	found = re.search(r"^name=(\S+)$", facts._read(os.path.join(ROOT, "proc", str(pid), "root/.flatpak-info")), re.MULTILINE)
	return found.group(1) if found else ""


def thisProgram(job, app):
	found = _inFront(job, app)[:1]
	if not found:
		return Found([])
	process, box = found[0], _flatpak(found[0].pid)
	package = processes.package(process.path)
	name, version_ = (package[1], package[2]) if package else (box, "")
	return Found([{"Path": process.path, "Company": "Flatpak" if box else "Nix" if package else "", "Product": name, "Version": version_, "Started": _when(process.started)}])


def thisProgramMemory(job, app):
	return Found(_rows(_inFront(job, app), {}))


def thisProgramSettings(job, folders, app):
	wanted, rows = str(app).lower(), []
	places = [(folder, False) for folder in ([folders] if isinstance(folders, str) else folders)] + [(os.path.expanduser("~"), True)]
	for place, onlyHidden in places:
		try:
			names = sorted(os.listdir(place), key=str.lower)
		except OSError:
			continue
		for name in names:
			path = os.path.join(place, name)
			if wanted in name.lower() and name.startswith(".") >= onlyHidden and os.path.isdir(path):
				rows.append({"FullName": path, "LastWriteTime": _when(os.path.getmtime(path))})
	return Found(rows)


_SIGNER = re.compile(r"(?<!\S)([\w.-]+-\d+):[A-Za-z0-9+/]{40,}={0,2}(?!\S)")


def thisProgramSigned(job, app):
	found = _inFront(job, app)[:1]
	if not found:
		return Found([])
	path, box = found[0].path, _flatpak(found[0].pid)
	package = processes.package(path)
	if box:
		return Found(text=f"This program is the Flatpak app {box}. Flatpak checks the signature of what it installs from a source that signs, and does not write one into the program's own file.")
	if package is None:
		return Found(text=f"Its file {path or 'could not be read, and'} comes from no package of Nix, and programs on Linux carry no signature in their own files, so nothing here says who published it.")
	said = ran("nix", "--extra-experimental-features", "nix-command", "path-info", "--sigs", package[0])
	signed = _SIGNER.findall(said[1]) if said and said[0] == 0 else []
	what = f"It comes from the package {package[1]}" + (f", version {package[2]}" if package[2] else "")
	if signed:
		return Found(text=f"{what}. That package is signed by {' and '.join(dict.fromkeys(signed))}, and Nix checked it when the package came.")
	if said and said[0] == 0:
		return Found(text=f"{what}. That package has no signature: it was made on this computer, not downloaded.")
	return Found(text=f"{what}. Whether that package is signed could not be found out: Nix gave no answer.")


def reader(job):
	"""Linda itself, as the system knows it."""
	here = processes.one(os.getpid(), ROOT)
	try:
		import buildVersion
		number = buildVersion.version
	except ImportError:
		number = ""
	return Found([{"Path": here.path, "Version": number, "Started": _when(here.started), "Memory": here.memory, "Responding": processes.state(here)}] if here else [])


# --- Services, the log, what starts by itself ---

_STARTS = {"enabled": "by itself", "enabled-runtime": "by itself until the next restart", "alias": "under another name", "static": "when something else needs it", "indirect": "when something else needs it",
	"disabled": "only when it is asked for", "generated": "by itself", "transient": "only for now", "masked": "never, because it is blocked", "masked-runtime": "never until the next restart, because it is blocked"}
_BUSES = (("--system", "the system's"), ("--user", "your own"))


def _services():
	"""Every service of the system and of the user: {"Name", "DisplayName", "Status", "StartType"}."""
	found, answered = [], ""
	for bus, _whose in _BUSES:
		try:
			units = _json("systemctl", bus, "list-units", "--type=service", "--all", "--output=json", what="the services")
			files = {one.get("unit_file"): one.get("state") for one in _json("systemctl", bus, "list-unit-files", "--type=service", "--output=json", what="the services")}
		except PocketError as e:
			answered = str(e)
			continue
		for unit in units:
			name = str(unit.get("unit") or "")
			if unit.get("load") == "not-found" or not name:
				continue
			kind = files.get(name) or files.get(re.sub(r"@[^.]*", "@", name)) or ""
			found.append({"Name": name.removesuffix(".service"), "DisplayName": str(unit.get("description") or name), "Status": {"active": "running" if unit.get("sub") == "running" else "done",
				"failed": "stopped after an error", "inactive": "stopped", "activating": "starting", "deactivating": "ending"}.get(unit.get("active"), str(unit.get("active"))), "StartType": _STARTS.get(kind, kind or "when something else needs it")})
	if not found and answered:
		raise PocketError(answered)
	return found


def services(job, status="Running"):
	running = str(status).lower() == "running"
	return Found(sorted((row for row in _services() if (row["Status"] == "running") == running and (running or row["Status"].startswith("stopped"))), key=lambda row: row["DisplayName"].lower()))


def service(job, name):
	wanted = str(name).lower().split()
	return Found([row for row in _services() if all(word in f"{row['Name']} {row['DisplayName']}".lower() for word in wanted)])


def timers(job, limit=100):
	rows, answered = [], ""
	for bus, whose in _BUSES:
		try:
			found = _json("systemctl", bus, "list-timers", "--all", "--output=json", what="what runs at set times")
		except PocketError as e:
			answered = str(e)
			continue
		for timer in found:
			until = timer.get("next")
			rows.append({"TaskName": str(timer.get("activates") or timer.get("unit") or "").removesuffix(".service"), "TaskPath": f"{whose} timers",
				"State": f"next on {_when(until / 1e6)}" if isinstance(until, (int, float)) and until else "with no time set for it now"})
	table = ran("crontab", "-l")
	for line in (table[1] if table and table[0] == 0 else "").splitlines():
		if line.strip() and not line.lstrip().startswith("#"):
			rows.append({"TaskName": line.strip(), "TaskPath": "your crontab", "State": "as its line says"})
	if not rows and answered:
		raise PocketError(answered)
	return Found(rows[:limit + 1])


def journal(job, log="System", count=10):
	"""The newest messages of the journal that say that something failed (priority 3, err, and worse)."""
	system = str(log).lower() == "system"
	path = host.program("journalctl")
	if not path:
		raise PocketError("journalctl, the program that reads the system's journal, is not on this computer.")
	code, out, said = ran("journalctl", "--system" if system else "--user", "--priority=3", "--reverse", f"--lines={int(count)}", "--output=json", "--no-pager")
	rows = []
	for line in out.splitlines():
		try:
			entry = json.loads(line)
		except ValueError:
			continue
		text = entry.get("MESSAGE")
		if isinstance(text, list):  # bytes that are no text are given as numbers (systemd's journal JSON format)
			text = bytes(value & 255 for value in text if isinstance(value, int)).decode("utf-8", "replace")
		made = str(entry.get("__REALTIME_TIMESTAMP") or "")
		rows.append({"TimeCreated": _when(int(made) / 1e6) if made.isdigit() else "", "ProviderName": str(entry.get("SYSLOG_IDENTIFIER") or entry.get("_COMM") or "the system"), "Id": "", "Message": " ".join(str(text or "").split())})
	if code != 0 and not rows and said:
		raise PocketError(f"The journal could not be read. journalctl said: {said}")
	return Found(rows, notes=["This account may not read the messages of the system and of other users, so there may be more."] if "not seeing messages" in said else [])


def startup(job):
	"""What the desktop starts when the user signs in (the Desktop Application Autostart Specification)."""
	folders = [os.path.join(programs._absolute("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "autostart")]
	folders += [os.path.join(folder, "autostart") for folder in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":") if folder]
	seen, rows = {}, []
	for folder in folders:
		for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.desktop"))):
			seen.setdefault(os.path.basename(path), path)
	for name, path in seen.items():
		entry = programs.readEntry(path) or {}
		off = programs._yes(entry, "Hidden") or any(str(entry.get(key, "true")).strip().lower() == "false" for key in ("X-GNOME-Autostart-enabled", "X-MATE-Autostart-enabled", "X-Sona-Autostart-enabled"))
		if entry and not off and programs._shownHere(entry):
			rows.append({"Name": programs._localized(entry, "Name") or name.removesuffix(".desktop"), "Command": " ".join(programs.commandOf(path, entry)), "Location": os.path.dirname(path)})
	return Found(sorted(rows, key=lambda row: row["Name"].lower()))


def securityState(job):
	said = ["Windows Defender is a part of Windows, so it is not on this computer."]
	if host.program("clamscan") or host.program("clamdscan"):
		found = [row for row in _services() if row["Name"].startswith("clamav") or row["Name"].startswith("clamd")]
		watching = any(row["Status"] == "running" for row in found)
		said.append("ClamAV, a virus scanner for Linux, is here, and its service is " + ("running." if watching else "not running, so it looks at a file only when it is told to."))
	else:
		said.append("ClamAV, the usual virus scanner for Linux, is not here either. Programs from the package lists of Nix and Flatpak are checked when they are installed: only what was signed or has the right checksum goes in.")
	return Found(text=" ".join(said))


# --- What is installed ---

def _versionOf(path, entry):
	command = next((part for part in programs.commandOf(path, entry) if "=" not in part and os.path.basename(part) != "env"), "")
	command = command if os.path.isabs(command) else host.program(command)
	package = processes.package(command) or processes.package(path)
	return package[2] if package else ""


def installed(job, text=""):
	wanted, rows = str(text or "").lower(), []
	for name, path, _words in programs.programs():
		if wanted in name.lower() and "/flatpak/" not in path:
			rows.append({"DisplayName": name, "DisplayVersion": _versionOf(path, programs.readEntry(path) or {}), "Publisher": ""})
	boxed = ran("flatpak", "list", "--app", "--columns=name,version")
	for line in (boxed[1] if boxed and boxed[0] == 0 else "").splitlines():
		name, _tab, number = line.partition("\t")
		if name.strip() and wanted in name.lower():
			rows.append({"DisplayName": name.strip(), "DisplayVersion": number.strip(), "Publisher": "Flatpak"})
	return Found(sorted(rows, key=lambda row: row["DisplayName"].lower()))


def menuPrograms(job):
	return Found([{"Name": name} for name, _path, _words in programs.programs()])


def updates(job, count=10):
	"""The versions of the whole system that NixOS keeps: every update and every change of its settings makes one."""
	rows = []
	for link in glob.glob(os.path.join(glob.escape(_at("nix/var/nix/profiles")), "system-*-link")):
		number = re.search(r"system-(\d+)-link$", link)
		try:
			made, leads = os.lstat(link).st_mtime, os.readlink(link)
		except OSError:
			continue
		if number:
			name = re.search(r"/[a-z0-9]{32}-nixos-system-(.+)$", leads)
			rows.append({"HotFixID": f"System version {number.group(1)}", "Description": name.group(1) if name else os.path.basename(leads), "InstalledOn": _when(made), "at": int(number.group(1))})
	rows.sort(key=lambda row: -row.pop("at"))
	return Found(rows[:count])


# --- The network ---

def _cards():
	"""The network cards by their names, without the computer's own loop and what programs made for themselves."""
	folder = _at("sys/class/net")
	try:
		names = sorted(os.listdir(folder))
	except OSError:
		return []
	real = [name for name in names if os.path.exists(os.path.join(folder, name, "device"))]
	return real or [name for name in names if name != "lo"]


def adapters(job):
	rows = []
	for name in _cards():
		place = os.path.join(_at("sys/class/net"), name)
		wireless = os.path.isdir(os.path.join(place, "wireless")) or os.path.isdir(os.path.join(place, "phy80211"))
		driver = re.search(r"^DRIVER=(.+)$", facts._read(os.path.join(place, "device/uevent")), re.MULTILINE)
		state = facts._read(os.path.join(place, "operstate")).strip()
		rows.append({"Name": name, "InterfaceDescription": ("a Wi-Fi card" if wireless else "a network card") + (f" with the driver {driver.group(1)}" if driver else ""),
			"MediaConnectState": {"up": "connected", "down": "disconnected", "dormant": "disconnected", "lowerlayerdown": "disconnected", "notpresent": "disconnected"}.get(state, state)})
	return Found(rows)


def addresses(job):
	rows = []
	said = ran("ip", "-json", "-4", "address", "show")
	try:
		found = json.loads(said[1]) if said and said[0] == 0 else []
	except ValueError:
		found = []
	for card in found:
		for one in card.get("addr_info") or ():
			if card.get("ifname") != "lo" and one.get("local"):
				rows.append({"InterfaceAlias": str(card["ifname"]), "IPAddress": str(one["local"])})
	if not rows and facts.address():
		rows.append({"InterfaceAlias": "The network card in use", "IPAddress": facts.address()})
	return Found(rows)


def _elsewhere(hexed):
	"""Whether an address of /proc/net/tcp or tcp6 is another computer's: not 127.x, not ::1 and not either of them written in the longer form."""
	last = hexed.rpartition(":")[0][-8:]
	return not (last.endswith("7F") or hexed.startswith("0" * 24 + "01000000"))


def connections(job):
	sockets = set()
	for name in ("tcp", "tcp6"):
		for line in facts._read(_at(f"proc/net/{name}")).splitlines()[1:]:
			parts = line.split()
			if len(parts) > 9 and parts[3] == "01" and _elsewhere(parts[2]):
				sockets.add(f"socket:[{parts[9]}]")
	rows, found = [], set()
	for process in processes.running(ROOT):
		pocket._check(job.cancel)
		folder = os.path.join(ROOT, "proc", str(process.pid), "fd")
		try:
			names = os.listdir(folder)
		except OSError:
			continue  # the program of another user: the kernel does not say what it has open
		held = set()
		for name in names:
			try:
				held.add(os.readlink(os.path.join(folder, name)))
			except OSError:
				continue
		if held & sockets:
			found |= held & sockets
			if process.name not in {row["ProcessName"] for row in rows}:
				rows.append({"ProcessName": process.name, "Id": process.pid})
	left = len(sockets - found)
	return Found(sorted(rows, key=lambda row: row["ProcessName"]), notes=[f"{left} more {'connection belongs' if left == 1 else 'connections belong'} to programs of the system itself, which the kernel does not name to this account."] if left else [])


# --- Sound, printers, power ---

_FACT = re.compile(r"^\s*(Description|State):\s*(.*)$")


def sounds(job):
	if not host.program("pactl"):
		raise PocketError("pactl, the program that knows the sound devices, is not on this computer.")
	rows = []
	for kind, what in (("sinks", "plays"), ("sources", "records")):
		said, state = ran("pactl", "list", kind), ""
		if not said or said[0] != 0:
			raise PocketError("The sound server did not answer.")
		for line in said[1].splitlines():
			found = _FACT.match(line)
			if found and found.group(1) == "State":
				state = {"RUNNING": "in use", "IDLE": "not in use", "SUSPENDED": "asleep until it is used"}.get(found.group(2).strip(), "")
			elif found and not (kind == "sources" and found.group(2).startswith("Monitor of ")):
				rows.append({"FriendlyName": found.group(2).strip(), "Status": f"{what} sound" + (f", {state}" if state else "")})
	return Found(rows)


def printers(job):
	said = ran("lpstat", "-v")
	if said is None:
		raise PocketError("lpstat, the program that knows the printers, is not on this computer: printing is not set up here.")
	if said[0] != 0 and "No destinations" not in said[2]:
		raise PocketError("The printing system did not answer" + (f". It said: {said[2].rstrip('.')}." if said[2] else "."))
	state = ran("lpstat", "-p") or (1, "", "")
	off = set(re.findall(r"^printer (\S+) disabled", state[1], re.MULTILINE))
	return Found([{"Name": name, "PortName": place, "WorkOffline": "True" if name in off else "False"} for name, place in re.findall(r"^device for ([^:\s]+): (.+)$", said[1], re.MULTILINE)])


def _powerModes():
	said = ran("powerprofilesctl", "list")
	if said is None or said[0] != 0:
		raise PocketError("This computer has no power modes to choose from: power-profiles-daemon, which keeps them, " + ("is not here." if said is None else "did not answer."))
	return [(found.group(2), bool(found.group(1))) for found in re.finditer(r"^\s*(\*?)\s*([a-z-]+):\s*$", said[1], re.MULTILINE)]


_MODES = {"power-saver": "power saver, which uses the least power", "balanced": "balanced", "performance": "performance, the fastest"}


def power(job):
	return Found(text=next((f"The power mode is {_MODES.get(name, name)}." for name, now in _powerModes() if now), ""))


def powers(job):
	return Found(text="\n".join(_MODES.get(name, name) + (", in use now" if now else "") for name, now in _powerModes()))


# --- The desktop's settings ---

def colours(job):
	dark, theme = desktopsettings.look()
	return Found([{"Mode": "left to each program, as when it was never chosen" if dark is None else "dark" if dark else "light", "Look": theme}])


def hiddenFiles(job):
	return Found([{"Hidden": "shown" if desktopsettings.read(*desktopsettings.hidden()) else "not shown"}])


def endings(job):
	return Found(text="The file manager shows every file's name whole, with its ending. There is no setting here that hides the endings.")


def keyRepeat(job):
	repeats, delay, rate = desktopsettings.repeat()
	return Found([{"Repeat": "repeats" if repeats else "does not repeat, because that is turned off; if it were on, it would do so", "KeyboardSpeed": rate, "KeyboardDelay": delay}])


def mouseSet(job):
	swapped, speed = desktopsettings.mouse()
	return Found([{"SwapMouseButtons": "1" if swapped else "0", "MouseSensitivity": "the usual one" if speed < 0 else f"{speed:g}, on a scale from 1, the slowest, to 10"}])


def region(job):
	name = os.environ.get("LC_ALL") or os.environ.get("LC_TIME") or os.environ.get("LANG") or "C"
	shown = ""
	try:
		import languageHandler
		shown = languageHandler.getLanguageDescription(name.partition(".")[0]) or ""
	except Exception:
		pass
	return Found([{"Name": name, "DisplayName": shown or ("the plain one of programs, which is English" if name in ("C", "C.UTF-8", "POSIX") else "the one with this code")}])


# --- The clock ---

def zoneName():
	"""The name of the time zone this computer is set to, as "Europe/Berlin", or ""."""
	found = re.search(r"zoneinfo/(?:posix/|right/)?(.+)$", os.path.realpath(_at("etc/localtime")).replace(os.sep, "/"))
	if found:
		return found.group(1)
	named = _first("etc/timezone")
	if named:
		return named
	said = ran("timedatectl", "show", "--property=Timezone", "--value")
	return said[1].strip() if said and said[0] == 0 else ""


def _zoneinfo():
	return importlib.import_module("zoneinfo")  # Linda's Python has the whole library; the one of NVDA on Windows does not


def _offset(name):
	zoneinfo = _zoneinfo()
	try:
		now = datetime.datetime.now(zoneinfo.ZoneInfo(name))
	except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
		return ""
	minutes = round(now.utcoffset().total_seconds() / 60)
	return f"UTC{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02}:{abs(minutes) % 60:02}" + (f", {now.tzname()}" if (now.tzname() or "").isalpha() else "")


def zones():
	found = _zoneinfo().available_timezones()
	if not found:
		said = ran("timedatectl", "list-timezones")
		found = set((said[1] if said and said[0] == 0 else "").split())
	return sorted(name for name in found if "/" in name or name == "UTC")


def zone(job):
	name = zoneName()
	return Found([{"Id": name, "DisplayName": _offset(name) or "its hours could not be read"}] if name else [])


def zoneList(job, text=""):
	wanted = str(text or "").lower().replace(" ", "_")
	return Found([{"Id": name, "DisplayName": _offset(name)} for name in zones() if wanted in name.lower()])


# --- Accounts, the environment ---

def accounts(job):
	rows = []
	for line in facts._read(_at("etc/passwd")).splitlines():
		parts = line.split(":")
		builds = len(parts) == 7 and re.fullmatch(r"nixbld\d+", parts[0])  # Nix builds packages under these; nobody's account
		if len(parts) == 7 and parts[2].isdigit() and not builds and (1000 <= int(parts[2]) < 60000 or parts[0] == "root"):
			full = parts[4].split(",")[0].strip()
			rows.append({"Name": parts[0] + (f", {full}" if full and full != parts[0] else ""), "Enabled": "False" if parts[6].rsplit("/", 1)[-1] in ("nologin", "false") else "True"})
	return Found(rows)


def variable(job, name):
	value = os.environ.get(name)
	if value is None:
		same = [one for one in os.environ if one.lower() == str(name).lower()]
		value = os.environ[same[0]] if same else ""
	return Found(text=value, notes=["This is what Linda was started with; a terminal may have more."])


def pathFolders(job):
	return Found(text="\n".join(folder for folder in (os.environ.get("PATH") or "").split(os.pathsep) if folder))


def clipboard(job):
	import api
	job.agree("Read the text that is on the clipboard now, and say it? It may be private.")

	def text():
		try:
			return api.getClipData()
		except OSError:
			return ""
	return Found(text=job.onMain(text) or "")


# --- Linda's folders, and VisionClaw's own ---

def _files(patterns):
	return sorted(path for pattern in ([patterns] if isinstance(patterns, str) else patterns) for path in glob.glob(pattern) if os.path.isfile(path))


def addonCode(job, code, text, limit=50):
	wanted, rows = str(text).lower(), []
	for path in _files(code):
		pocket._check(job.cancel)
		for number, line in enumerate((pocket.readText(path) or "").splitlines(), 1):
			if wanted in line.lower():
				rows.append({"Path": path, "LineNumber": number, "Line": pocket._short(line)})
				if len(rows) > limit:
					return Found(rows)
	return Found(rows)


def _below(folder, cancel=None):
	"""(path, size) of every file below a folder. An add-on's own folder may be a link into the Nix store, which is followed once."""
	seen = set()
	for where, folders, names in os.walk(folder, followlinks=True):
		pocket._check(cancel)
		real = os.path.realpath(where)
		if real in seen:
			folders[:] = []
			continue
		seen.add(real)
		for name in sorted(names):
			path = os.path.join(where, name)
			try:
				yield path, os.stat(path).st_size
			except OSError:
				continue


def addonFiles(job, addons, name, limit=100):
	rows = []
	for path, size in _below(addons, job.cancel):
		if str(name).lower() in os.path.relpath(path, addons).lower():
			rows.append({"FullName": path, "Length": size})
			if len(rows) > limit:
				break
	return Found(rows)


def addonFolders(job, manifests):
	rows = []
	for path in _files(manifests):
		found = re.search(r"^\s*version\s*=\s*[\"']*([^\"'\r\n]*?)[\"']*\s*$", pocket.readText(path) or "", re.MULTILINE)
		if found:
			rows.append({"Path": path, "Version": found.group(1)})
	return Found(rows)


def configSections(job, ini):
	return Found([{"Line": line.strip()} for line in (pocket.readText(ini) or "").splitlines() if re.match(r"^\s*\[+[^\]]+\]+\s*$", line)])


def folderFiles(folder):
	rows = []
	for name in sorted(os.listdir(folder), key=str.lower):
		path = os.path.join(folder, name)
		if os.path.isfile(path):
			rows.append({"Name": name, "Length": os.path.getsize(path), "LastWriteTime": _when(os.path.getmtime(path))})
	return Found(rows)


def profiles(job, profiles):
	return folderFiles(profiles)


def ownLogs(job, logs):
	return folderFiles(logs)


def dataSize(job, data):
	sums = {}
	for path, size in _below(data, job.cancel):
		here = sums.setdefault(os.path.dirname(path), [0, 0])
		here[0], here[1] = here[0] + 1, here[1] + size
	return Found([{"Folder": folder, "Files": count, "Size": size} for folder, (count, size) in sorted(sums.items(), key=lambda item: -item[1][1])[:15]])


def ownFiles(job, addon):
	folders = {os.path.realpath(addon), os.path.realpath(getattr(job.plugin, "dataDir", "") or addon)}
	inside = [folder for folder in folders if any(folder != other and folder.startswith(other.rstrip(os.sep) + os.sep) for other in folders)]
	count = total = 0
	for folder in folders - set(inside):
		for _path, size in _below(folder, job.cancel):
			count, total = count + 1, total + size
	return Found([{"Count": count, "Sum": total}] if count else [])


# --- A window from outside ---

MOST_CONTROLS, LEVELS = 300, 3


def controlsOutside(job, app):
	"""What AT-SPI tells of the window in front, asked by a program of its own and not by Linda (looker.py)."""
	from .. import nativetools
	from ..claw import native
	helpers, name = nativetools.helpersFor(job.plugin), "uia-tree"
	window, said, program, own = job.onMain(nativetools._front)
	if own or nativetools.ofNvda(program):
		raise PocketError("The window in front is one of Linda's own, and VisionClaw never runs a helper on those.")
	if not window:
		raise PocketError("No window is in front that could be looked at.")
	try:
		helpers.locate(name)
		job.agree(native.lookQuestion(name, helpers.entry(name)[0], said))
		look = helpers.look(name, window, cancel=job.cancel, request=job.request, nodes=MOST_CONTROLS, depth=LEVELS)
	except native.NativeError as e:
		raise PocketError(str(e))
	if look.problem and not look.of("node"):
		raise PocketError(look.problem)
	return Found([{"LocalizedControlType": node.get("localized") or node.get("typeName") or "", "Name": node.get("name") or "", "ClassName": node.get("framework") or "", "AutomationId": node.get("id") or ""}
		for node in look.of("node")])


LOOKS = {
	"battery-state": battery, "bios-facts": bios, "busiest-programs": busiest, "clipboard-text": clipboard, "colour-mode": colours, "drives-room": drivesRoom, "environment-variable": variable,
	"event-log-errors": journal, "file-extensions-shown": endings, "graphics-card": graphicsCards, "hidden-files-shown": hiddenFiles, "installed-programs": installed, "installed-updates": updates,
	"ip-addresses": addresses, "keyboard-repeat": keyRepeat, "language-region": region, "last-restart": lastRestart, "memory-modules": memoryModules, "mouse-settings": mouseSet, "network-adapters": adapters,
	"network-connections": connections, "nvda-addon-code-search": addonCode, "nvda-addon-files": addonFiles, "nvda-addon-folders": addonFolders, "nvda-config-sections": configSections, "nvda-profiles-list": profiles,
	"nvda-program-facts": reader, "path-folders": pathFolders, "power-plan": power, "power-plans-list": powers, "printers-list": printers, "processor-facts": processor, "program-facts": programFacts,
	"program-running": programFacts, "programs-with-windows": withWindows, "scheduled-tasks": timers, "security-status": securityState, "service-state": service, "services-list": services, "sound-devices": sounds,
	"start-menu-programs": menuPrograms, "startup-programs": startup, "this-program-facts": thisProgram, "this-program-memory": thisProgramMemory, "this-program-settings-folders": thisProgramSettings,
	"this-program-signature": thisProgramSigned, "time-zone": zone, "time-zones-list": zoneList, "user-accounts": accounts, "visionclaw-data-size": dataSize, "visionclaw-files-facts": ownFiles,
	"visionclaw-log-files": ownLogs, "window-controls-outside": controlsOutside, "windows-version": version}
