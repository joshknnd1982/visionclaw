# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - a file written safely, and never a temporary file left behind. The owner said on 2026-11-23 that
# VisionClaw "must clean up after itself, never leaving stray markdown or text files behind unless they are
# memories". A safe write makes the new text in a file beside the real one and then puts it in the real one's
# place. Where the writing fails (the disk is full, the folder is gone, a stop arrives, a bug), the file beside it
# must not stay: this takes it away, however the writing ended, and leaves the real file as it was.
# No NVDA imports and no imports of the rest of the package, so that every module may use it.

import contextlib
import os

TEMPORARY = ".tmp"


@contextlib.contextmanager
def atomic(path, suffix=TEMPORARY, mode="w", **options):
	"""Open a file beside path for writing; when the block ends without an error, put it in path's place. Where the
	block or the replacing raises, the file beside it is removed and the error goes on. options are open()'s own
	(encoding, newline)."""
	temporary = path + suffix
	try:
		with open(temporary, mode, **options) as f:
			yield f
		os.replace(temporary, path)
	except BaseException:
		with contextlib.suppress(OSError):
			os.remove(temporary)
		raise


def writeText(path, text, suffix=TEMPORARY, **options):
	"""Write text to path safely."""
	with atomic(path, suffix=suffix, **options) as f:
		f.write(text)
