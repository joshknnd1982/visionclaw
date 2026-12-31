# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what psrun.py has Windows do for a program it runs: a job that ends the program with everything it
# started, and reading its output without waiting. A program is started in a session of its own (setsid(2)), so its process
# group has its own number, and ending the group ends what it started; a program that puts itself into another session, as a
# server that goes into the background does, is no longer in it, and is let live, as one is that leaves a job on Windows.

import os
import select
import signal


class Job:
	"""The process group of a program that was started with start_new_session."""

	def __init__(self):
		self.ok, self.group, self.handle = True, 0, None

	def assign(self, process):
		"""Take a program that was just started. Its group has its own number, because it leads a session."""
		self.group = process.pid
		return True

	def end(self, _code=1):
		"""End the program and everything of its group."""
		if not self.group:
			return False
		try:
			os.killpg(self.group, signal.SIGKILL)
			return True
		except (ProcessLookupError, PermissionError):
			return False

	def _others(self):
		"""Whether anything of the group still runs."""
		try:
			os.killpg(self.group, 0)
			return True
		except (ProcessLookupError, PermissionError):
			return False

	def release(self):
		"""Let what the program started live on. Returns whether there is anything."""
		left = bool(self.group) and self._others()
		self.group = 0
		return left

	def close(self):
		self.group = 0


class Pipe:
	"""The read end of a program's output, read only as far as there is something, so that nothing ever waits."""

	def __init__(self, stream):
		self.fd = stream.fileno()
		self.data = bytearray()
		self.closed = False

	def drain(self, room):
		"""Read what is there, at most `room` bytes. Returns how many bytes came."""
		came = 0
		while room > 0 and not self.closed:
			ready, _w, _x = select.select([self.fd], [], [], 0)
			if not ready:
				break
			try:
				piece = os.read(self.fd, min(room, 65536))
			except OSError:
				piece = b""
			if not piece:
				self.closed = True
				break
			self.data += piece
			came += len(piece)
			room -= len(piece)
		return came


def folders():
	"""The folders of programs a session started before the login finished may not have on its PATH, as the registry has
	them on Windows."""
	from ..claw import host
	return [folder for folder in host._folders() if os.path.isdir(folder)]
