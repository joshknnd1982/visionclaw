# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - the program that keeps an eye on one other program for Linda. On Windows a job object ends the engine
# when NVDA ends, however NVDA ends. Linux has nothing like it that works from a thread: prctl's PR_SET_PDEATHSIG "is sent
# when the thread that created the child terminates" (prctl(2)), and the engine is started from threads that end. So Linda
# starts this small program, which has one thread, and it starts the other: with its parent-death signal set, below normal
# priority. It holds the reading end of a pipe from Linda; when Linda closes it, or ends in any way at all, the other program
# is ended too.
#
#   python -I guard.py <priority to add> <command> [argument ...]
#
# It uses nothing but Python itself, writes nothing, and ends with the other program's own exit code.

import ctypes
import os
import select
import signal
import subprocess
import sys

PR_SET_PDEATHSIG = 1
LOOK_SECONDS = 0.25


def main(arguments):
	niceness, command = int(arguments[0]), arguments[1:]
	libc = ctypes.CDLL(None, use_errno=True)
	mine = os.getpid()

	def prepare():
		libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)
		if os.getppid() != mine:
			os._exit(1)  # this program ended before the line above
		if niceness:
			os.nice(niceness)

	child = subprocess.Popen(command, stdin=subprocess.DEVNULL, preexec_fn=prepare)
	for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
		signal.signal(number, lambda *_ignored: child.kill())
	while child.poll() is None:
		ready, _w, _x = select.select([0], [], [], LOOK_SECONDS)
		if ready and not os.read(0, 4096):
			child.kill()
			break
	code = child.wait()
	return code if code >= 0 else 128 - code


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
