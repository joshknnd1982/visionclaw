# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the windows on the screen, asked of the X server in the way every window manager answers
# ("Extended Window Manager Hints", specifications.freedesktop.org/wm-spec): _NET_CLIENT_LIST_STACKING, _NET_ACTIVE_WINDOW,
# _NET_CLOSE_WINDOW, _NET_WM_STATE, _NET_SHOWING_DESKTOP; and WM_CHANGE_STATE of the ICCCM to minimize. A request is sent
# as a pager sends it (source indication 2), because the user asked for it.
#
# In a Wayland session no program may list, move or close the windows of another. There Linda's own objects say what is in
# front, and what needs more says that it cannot be done (Unavailable). Windows of programs that run through Xwayland are
# not all windows, so they are not shown as if they were.

import contextlib
import os
import threading
import time

NORMAL, MINIMIZED, MAXIMIZED = "normal", "minimized", "maximized"
_NOT_PROGRAMS = ("_NET_WM_WINDOW_TYPE_DESKTOP", "_NET_WM_WINDOW_TYPE_DOCK", "_NET_WM_WINDOW_TYPE_SPLASH",
	"_NET_WM_WINDOW_TYPE_TOOLTIP", "_NET_WM_WINDOW_TYPE_NOTIFICATION", "_NET_WM_WINDOW_TYPE_MENU")
_SOURCE_PAGER = 2
_ICONIC_STATE = 3
_REMOVE, _ADD = 0, 1

WAYLAND = ("This is a Wayland session, where no program may see or work the windows of another. It works in an X11 session, "
	"such as Sona's own desktop or MATE.")


class Unavailable(OSError):
	"""The windows cannot be asked for here; the message says why, in a whole sentence."""


_lock = threading.RLock()
_connection = None


def session():
	""""x11", "wayland" or "" where there is no screen."""
	try:
		from linuxPlatform import displayServer
		return displayServer.kind() or ""
	except ImportError:
		if os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_SESSION_TYPE") != "x11":
			return "wayland"
		return "x11" if os.environ.get("DISPLAY") else ""


def available():
	return session() == "x11"


@contextlib.contextmanager
def _server():
	"""The connection to the X server, for one thing at a time. Any failure of it is said as Unavailable."""
	global _connection
	with _lock:
		if not available():
			raise Unavailable(WAYLAND if session() == "wayland" else "There is no screen to ask for windows.")
		try:
			if _connection is None:
				from Xlib import display
				_connection = display.Display()
			yield _connection
		except Unavailable:
			raise
		except Exception as e:
			# A connection that failed once is not used again.
			held, _connection = _connection, None
			with contextlib.suppress(Exception):
				held.close()
			raise Unavailable(f"The X server did not answer: {type(e).__name__}: {e}") from e


def close():
	global _connection
	with _lock:
		held, _connection = _connection, None
		if held is not None:
			with contextlib.suppress(Exception):
				held.close()


def _gone(error):
	from Xlib import error as errors
	return isinstance(error, (errors.BadWindow, errors.BadDrawable))


def _numbers(connection, window, name):
	from Xlib import X
	found = window.get_full_property(connection.intern_atom(name), X.AnyPropertyType)
	return [int(value) for value in found.value] if found is not None else []


def _atoms(connection, window, name):
	return [connection.get_atom_name(value) for value in _numbers(connection, window, name) if value]


def _title(connection, window):
	from Xlib import X
	for name in ("_NET_WM_NAME", "WM_NAME"):
		found = window.get_full_property(connection.intern_atom(name), X.AnyPropertyType)
		if found is not None and found.value:
			value = found.value
			return " ".join((value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)).split())
	return ""


def _send(connection, window, name, data):
	"""Ask the window manager for something, as a client message to the root window."""
	from Xlib import X
	from Xlib.protocol import event
	root = connection.screen().root
	message = event.ClientMessage(window=window, client_type=connection.intern_atom(name), data=(32, (list(data) + [0] * 5)[:5]))
	root.send_event(message, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
	connection.sync()


def _of(connection, ident):
	return connection.create_resource_object("window", int(ident))


def screenBox():
	"""(left, top, right, bottom) of the whole screen, over all monitors."""
	with _server() as connection:
		screen = connection.screen()
		geometry = screen.root.get_geometry()
		return 0, 0, geometry.width, geometry.height


def front():
	"""The number of the window in front, or 0."""
	with _server() as connection:
		found = _numbers(connection, connection.screen().root, "_NET_ACTIVE_WINDOW")
		return found[0] if found else 0


def focus():
	"""The number of the window that gets the keys now, or 0. In most programs it is the window in front itself."""
	with _server() as connection:
		found = connection.get_input_focus().focus
		return int(getattr(found, "id", found) or 0)


def process(ident):
	"""The process a window says it belongs to, or 0. What Linda knows of it is better where it runs: a program in a
	Flatpak names the number it has inside its own box."""
	try:
		from linuxPlatform import x11Windows
		return x11Windows.clientProcessID(int(ident)) or x11Windows.processID(int(ident)) or 0
	except ImportError:
		pass
	with _server() as connection:
		found = _numbers(connection, _of(connection, ident), "_NET_WM_PID")
		return found[0] if found else 0


def names(ident):
	"""The window's WM_CLASS: its instance and class names."""
	with _server() as connection:
		return tuple(str(name) for name in _of(connection, ident).get_wm_class() or ())


def programName(ident):
	"""The name of the program a window belongs to, as Linda names it, or by the window's own class."""
	pid = process(ident)
	if pid:
		try:
			import appModuleHandler
			name = appModuleHandler.getAppNameFromProcessID(pid)
			if name:
				return name
		except Exception:
			pass
	found = names(ident)
	return (found[-1] if found else "").lower()


def box(ident):
	"""(left, top, right, bottom) of a window on the screen, or None where it is gone."""
	with _server() as connection:
		try:
			window = _of(connection, ident)
			geometry = window.get_geometry()
			origin = window.translate_coords(connection.screen().root, 0, 0)
		except Exception as e:
			if _gone(e):
				return None
			raise
		# translate_coords gives where the root's corner is, seen from the window.
		left, top = -origin.x, -origin.y
		return left, top, left + geometry.width, top + geometry.height


def exists(ident):
	with _server() as connection:
		try:
			_of(connection, ident).get_attributes()
			return True
		except Exception as e:
			if _gone(e):
				return False
			raise


def shown(ident):
	"""How a window is shown now: "minimized", "maximized", "normal", or None where it is gone."""
	with _server() as connection:
		if int(ident) not in _listed(connection):
			return None
		states = _atoms(connection, _of(connection, ident), "_NET_WM_STATE")
	if "_NET_WM_STATE_HIDDEN" in states:
		return MINIMIZED
	return MAXIMIZED if {"_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ"} <= set(states) else NORMAL


def _listed(connection):
	root = connection.screen().root
	return _numbers(connection, root, "_NET_CLIENT_LIST_STACKING") or _numbers(connection, root, "_NET_CLIENT_LIST")


def windows(most=60):
	"""The windows the user can switch to, the one in front first and then from the top down: (number, title, minimized)."""
	found = []
	with _server() as connection:
		active = (_numbers(connection, connection.screen().root, "_NET_ACTIVE_WINDOW") or [0])[0]
		for ident in reversed(_listed(connection)):
			try:
				window = _of(connection, ident)
				kinds = _atoms(connection, window, "_NET_WM_WINDOW_TYPE")
				states = _atoms(connection, window, "_NET_WM_STATE")
				title = _title(connection, window)
			except Exception as e:
				if _gone(e):
					continue
				raise
			if not title or (kinds and kinds[0] in _NOT_PROGRAMS) or "_NET_WM_STATE_SKIP_TASKBAR" in states:
				continue
			found.append((ident, title, "_NET_WM_STATE_HIDDEN" in states))
			if len(found) >= most:
				break
	found.sort(key=lambda window: window[0] != active)
	return found, active


def ofTitle(title):
	"""The number of the window of this title that Linda itself has open, such as VisionClaw's chat, or 0."""
	return next((ident for ident, said, _minimized in windows()[0] if said == " ".join(str(title).split()) and process(ident) == os.getpid()), 0)


def _until(check, seconds):
	end = time.monotonic() + seconds
	while True:
		if check():
			return True
		if time.monotonic() >= end:
			return False
		time.sleep(0.05)


def bringToFront(ident, seconds=1.5):
	"""Bring a window to the front, out of being minimized too. Returns whether the window manager did."""
	with _server() as connection:
		current = (_numbers(connection, connection.screen().root, "_NET_ACTIVE_WINDOW") or [0])[0]
		_send(connection, _of(connection, ident), "_NET_ACTIVE_WINDOW", [_SOURCE_PAGER, 0, current])
	return _until(lambda: front() == int(ident), seconds)


def askToClose(ident, seconds=2.0):
	"""Ask a window to close, as its close button does, so that it can still ask about unsaved work. Returns whether it is
	gone soon after."""
	with _server() as connection:
		_send(connection, _of(connection, ident), "_NET_CLOSE_WINDOW", [0, _SOURCE_PAGER])

	def gone():
		with _server() as connection:
			return int(ident) not in _listed(connection)
	return _until(gone, seconds)


def show(ident, how):
	"""Show a window minimized, maximized or as it usually is."""
	with _server() as connection:
		window = _of(connection, ident)
		vertical, horizontal = (connection.intern_atom(name) for name in (
			"_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ"))
		if how == MINIMIZED:
			_send(connection, window, "WM_CHANGE_STATE", [_ICONIC_STATE])
		elif how == MAXIMIZED:
			_send(connection, window, "_NET_WM_STATE", [_ADD, vertical, horizontal, _SOURCE_PAGER])
	if how == NORMAL:
		if shown(ident) == MINIMIZED:
			bringToFront(ident)
		else:
			with _server() as connection:
				_send(connection, _of(connection, ident), "_NET_WM_STATE", [_REMOVE, vertical, horizontal, _SOURCE_PAGER])
	_until(lambda: shown(ident) in (how, None), 1.0)


def showDesktop(seconds=1.5):
	"""Minimize everything, so that the desktop is in front. Returns whether the window manager says so."""
	with _server() as connection:
		_send(connection, connection.screen().root, "_NET_SHOWING_DESKTOP", [1])

	def showing():
		with _server() as connection:
			return (_numbers(connection, connection.screen().root, "_NET_SHOWING_DESKTOP") or [0])[0] == 1
	return _until(showing, seconds)


def idleSeconds():
	"""How long nothing was typed and the mouse was not moved, from the X server's screen saver extension
	(MIT-SCREEN-SAVER); 0 where it does not say, so that nothing is taken for a pause that is none."""
	try:
		with _server() as connection:
			from Xlib.ext import screensaver  # noqa: F401
			if not connection.has_extension("MIT-SCREEN-SAVER"):
				return 0.0
			return connection.screen().root.screensaver_query_info().idle / 1000
	except (OSError, ImportError):
		return 0.0


def fullScreen():
	"""Whether the window in front has the whole screen, such as a game or a film."""
	try:
		with _server() as connection:
			active = (_numbers(connection, connection.screen().root, "_NET_ACTIVE_WINDOW") or [0])[0]
			return bool(active) and "_NET_WM_STATE_FULLSCREEN" in _atoms(connection, _of(connection, active), "_NET_WM_STATE")
	except OSError:
		return False
