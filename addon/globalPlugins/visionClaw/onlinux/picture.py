# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - pictures of the screen and of the clipboard, as PIL images. In an X11 session the screen is read
# through Linda's own function (linuxPlatform.screenBitmap), from any thread. Linda's screen curtain does not change what is
# read there: it turns the monitors dark, not the picture the X server holds. In a Wayland session the desktop's portal
# gives the picture, and the desktop itself asks the user which screen may be seen.

import io
import subprocess
import threading

from ..claw import debuglog, host
from . import x11

CLIPBOARD_SECONDS = 5
# A picture on the clipboard larger than this is not read.
CLIPBOARD_BYTES = 200 * 2 ** 20
_KINDS = ("image/png", "image/jpeg", "image/bmp", "image/webp", "image/tiff")
_portal = threading.Lock()


class NoPicture(OSError):
	"""The screen could not be read; the message says why, in a whole sentence."""


def screenBox():
	"""(left, top, right, bottom) of the screen, over all monitors."""
	try:
		return x11.screenBox()
	except x11.Unavailable:
		import wx
		width, height = wx.GetDisplaySize()
		return 0, 0, int(width), int(height)


def _fromX(box):
	from PIL import Image
	from linuxPlatform import screenBitmap
	width, height = box[2] - box[0], box[3] - box[1]
	pixels = screenBitmap.ScreenBitmap(width, height).capturePixels(box[0], box[1], width, height)
	return Image.frombuffer("RGB", (width, height), bytes(pixels), "raw", "BGRX", 0, 1)


def _fromPortal(box):
	from PIL import Image
	from linuxPlatform import portalScreenCast
	with _portal:
		found = portalScreenCast.captureDesktop()
	image = Image.frombytes("RGB", (found.GetWidth(), found.GetHeight()), bytes(found.GetData()))
	return image.crop(box) if box is not None else image


def grab(bbox=None):
	"""A picture of the screen, or of bbox (left, top, right, bottom). Raises NoPicture."""
	kind = x11.session()
	try:
		if kind == "x11":
			box = tuple(int(side) for side in (bbox or screenBox()))
			if box[2] <= box[0] or box[3] <= box[1]:
				raise NoPicture("There is nothing to take a picture of there.")
			return _fromX(box)
		if kind == "wayland":
			return _fromPortal(tuple(int(side) for side in bbox) if bbox else None)
	except NoPicture:
		raise
	except Exception as e:
		debuglog.error("picture", "The screen could not be read", e)
		raise NoPicture(f"The screen could not be read: {e}") from e
	raise NoPicture("There is no screen to take a picture of.")


def _output(command, most=CLIPBOARD_BYTES):
	try:
		done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=CLIPBOARD_SECONDS)
	except (OSError, subprocess.SubprocessError):
		return b""
	return done.stdout if done.returncode == 0 and len(done.stdout) <= most else b""


def fromClipboard():
	"""The picture on the clipboard, a list of the paths of copied files, or None: what PIL.ImageGrab.grabclipboard gives
	on Windows. Raises NoPicture where nothing on this computer can read a picture from the clipboard."""
	from PIL import Image
	wayland = x11.session() == "wayland"
	program = host.program("wl-paste" if wayland else "xclip")
	if not program:
		raise NoPicture(f"The program {'wl-paste' if wayland else 'xclip'} is needed to read a picture from the clipboard, and it is "
			"not installed.")

	def read(kind):
		return _output([program, "--no-newline", "--type", kind] if wayland else
			[program, "-selection", "clipboard", "-t", kind, "-o"])

	kinds = _output([program, "--list-types"] if wayland else [program, "-selection", "clipboard", "-t", "TARGETS", "-o"])
	offered = kinds.decode("utf-8", "replace").split()
	for kind in _KINDS:
		if kind in offered:
			data = read(kind)
			if data:
				image = Image.open(io.BytesIO(data))
				image.load()
				return image
	if "text/uri-list" in offered:
		from . import programs
		return [path for path in (programs.fromUri(line) for line in read("text/uri-list").decode("utf-8", "replace").splitlines()) if path]
	return None
