# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what is in the parts of the desktop that placetools.py reads on Windows: the programs in the system
# tray, the windows that are open, the main menu, the list of notifications, and what quick settings show there. Each is
# asked of the program that has it, over the user's own message bus (D-Bus), and nothing is opened to be read:
#   the tray: org.kde.StatusNotifierWatcher and org.kde.StatusNotifierItem, the StatusNotifierItem specification
#     (freedesktop.org), which Sona's System Tray, MATE and KDE speak; the older X11 tray is in it where the tray says so, as Sona's does
#   notifications: org.sona.Notifications, List, of Sona's Notifications (sona-tools/sona-notify in github.com/sona-linux/Sona);
#     the freedesktop.org specification has no way to ask for the ones that came
#   Bluetooth: org.bluez on the system's bus, GetManagedObjects
# All read on 2026-12-31.

import glob
import html
import json
import os
import re

from gi.repository import Gio, GLib

from ..claw import places, pointer
from ..claw.tools import ToolError
from . import facts, programs, sound, x11

SECONDS = 1.5
WATCHER, WATCHER_PATH = "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher"
ITEM, ITEM_PATH = "org.kde.StatusNotifierItem", "/StatusNotifierItem"
PROPERTIES = "org.freedesktop.DBus.Properties"
MOST = 100
NO_TRAY = (
	"No system tray answers on this desktop, so what is in it cannot be read. In Sona it is a program that has to be installed first, in Sona Manager, All Software, System Tray.")
NO_LIST = "The program that shows notifications on this desktop keeps no list that other programs can read. Sona's own keeps one, on the Sona desktop."
NO_CLIPBOARD = "This desktop keeps only what was copied last, and no history of the clipboard, so there is no list to read."


def _call(bus, name, path, interface, method, arguments=None, reply=None):
	return bus.call_sync(
		name, path, interface, method, arguments, GLib.VariantType(reply) if reply else None, Gio.DBusCallFlags.NO_AUTO_START, int(SECONDS * 1000), None).unpack()


def _session():
	return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def _line(text):
	return " ".join(html.unescape(re.sub(r"<[^>]{0,200}>", " ", str(text or ""))).split())[:200]


def _nameOf(facts_):
	"""What an icon is called: the title of its tooltip, its title, its id. Programs give their short inner name as the title
	("zoom") and the one people know in the tooltip ("Zoom Workplace")."""
	tip = facts_.get("ToolTip")
	tip = tip if isinstance(tip, tuple) and len(tip) == 4 else ("", (), "", "")
	name = next((said for said in map(_line, (tip[2], facts_.get("Title"), facts_.get("Id"))) if said), "")
	more = _line(tip[3])
	name += f", {more}" if name and more and more.lower() not in name.lower() else ""
	return name + (", needs attention" if name and facts_.get("Status") == "NeedsAttention" else "")


def tray():
	"""The programs in the system tray: {"name", "press"}; press(action) does with its icon what a click does."""
	bus = _session()
	try:
		listed = _call(bus, WATCHER, WATCHER_PATH, PROPERTIES, "Get", GLib.Variant("(ss)", (WATCHER, "RegisteredStatusNotifierItems")), "(v)")[0]
	except GLib.Error as fault:
		raise ToolError(NO_TRAY) from fault
	found = []
	for said in list(listed)[:MOST]:
		owner, slash, path = str(said).replace("@", "").partition("/")
		path = slash + path if slash else ITEM_PATH
		try:
			known = _call(bus, owner, path, PROPERTIES, "GetAll", GLib.Variant("(s)", (ITEM,)), "(a{sv})")[0]
		except GLib.Error:
			continue  # its program has ended, or does not answer now
		name = _nameOf(known)
		if name:
			found.append({"name": name, "press": _presser(owner, path, name, bool(known.get("ItemIsMenu")))})
	return found


def _presser(owner, path, name, onlyMenu):
	def press(action):
		if action == pointer.HOVER:
			return
		method = {pointer.RIGHT: "ContextMenu", pointer.MIDDLE: "SecondaryActivate"}.get(action, "ContextMenu" if onlyMenu else "Activate")
		try:
			_call(_session(), owner, path, ITEM, method, GLib.Variant("(ii)", (0, 0)))
		except GLib.Error as fault:
			_name, _keys, said, _there = _part("tray")
			raise ToolError(f"{name} takes no click from another program. Press {said}, move to it in the list and press Enter: that opens its menu.") from fault
	return press


def _part(ident):
	from ..claw import computer
	return computer.windowsPartOf(ident)


def trayItems():
	"""The tray as claw/places.py sorts it, and the windows that are open, which a taskbar would show."""
	from .. import computertools
	try:
		icons = tray()
	except (ToolError, GLib.Error):
		icons = []
	try:
		windows, _front = x11.windows()
	except x11.Unavailable:
		windows = []

	def bring(ident):
		return lambda action: None if action == pointer.HOVER else computertools.focusWindow(ident)
	return [{"name": icon["name"], "aid": "SystemTrayIcon", "press": icon["press"]} for icon in icons] + [
		{"name": title, "aid": f"Window:{ident}", "press": bring(ident)} for ident, title, _minimized in windows]


def notifications():
	"""The notifications of the desktop's own list, the newest first, each as a line."""
	bus = _session()
	try:
		listed = json.loads(_call(bus, "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.sona.Notifications", "List", None, "(s)")[0])
	except (GLib.Error, ValueError, TypeError) as fault:
		raise ToolError(NO_LIST) from fault
	found = []
	for item in listed if isinstance(listed, list) else ():
		if isinstance(item, dict):
			said = ". ".join(part.rstrip(".") for part in (_line(item.get("summary")), " ".join(str(item.get("body") or "").split())) if part)
			app = _line(item.get("app"))
			if app or said:
				found.append((item.get("time") or item.get("when") or 0, f"{app}: {said}" if app and said else app or said))
	if found and all(isinstance(when, (int, float)) for when, _said in found) and len({when for when, _said in found}) > 1:
		found.sort(key=lambda one: -one[0])
	return [said for _when, said in found]


def _bluetooth():
	try:
		objects = _call(Gio.bus_get_sync(Gio.BusType.SYSTEM, None), "org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", None, "(a{oa{sa{sv}}})")[0]
	except GLib.Error:
		return ""
	cards = [parts["org.bluez.Adapter1"] for parts in objects.values() if "org.bluez.Adapter1" in parts]
	if not cards:
		return ""
	if not any(card.get("Powered") for card in cards):
		return "Bluetooth, off"
	devices = [_line(parts["org.bluez.Device1"].get("Alias")) for parts in objects.values() if parts.get("org.bluez.Device1", {}).get("Connected")]
	return "Bluetooth, on" + (", connected to " + " and ".join(devices) if devices else ", nothing connected")


def _battery(root="/"):
	for folder in sorted(glob.glob(os.path.join(root, "sys/class/power_supply/*"))):
		def says(name):
			try:
				with open(os.path.join(folder, name), encoding="utf-8") as f:  # noqa: B023 - used at once
					return f.read().strip()
			except OSError:
				return ""
		if says("type") == "Battery" and says("scope") != "Device" and says("capacity").isdigit():
			return f"Battery, {says('capacity')} percent" + {"Charging": ", charging", "Full": ", full"}.get(says("status"), "")
	return ""


def quick():
	"""What quick settings show on Windows, as it is now on this computer."""
	try:
		level, muted = sound.volume()
		volume = f"Volume, {level} percent" + (", muted" if muted else "")
	except sound.NoSound:
		volume = ""
	return [said for said in ("Network, connected" if facts.connected() else "Network, not connected", _bluetooth(), volume, _battery()) if said]


def read(ident, how, thing):
	"""What a place holds, in the sentences of claw/places.py."""
	if ident == places.TRAY:
		icons = [dict(icon, aid="SystemTrayIcon") for icon in tray()]
		if not icons:
			return "The system tray is there, and no program has an icon in it now."
		return places.trayText(places.tray(icons), how, thing).replace(", shown on the taskbar", "").replace(" shown on the taskbar", "")
	if ident == places.TASKBAR:
		return places.taskbarText(places.taskbar(trayItems()), how, thing) or "No window is open that could be listed."
	if ident == "start":
		return places.listText(ident, [name for name, _path, _words in programs.programs()], how, thing)
	if ident == "quick-settings":
		return places.listText(ident, quick(), how, thing)
	if ident == "notifications":
		return places.listText(ident, notifications(), how, thing) or "There are no notifications in the list."
	raise ToolError(NO_CLIPBOARD)
