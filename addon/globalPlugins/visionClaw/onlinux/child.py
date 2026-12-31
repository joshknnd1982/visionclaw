# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - programs that end with Linda, whatever way Linda ends (guard.py says how). What start() gives is a
# subprocess.Popen like any other: kill() ends the guard, and the guard's end ends the program it watches.

import os
import subprocess
import sys

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard.py")
# As "below normal" on Windows: the processor goes first to Linda, its speech and the user's programs.
BELOW_NORMAL = 5


class Guarded(subprocess.Popen):
	"""A program behind the guard."""

	def kill(self):
		"""End the program. The guard is told by the end of its pipe, so that it ends the program itself and waits for it;
		it is killed only where it does not: the kernel then ends the program (PR_SET_PDEATHSIG)."""
		if self.stdin is not None and not self.stdin.closed:
			try:
				self.stdin.close()
			except OSError:
				pass
			try:
				subprocess.Popen.wait(self, timeout=3)
				return
			except subprocess.TimeoutExpired:
				pass
		super().kill()

	terminate = kill


def start(command, niceness=BELOW_NORMAL, **options):
	"""Start a program that ends with Linda. options: as subprocess.Popen takes them, except stdin."""
	options.pop("stdin", None)
	options.pop("creationflags", None)
	return Guarded([sys.executable, "-I", "-B", GUARD, str(int(niceness))] + list(command), stdin=subprocess.PIPE, start_new_session=True, **options)
