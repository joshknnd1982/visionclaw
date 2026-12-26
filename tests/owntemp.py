# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A test gets a temporary folder of its own, which goes when the test ends, whatever it left in it.

On 2026-12-25 the tests had left over 80,000 files and folders, 8 GB, in Windows' folder for temporary files: stand-ins
for model files and data folders that were made with tempfile and never removed. A test imports this module, or
harness, which imports it, and everything it makes with tempfile afterwards, and everything a program it starts makes
there, lands in one folder that is removed.

Only for test_*.py: a live or evaluation script may write a result there for a person to read, and removes its own
folders itself (test_cleanup.py checks that).
"""
import atexit
import os
import shutil
import stat
import sys
import tempfile

# What the folder is called, so that one that a killed test left can be told.
PREFIX = "vc-test-"
# Set to the folder a test was given, so that a test started by a test does not make a second one inside it.
GIVEN = "VC_OWN_TEMP"


def removeTree(folder):
	"""Removes a folder with everything in it, also files marked read only, as git marks its own. What a program that is
	still running holds is left. A link or junction inside is removed without what it leads to."""
	def writable(function, path, _error):
		try:
			os.chmod(path, stat.S_IWRITE)
			function(path)
		except OSError:
			pass

	if sys.version_info >= (3, 12):
		shutil.rmtree(folder, onexc=writable)
	else:
		shutil.rmtree(folder, onerror=writable)


def environment(folder):
	"""The environment for a program whose temporary files go into folder."""
	return dict(os.environ, **{"TEMP": folder, "TMP": folder, GIVEN: folder})


def own():
	"""Gives this process its folder and removes it when the process ends."""
	if os.environ.get(GIVEN) and os.environ.get(GIVEN) == os.environ.get("TEMP"):
		return
	folder = tempfile.mkdtemp(prefix=PREFIX)
	tempfile.tempdir = folder
	os.environ.update({"TEMP": folder, "TMP": folder, GIVEN: folder})
	# Registered first, so it runs after whatever the test itself does when it ends.
	atexit.register(removeTree, folder)


if os.path.basename(sys.argv[0]).startswith("test_"):
	own()
