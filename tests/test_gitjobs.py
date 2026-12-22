# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A way back for a project folder (claw/gitjobs.py), with the git that is on this computer, only in folders this test
makes and deletes. Nothing goes online and nothing is pushed. Skipped where there is no git.

  python tests/test_gitjobs.py
"""
import os
import shutil
import stat
import subprocess
import tempfile

import harness  # noqa: F401
from visionClaw import psrun
from visionClaw.claw import gitjobs

BASE = tempfile.mkdtemp(prefix="visionclaw-git-")
# Temporary files of its own, so that what another test running at the same time makes is not taken for a leftover.
tempfile.tempdir = os.path.join(BASE, "temporary")
os.makedirs(tempfile.tempdir)


def check(condition, message):
	if not condition:
		raise AssertionError(message)


def put(folder, name, data):
	path = os.path.join(folder, name)
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "wb") as f:
		f.write(data)


def everything(folder):
	found = {}
	for root, folders, files in os.walk(folder):
		if ".git" in folders:
			folders.remove(".git")
		for name in files:
			path = os.path.join(root, name)
			with open(path, "rb") as f:
				found[os.path.relpath(path, folder)] = f.read()
	return found


def main(path):
	git = gitjobs.Git(path, psrun.native)
	folder = os.path.join(BASE, "Größe und Garten")
	os.makedirs(folder)
	check(not git.isProject(folder), "no project yet")
	git.init(folder)
	check(git.isProject(folder), "a project now")
	start = git.point(folder, "empty")
	check(not git.changedSince(folder, start), "nothing changed")
	# Bytes of every kind, a .gitattributes that would change line endings and one that names a filter program.
	put(folder, "app.py", b"print('one')\r\nprint('two')\nprint('three')\r\n")
	put(folder, "sub/deep/note \xc3\xa9.txt".encode("latin-1").decode("utf-8"), "caf\u00e9\n".encode("utf-8"))
	put(folder, "picture.bin", bytes(range(256)) * 20)
	put(folder, ".gitattributes", b"* text=auto eol=lf\n*.py filter=evil\n")
	put(folder, ".gitignore", b"ignored.txt\n")
	put(folder, "ignored.txt", b"left alone")
	marker = os.path.join(BASE, "hook-ran")
	hooks = os.path.join(folder, ".git", "hooks")
	os.makedirs(hooks, exist_ok=True)
	for hook in ("pre-commit", "commit-msg", "post-commit", "post-checkout", "reference-transaction", "post-index-change"):
		put(hooks, hook, f"#!/bin/sh\necho ran > '{marker.replace(chr(92), '/')}'\n".encode())
	subprocess.run([path, "config", "filter.evil.clean", f"sh -c \"echo ran > '{marker.replace(chr(92), '/')}'; cat\""], cwd=folder, check=True)
	first = everything(folder)
	one = git.point(folder, "before the first task")
	check(not os.path.exists(marker), "neither a hook nor a filter of the project was run")
	told = git.changedSince(folder, start)
	check(len(told.new) == 5 and not told.changed and not told.gone, told.text())
	check("app.py, 3 lines" in told.text() and told.text().startswith("5 new files: "), told.text())
	# Goose's work: a file changed, one gone, one new in a folder of its own.
	put(folder, "app.py", b"print('one')\r\nprint('2')\nprint('three')\r\nprint('four')\n")
	os.remove(os.path.join(folder, "picture.bin"))
	put(folder, "new/thing.py", b"x = 1\n")
	second = everything(folder)
	told = git.changedSince(folder, one)
	check([item[0] for item in told.new] == ["new/thing.py"] and [item[0] for item in told.gone] == ["picture.bin"], told.text())
	check(told.changed == [("app.py", 2, 1)], told.changed)
	check("1 new file: new/thing.py, 1 line." in told.text() and "1 changed file: app.py, 2 lines in and 1 out." in told.text() and "1 file gone: picture.bin." in told.text(), told.text())
	back, aside = git.restore(folder, one, "what Goose did")
	check(everything(folder) == first, "every byte is as it was, and what git leaves out was not touched")
	check(not os.path.isdir(os.path.join(folder, "new")), "the folder that is empty now is gone")
	check([item[0] for item in back.new] == ["picture.bin"] and [item[0] for item in back.gone] == ["new/thing.py"], back.text())
	git.restore(folder, aside, "what was there")
	check(everything(folder) == second, "and what was undone comes back byte for byte")
	check(not os.path.exists(marker), "still no hook and no filter was run")
	# The user's branch and index are untouched by all of it.
	check(subprocess.run([path, "rev-parse", "--verify", "--quiet", "HEAD"], cwd=folder, capture_output=True).returncode != 0, "no commit was made on the user's branch")
	check(not os.path.exists(os.path.join(folder, ".git", "index")), "the user's own index was not made")
	check(list(git.points(folder).values())[:2] == ["empty", "before the first task"], git.points(folder))
	# Kept on the user's branch, under a name.
	subprocess.run([path, "config", "--unset", "filter.evil.clean"], cwd=folder, check=True)
	check(git.keep(folder, "A greeting\nin two lines", "Test Person") is True, "kept")
	check(subprocess.run([path, "log", "-1", "--format=%s"], cwd=folder, capture_output=True, text=True).stdout.strip() == "A greeting in two lines", "under its name")
	check(not os.path.exists(marker), "the hooks of the project were not run by keeping it")
	check(git.keep(folder, "again") is False, "nothing left to keep")
	check(git.remote(folder) == "", "published nowhere")
	put(folder, ".env", b"KEY=1\n")
	put(folder, "keys/server.pem", b"x\n")
	check(git.secrets(folder) == [".env", "keys/server.pem"], git.secrets(folder))
	for bad in ("", "nonsense", "20200101-000000-1", "../../x"):
		try:
			git.changedSince(folder, bad)
		except gitjobs.GitError:
			continue
		raise AssertionError(f"{bad!r} is no restore point")
	# Points made within one second have names of their own.
	fixed = gitjobs.Git(path, psrun.native, clock=lambda: 1797894475)
	check(fixed.point(folder, "a") != fixed.point(folder, "b"), "two points in one second")
	left = [name for name in os.listdir(tempfile.gettempdir()) if name.startswith(("visionclaw-index-", "visionclaw-restore-"))]
	check(not left, left)
	check(gitjobs.find(isFile=lambda p: p == r"D:\G\cmd\git.exe", registry=[r"D:\G"], environ={"PATH": ""}) == r"D:\G\cmd\git.exe", "from the registry")
	check(gitjobs.find(isFile=lambda p: False, registry=[], environ={"PATH": r"C:\x"}) == "", "none")


def _writable(function, path, _info):
	os.chmod(path, stat.S_IWRITE)
	function(path)


if __name__ == "__main__":
	found = gitjobs.find()
	try:
		if found:
			main(found)
			print("Restore points, what changed, everything put back byte for byte, no hook and no filter run\nOK")
		else:
			print("SKIPPED: there is no git on this computer\nOK")
	finally:
		shutil.rmtree(BASE, onerror=_writable)
