# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - reading a game controller, in the place of Windows' XInput and its older joystick interface. The
# kernel's joystick interface (Documentation/input/joydev/joystick-api.rst, linux/joystick.h) gives every controller as
# /dev/input/js0, js1 and so on, which the person at the computer may read. The short buzzes go through the controller's
# event device (Documentation/input/ff.rst, linux/input.h). Reading a controller sends nothing anywhere.

import array
import glob
import importlib
import os
import struct
import threading
import time

from ..claw import debuglog, gamepad

PATHS = "/dev/input/js*"
_EVENT = struct.Struct("=IhBB")  # when, how far, a button or a stick, and which one
_BUTTON, _AXIS, _FIRST = 0x01, 0x02, 0x80
_MOST_EVENTS = 64

# The numbers of the buttons and sticks as the kernel names them (linux/input-event-codes.h).
_NAMES = {
	0x130: gamepad.A, 0x131: gamepad.B, 0x133: gamepad.X, 0x134: gamepad.Y, 0x136: gamepad.LB, 0x137: gamepad.RB, 0x138: gamepad.LT, 0x139: gamepad.RT,
	0x13A: gamepad.BACK, 0x13B: gamepad.START, 0x13D: gamepad.LS, 0x13E: gamepad.RS,
	0x220: gamepad.UP, 0x221: gamepad.DOWN, 0x222: gamepad.LEFT, 0x223: gamepad.RIGHT,
}
# An older or unknown controller only numbers its buttons, from 0x120 on: the same places as on Windows.
_NAMES.update({0x120 + number - 1: name for number, name in gamepad.JOYSTICK_BUTTONS.items()})
_LX, _LY, _Z, _RX, _RY, _RZ, _GAS, _BRAKE, _HAT_X, _HAT_Y = 0, 1, 2, 3, 4, 5, 9, 10, 16, 17
# How an Xbox controller gives them, for one that does not say.
_USUAL_BUTTONS = (0x130, 0x131, 0x133, 0x134, 0x136, 0x137, 0x13A, 0x13B, 0x13C, 0x13D, 0x13E)
_USUAL_AXES = (_LX, _LY, _Z, _RX, _RY, _RZ, _HAT_X, _HAT_Y)
# Sony's and Nintendo's name the upper and the left of the four buttons by their place, Microsoft's by their letter.
_BY_PLACE = ("sony", "playstation", "dualsense", "dualshock", "nintendo", "pro controller", "joy-con")


def _ioctl(fd, request, data):
	return importlib.import_module("fcntl").ioctl(fd, request, data, True)  # a module that only Linux has


def _ask(fd, number, size):
	"""One question to the kernel about a controller: the bytes it answers, or None where it has none."""
	answer = array.array("B", bytes(size))
	try:
		_ioctl(fd, 0x80000000 | size << 16 | ord("j") << 8 | number, answer)
	except OSError:
		return None
	return answer.tobytes()


class Pad:
	"""One controller that is open for reading."""

	def __init__(self, path):
		self.path = path
		self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
		name = _ask(self.fd, 0x13, 128)
		self.name = " ".join((name or b"").split(b"\0")[0].decode("utf-8", "replace").split())
		buttons, axes = _ask(self.fd, 0x12, 1), _ask(self.fd, 0x11, 1)
		buttonMap, axisMap = _ask(self.fd, 0x34, 1024), _ask(self.fd, 0x32, 64)
		self.buttonCodes = struct.unpack("=512H", buttonMap)[:buttons[0]] if buttonMap and buttons else _USUAL_BUTTONS
		self.axisCodes = tuple(axisMap)[:axes[0]] if axisMap and axes else _USUAL_AXES
		# The kernel also gives a tablet or the mouse of a virtual computer as a joystick: only what has a controller's buttons is one.
		self.controller = any(0x120 <= code < 0x140 or 0x220 <= code < 0x224 or 0x2C0 <= code < 0x2E8 for code in self.buttonCodes)
		self.byPlace = any(word in self.name.lower() for word in _BY_PLACE)
		self.pressed, self.axes = set(), {}

	def close(self):
		try:
			os.close(self.fd)
		except OSError:
			pass

	def _nameOf(self, code):
		name = _NAMES.get(code)
		if self.byPlace and code in (0x133, 0x134):
			return gamepad.Y if code == 0x133 else gamepad.X
		return name

	def read(self):
		"""What the controller does now. Raises OSError when it is gone."""
		while True:
			try:
				data = os.read(self.fd, _EVENT.size * _MOST_EVENTS)
			except BlockingIOError:
				break
			if not data:
				break
			for start in range(0, len(data) - _EVENT.size + 1, _EVENT.size):
				_when, value, kind, number = _EVENT.unpack_from(data, start)
				kind &= ~_FIRST
				if kind == _BUTTON and number < len(self.buttonCodes):
					(self.pressed.add if value else self.pressed.discard)(self.buttonCodes[number])
				elif kind == _AXIS and number < len(self.axisCodes):
					self.axes[self.axisCodes[number]] = max(-1.0, value / 32767)
			if len(data) < _EVENT.size * _MOST_EVENTS:
				break
		return self.state()

	def state(self):
		"""The controller as claw/gamepad.py takes it. The triggers lie on the sticks' third and sixth ways, or on those of a car's pedals; a controller
		whose right stick lies on the third and sixth has its triggers only as buttons."""
		names = {name for name in map(self._nameOf, self.pressed) if name}
		axes, there = self.axes, set(self.axisCodes)
		pulled = lambda code: (axes.get(code, -1.0) + 1) / 2  # noqa: E731
		if _GAS in there and _BRAKE in there:
			left, right, rx, ry = pulled(_BRAKE), pulled(_GAS), *((_Z, _RZ) if _RX not in there else (_RX, _RY))
		elif _RX in there and _RY in there:
			left, right, rx, ry = pulled(_Z) if _Z in there else None, pulled(_RZ) if _RZ in there else None, _RX, _RY
		else:
			left = right = None
			rx, ry = _Z, _RZ
		for code, less, more in ((_HAT_X, gamepad.LEFT, gamepad.RIGHT), (_HAT_Y, gamepad.UP, gamepad.DOWN)):
			at = axes.get(code, 0.0)
			if abs(at) > 0.5:
				names.add(less if at < 0 else more)
		return gamepad.State(
			frozenset(names), axes.get(_LX, 0.0), axes.get(_LY, 0.0), axes.get(rx, 0.0), axes.get(ry, 0.0),
			left if left is not None else float(gamepad.LT in names), right if right is not None else float(gamepad.RT in names))


_lock = threading.RLock()
_open = None


def find():
	"""The first controller as (kind, path, name), open for reading from now on, or None."""
	global _open
	with _lock:
		for path in sorted(glob.glob(PATHS), key=lambda one: (len(one), one)):
			if _open is None or _open.path != path:
				try:
					pad = Pad(path)
				except OSError as e:
					debuglog.log("computer", f"The controller {path} could not be opened: {e}")
					continue
				if not pad.controller:
					pad.close()
					continue
				close()
				_open = pad
			return gamepad.LINUX, path, _open.name
		return None


def read(path):
	"""What the controller find() gave does now, or None when it is gone."""
	with _lock:
		if _open is None or _open.path != path:
			return None
		try:
			return _open.read()
		except OSError:
			close()
			return None


def close():
	global _open, _effect
	with _lock:
		if _open is not None:
			_open.close()
		_open = None
		if _effect is not None:
			try:
				os.close(_effect[1])
			except OSError:
				pass
		_effect = None


# --- The short buzzes ---

_RUMBLE, _FORCE = 0x50, 0x15
_SEND_EFFECT = 0x40304580  # EVIOCSFF: 48 bytes, struct ff_effect on a 64-bit computer
_effect = None  # (path of the controller, its event device or -1, the number of the effect)


def _motors(path):
	"""The event device of a controller that can buzz, open for writing, or -1."""
	for found in glob.glob(f"/sys/class/input/{os.path.basename(path)}/device/event*"):
		try:
			return os.open("/dev/input/" + os.path.basename(found), os.O_RDWR | os.O_NONBLOCK)
		except OSError:
			continue
	return -1


def vibrate(path, left, right):
	"""Turn the two motors on, from 0 to 1 each, or off. Nothing depends on them, and a controller without any is left alone."""
	global _effect
	with _lock:
		if _effect is None or _effect[0] != path:
			if not (left or right):
				return
			_effect = (path, _motors(path), -1)
		_path, fd, number = _effect
		if fd < 0:
			return
		on = bool(left or right)
		try:
			if on:
				data = bytearray(struct.pack("=HhHHHHH2xHH28x", _RUMBLE, number, 0, 0, 0, 500, 0, int(left * 65535), int(right * 65535)))
				_ioctl(fd, _SEND_EFFECT, data)
				number = struct.unpack_from("=h", data, 2)[0]
				_effect = (path, fd, number)
			if number >= 0:
				now = time.time()
				os.write(fd, struct.pack("@llHHi", int(now), 0, _FORCE, number, int(on)))
		except OSError as e:
			debuglog.log("computer", f"The controller has no motors VisionClaw can use: {e}")
			os.close(fd)
			_effect = (path, -1, -1)
