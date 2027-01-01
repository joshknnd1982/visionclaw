# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Writes the hash by which Nix knows one commit of a repository on GitHub, on a computer without Nix.

Sona Manager's list (programs/visionclaw.json in sona-linux/sona-community) wants it beside the commit, as
`nix flake prefetch` prints it:

  python tools/nix_hash.py joshknnd1982/visionclaw <full commit SHA>

It downloads GitHub's archive of that commit, and writes nothing. See "Releasing" in CLAUDE.md.
"""
import base64
import hashlib
import io
import struct
import sys
import tarfile
import urllib.request


def _string(data):
	return struct.pack("<Q", len(data)) + data + b"\0" * (-len(data) % 8)


def _node(add, node):
	"""One file or folder in Nix's own archive format (NAR)."""
	def say(*words):
		for word in words:
			add(_string(word))
	say(b"(", b"type")
	if isinstance(node, dict):
		say(b"directory")
		for name in sorted(node):
			say(b"entry", b"(", b"name", name, b"node")
			_node(add, node[name])
			say(b")")
	elif node[0] == "link":
		say(b"symlink", b"target", node[1])
	else:
		say(b"regular")
		if node[1]:
			say(b"executable", b"")
		say(b"contents", node[2])
	say(b")")


def hashOf(archive):
	"""The hash of what a .tar.gz of GitHub holds, without the folder it puts around it."""
	root = {}
	with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
		for member in tar:
			parts = member.name.encode("utf-8", "surrogateescape").strip(b"/").split(b"/")[1:]
			if not parts:
				continue
			folder = root
			for part in parts[:-1]:
				folder = folder.setdefault(part, {})
			if member.isdir():
				folder.setdefault(parts[-1], {})
			elif member.issym():
				folder[parts[-1]] = ("link", member.linkname.encode("utf-8", "surrogateescape"))
			elif member.isfile():
				folder[parts[-1]] = ("file", bool(member.mode & 0o100), tar.extractfile(member).read())
	digest = hashlib.sha256(_string(b"nix-archive-1"))
	_node(digest.update, root)
	return "sha256-" + base64.b64encode(digest.digest()).decode("ascii")


if __name__ == "__main__":
	if len(sys.argv) != 3:
		sys.exit(__doc__)
	with urllib.request.urlopen(f"https://codeload.github.com/{sys.argv[1]}/tar.gz/{sys.argv[2]}", timeout=300) as answer:
		print(hashOf(answer.read()))
