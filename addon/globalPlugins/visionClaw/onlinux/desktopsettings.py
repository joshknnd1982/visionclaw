# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the settings of the desktop: the look, the keyboard, the mouse and the file manager. The desktops made
# with GTK keep them with GSettings (Gio.Settings), each under its own names; which of them counts is told by the desktop that
# runs (XDG_CURRENT_DESKTOP, sona-desktop.nix). A program's settings are described in its own package, which on NixOS nobody
# else sees, so the description is looked for beside the program too. Nothing is written by itself: whoever changes a setting
# asks first (abilities.py).

import glob
import os
import subprocess

from ..claw import host

SONA, MATE, GNOME = "org.sona.desktop", "org.mate", "org.gnome.desktop"
# Whose package describes them, where the desktop itself does not know: Sona's tools, and the file manager.
_BESIDE = {"org.sona.desktop": ("sona-settings", "sona-manager", "sona"), "org.mate.caja": ("caja",), "org.mate": ("mate-control-center", "marco", "mate-session"),
	"org.gnome.nautilus": ("nautilus",), "org.gnome.desktop": ("gnome-shell", "gsettings")}
NO_KEEPER = "The desktop's settings are kept by dconf, and dconf does not answer here, so a change would be lost at once."


class NoSetting(OSError):
	"""The desktop has no such setting, or it cannot be read; the message says so in a whole sentence."""


def desktop():
	"""SONA, MATE, GNOME, or "" for another desktop."""
	for name in (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower().split(":"):
		if name in ("sona", "lindeck"):
			return SONA
		if name == "mate":
			return MATE
		if name in ("gnome", "unity", "budgie", "ubuntu"):
			return GNOME
	return ""


def _folders(schema):
	for start, names in _BESIDE.items():
		if schema.startswith(start):
			for name in names:
				path = host.program(name)
				if path:
					top = os.path.dirname(os.path.dirname(os.path.realpath(path)))
					yield from sorted(glob.glob(os.path.join(glob.escape(top), "share", "gsettings-schemas", "*", "glib-2.0", "schemas")))
					yield os.path.join(top, "share", "glib-2.0", "schemas")
	yield from sorted(glob.glob("/run/current-system/sw/share/gsettings-schemas/*/glib-2.0/schemas"))


def _described(schema):
	"""What a group of settings consists of (a Gio.SettingsSchema), or None. A group that is described nowhere must not be
	opened: GLib ends the whole program over it."""
	from gi.repository import Gio, GLib
	usual = Gio.SettingsSchemaSource.get_default()
	found = usual.lookup(schema, True) if usual is not None else None
	for folder in () if found is not None else _folders(schema):
		if os.path.isfile(os.path.join(folder, "gschemas.compiled")):
			try:
				found = Gio.SettingsSchemaSource.new_from_directory(folder, usual, False).lookup(schema, True)
			except GLib.Error:
				continue
			if found is not None:
				break
	return found


def _opened(schema, key):
	from gi.repository import Gio
	found = _described(schema)
	if found is None or not found.has_key(key):
		raise NoSetting(f"The desktop has no setting {key} under {schema}.")
	return found, Gio.Settings.new_full(found, None, None)


def has(schema, key):
	try:
		return bool(_opened(schema, key))
	except (NoSetting, ImportError):
		return False


def read(schema, key):
	"""A setting's value, as Python has it."""
	return _opened(schema, key)[1].get_value(key).unpack()


def write(schema, key, value):
	"""Set it, and read it back. Raises NoSetting where the desktop does not keep it."""
	from gi.repository import Gio, GLib, GObject
	found, settings = _opened(schema, key)
	backend = GObject.type_name(settings.get_property("backend").__gtype__).lower()
	asked = (os.environ.get("GSETTINGS_BACKEND") or "").lower()
	if "dconf" not in backend and not (asked and asked in backend):
		raise NoSetting(NO_KEEPER)
	described = found.get_key(key)
	new = GLib.Variant(described.get_value_type().dup_string(), value)
	if not described.range_check(new):
		raise NoSetting(f"The desktop does not take {value} for {key}.")
	if not settings.is_writable(key) or not settings.set_value(key, new):
		raise NoSetting(f"The setting {key} is held by whoever looks after this computer, so it cannot be changed here.")
	Gio.Settings.sync()
	now = read(schema, key)
	if now != new.unpack():
		raise NoSetting(f"The setting {key} was to be {value}, but when it was read again it was {now}.")
	return now


# --- What the settings are called on each desktop ---

# Sona's and MATE's speed of the mouse: -1 is the usual one, 1 slow to 10 fast (sona-settings, speed()).
_LOOKS = {"dark": ("BlackMATE", "mate"), "light": ("Menta", "menta")}


def _theme(name):
	"""Whether a look is installed."""
	places = [os.path.expanduser("~/.themes"), os.path.expanduser("~/.local/share/themes"), "/run/current-system/sw/share/themes"]
	places += [os.path.join(folder, "themes") for folder in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if folder]
	return any(os.path.isdir(os.path.join(place, name)) for place in places)


def look():
	"""(whether the look is dark, or None where the desktop leaves it to each program, the name of the look)."""
	of = desktop()
	if not of:
		raise NoSetting("This desktop does not keep its look where VisionClaw can read it.")
	scheme = ""
	if of != MATE:
		scheme = read(f"{of}.interface", "color-scheme")
	theme = str(read("org.mate.interface" if of == MATE else f"{of}.interface", "gtk-theme"))
	dark = {"prefer-dark": True, "prefer-light": False}.get(scheme)
	if dark is None and (theme.lower().endswith(("-dark", "inverse")) or theme == "BlackMATE"):
		dark = True
	return dark, theme


def lookValues(dark):
	"""[(group, key, value)] that make the desktop dark or light: on the Sona Desktop what its Whole look "Dark" and "Light"
	set (WHOLE_LOOKS in Sona Manager), where those looks are installed."""
	of, (theme, icons) = desktop(), _LOOKS["dark" if dark else "light"]
	scheme = "prefer-dark" if dark else "prefer-light"
	if of == GNOME:
		return [(f"{GNOME}.interface", "color-scheme", scheme)]
	if of == SONA:
		found = [(f"{SONA}.interface", "color-scheme", scheme)]
		if _theme(theme):
			found += [(f"{SONA}.interface", "gtk-theme", theme), (f"{SONA}.interface", "window-theme", theme), (f"{SONA}.interface", "icon-theme", icons)]
		return found
	if of == MATE and _theme(theme):
		found = [("org.mate.interface", "gtk-theme", theme), ("org.mate.interface", "icon-theme", icons), ("org.mate.Marco.general", "theme", theme)]
		return [one for one in found if has(*one[:2])]
	raise NoSetting("This desktop has no dark and light look that VisionClaw can choose. Its own settings may have one.")


def _group(sona, mate, gnome):
	found = {SONA: sona, MATE: mate, GNOME: gnome}.get(desktop())
	if not found:
		raise NoSetting("This desktop does not keep that setting where VisionClaw can reach it. Its own settings may have it.")
	return found


def _xset():
	"""(milliseconds before a key repeats, times a second) as the X server has it, or None."""
	path = host.program("xset")
	if not path:
		return None
	try:
		said = subprocess.run([path, "q"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10).stdout
	except (OSError, subprocess.SubprocessError):
		return None
	words = " ".join(said.split())
	if "auto repeat delay:" not in words:
		return None
	after = words.split("auto repeat delay:", 1)[1].split()
	return (int(after[0]), int(after[3])) if len(after) > 3 and after[0].isdigit() and after[3].isdigit() else None


def repeat():
	"""(whether a held key repeats, milliseconds before it does, times a second)."""
	try:
		group = _group(f"{SONA}.keyboard", "org.mate.peripherals-keyboard", f"{GNOME}.peripherals.keyboard")
		if desktop() == GNOME:
			return read(group, "repeat"), int(read(group, "delay")), round(1000 / max(1, int(read(group, "repeat-interval"))))
		return read(group, "repeat"), int(read(group, "delay")), int(read(group, "rate"))
	except (NoSetting, ImportError):
		found = _xset()
		if found is None:
			raise
		return True, *found


def repeatDelay(milliseconds):
	return [(_group(f"{SONA}.keyboard", "org.mate.peripherals-keyboard", f"{GNOME}.peripherals.keyboard"), "delay", int(milliseconds))]


def repeatRate(times):
	group = _group(f"{SONA}.keyboard", "org.mate.peripherals-keyboard", f"{GNOME}.peripherals.keyboard")
	return [(group, "repeat-interval", max(1, round(1000 / times))) if desktop() == GNOME else (group, "rate", int(times))]


def _mouse():
	return _group(f"{SONA}.mouse", "org.mate.peripherals-mouse", f"{GNOME}.peripherals.mouse")


def mouse():
	"""(whether the buttons are swapped, the speed from 1 to 10, or -1 for the usual one)."""
	group = _mouse()
	if desktop() == GNOME:
		return read(group, "left-handed"), round((float(read(group, "speed")) + 1) * 4.5 + 1)
	return read(group, "left-handed"), float(read(group, "motion-acceleration"))


def buttons(swapped):
	return [(_mouse(), "left-handed", bool(swapped))]


def pointer(speed):
	return [(_mouse(), "speed", (speed - 1) / 4.5 - 1) if desktop() == GNOME else (_mouse(), "motion-acceleration", float(speed))]


def hidden():
	"""(group, key) of the file manager's setting for hidden files, as the first that is here has it."""
	if host.program("sona-files"):
		raise NoSetting("Sona Files, the file manager, keeps no setting for hidden files. Press Control+H in it: that shows or hides them, for the window you are in.")
	for group, key in (("org.mate.caja.preferences", "show-hidden-files"), ("org.gtk.gtk4.Settings.FileChooser", "show-hidden"), ("org.gtk.Settings.FileChooser", "show-hidden")):
		if (host.program("caja") if "caja" in group else host.program("nautilus")) and has(group, key):
			return group, key
	raise NoSetting("The file manager here keeps no setting for hidden files that VisionClaw can reach. In most of them the keys Control+H show and hide those files.")
