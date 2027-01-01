# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what does the job of a command-line tool there, for the table in claw/psalike.py, which names PowerShell's
# commands and the programs of Windows. Named here are VisionClaw's own tool and programs of Linux; each of those is said only
# where it is on this computer (psalike._has), so the lists may hold more than there is.

import difflib
import os

from ..claw import host

_ASKS = "VisionClaw asks you before it runs it"
# {family: ((name, or "" for VisionClaw's own tool; whether it does the same job; what it does and how it differs), ...)}
LIKE = {
	"grep": (
		("", True, "finds the lines that hold a word or phrase in a file or in the files of a folder; it takes plain words, not patterns."),
		("grep", True, "searches text in files and gives the lines that match."),
		("rg", True, "searches the files of a folder and of all folders below it, and is quicker than grep with many files."),
		("git", False, "searches the files of a project that is kept with it, as git grep.")),
	"find": (
		("", True, "finds the files of a folder by name or kind, the newest and the largest."),
		("find", True, "finds files and folders by name, age, size and much else."),
		("fd", True, "finds files and folders by name; its words are fewer than those of find."),
		("locate", False, "finds files by name in a list the system makes from time to time, so that a new file may not be in it.")),
	"sed": (
		("sed", True, "changes text as it passes through, most often replacing one text with another."),
		("perl", True, "replaces text too; its patterns can do more, and are written a little differently."),
		("tr", False, "replaces or takes out single characters.")),
	"awk": (
		("", False, "reads the rows of a CSV file and says them column by column."),
		("awk", True, "takes lines apart into columns and works with them."),
		("cut", False, "takes columns out of each line.")),
	"head": (("", True, "reads the first lines of a file."), ("head", True, "gives the first lines of a file."), ("sed", False, "can give any lines of a file by their numbers.")),
	"tail": (("", True, "reads the last lines of a file."), ("tail", True, "gives the last lines of a file, and can go on with each line that is added."), ("tac", False, "gives all lines of a file, the last one first.")),
	"wc": (("", True, "counts the lines, words and characters of a file."), ("wc", True, "counts the lines, words and bytes of a file.")),
	"sort": (("", True, "gives the lines of a file in order."), ("sort", True, "puts lines in order, by letters, numbers or a column.")),
	"uniq": (("uniq", True, "leaves out lines that repeat right after one another, or counts them."), ("sort", False, "can put lines in order and keep each only once.")),
	"cat": (("", True, "reads a file's lines, a part at a time."), ("cat", True, "writes out what is in a file."), ("bat", True, "writes out what is in a file, with the number of each line.")),
	"diff": (("", True, "says which lines two text files do not share."), ("diff", True, "says how two files differ, line by line."), ("cmp", False, "says at which byte two files begin to differ.")),
	"xargs": (("xargs", True, "runs a command once for each thing it is handed."), ("find", False, "can run a command once for each file it finds.")),
	"tee": (("tee", True, f"writes what passes through into a file and passes it on. Writing a file is a change, so {_ASKS}."),),
	"touch": (("touch", True, f"makes an empty file, or sets a file's date to now. That is a change, so {_ASKS}."),),
	"du": (("", True, "adds up the sizes of the files in a folder and the folders below it."), ("du", True, "says how much room each folder takes."), ("ncdu", True, "says how much room each folder takes, in a window of text to move about in.")),
	"df": (("df", True, "says how much room is free on each drive."), ("lsblk", False, "lists the drives and their parts, with their sizes."), ("findmnt", False, "says which drive is at which folder.")),
	"ps": (("ps", True, "lists the programs that are running, once."), ("top", True, "lists the running programs that use the most, again and again until it is ended."), ("pgrep", False, "finds running programs by a part of their name.")),
	"kill": (("kill", True, f"ends a program by its number; {_ASKS}, and VisionClaw never ends Linda."), ("pkill", True, f"ends programs by their name; {_ASKS}.")),
	"which": (("which", True, "says where a command is."), ("whereis", True, "says where a command and its help are.")),
	"env": (("env", True, "lists the environment variables."), ("printenv", True, "lists the environment variables, or says one of them.")),
	"sha256sum": (
		("", True, "works out a file's SHA256, SHA1, MD5, SHA384 or SHA512 checksum."),
		("sha256sum", True, "works out a file's SHA256 checksum; sha1sum, sha512sum and md5sum work out the others."),
		("openssl", True, "works out a file's checksum by any of these methods, as openssl dgst.")),
	"base64": (("base64", True, "writes data as base64 text and back."), ("openssl", True, "writes data as base64 text and back too.")),
	"jq": (
		("", False, "reads one value out of a JSON file by its name."),
		("jq", True, "reads values out of JSON text, and puts it into another form."),
		("python3", False, "has a part called json.tool, which writes JSON text out with a line for each value.")),
	"tar": (("tar", True, "packs files into an archive and unpacks one."), ("bsdtar", True, "packs and unpacks archives of many kinds, zip files too.")),
	"zip": (
		("", False, "packs a folder into a zip file, after asking you."),
		("zip", True, "packs files into a zip file."), ("unzip", True, "unpacks a zip file."), ("7z", True, "packs and unpacks archives of many kinds."),
		("bsdtar", True, "packs and unpacks archives of many kinds, zip files too."),
		("python3", True, "has a part called zipfile, which packs and unpacks zip files.")),
	"curl": (
		("curl", True, f"fetches something from the internet; {_ASKS}."),
		("wget", True, f"fetches something from the internet into a file; {_ASKS}.")),
	"less": (("", True, "reads a file's lines a part at a time, which is what a pager is for when you listen."), ("less", True, "shows a long text a screenful at a time, forwards and back."), ("more", True, "shows a long text a screenful at a time.")),
	"man": (("man", True, "shows the help of a command."), ("info", True, "shows the longer help some commands have."), ("tldr", False, "shows a few examples of how a command is used.")),
	"uname": (("uname", True, "says which kernel this is."), ("hostnamectl", True, "says which system and kernel this is and what kind of computer.")),
	"ls": (("", True, "lists what is in a folder, with sizes and dates."), ("ls", True, "lists what is in a folder."), ("tree", True, "lists what is in a folder and in the folders below it."), ("find", False, "lists everything in a folder and the folders below it.")),
	"cp": (("cp", True, f"copies files; {_ASKS}."), ("rsync", True, f"copies files and leaves out those that are there already; {_ASKS}.")),
	"mv": (("mv", True, f"moves or renames files; {_ASKS}."), ("rename", False, f"renames many files by a rule; {_ASKS}.")),
	"rm": (("gio", True, f"moves files to the trash, as gio trash, from where they can be brought back; {_ASKS}."),),
	"mkdir": (("", True, "makes a folder, after asking you."), ("mkdir", True, f"makes a folder; {_ASKS}.")),
	"pwd": (("pwd", True, "says which folder a command works in."),),
	"echo": (("echo", True, "writes out a text."), ("printf", True, "writes out a text in a form you give.")),
	"date": (("date", True, "says the date and time, in any form."), ("timedatectl", True, "says the date, the time and the time zone.")),
	"sleep": (("sleep", True, "waits for a number of seconds."),),
	"whoami": (("whoami", True, "says which user is signed in."), ("id", True, "says which user is signed in and which groups they are in.")),
	"hostname": (("hostname", True, "says the computer's name."), ("hostnamectl", True, "says the computer's name, its system and what kind of computer it is."), ("uname", False, "says the computer's name too, as uname -n.")),
	"cut": (("cut", True, "takes columns out of each line."), ("tr", True, "replaces or takes out single characters."), ("awk", False, "takes lines apart into columns and works with them.")),
	"basename": (("basename", True, "gives the file name of a path."), ("dirname", True, "gives the folder of a path.")),
	"realpath": (("realpath", True, "writes a path out in full, with every link followed."), ("readlink", True, "says where a link leads.")),
	"stat": (("", True, "says a file's size and dates."), ("stat", True, "says a file's size, dates, owner and rights."), ("file", False, "says what kind of file it is, by what is in it.")),
	"seq": (("seq", True, "counts from one number to another."),),
}
NONE = {
	"rm": "VisionClaw deletes nothing for good. Ask it in plain words to delete a file, and it moves the file to the trash after asking you.",
	"curl": "To open a web address, ask VisionClaw to open it, and it is handed to your own browser.",
}


def fit(families, Like, own, program):
	"""The table in claw/psalike.py as it is on Linux."""
	for name, family in families.items():
		family["like"] = tuple(Like(tool or "VisionClaw's own tool", program if tool else own, same, says) for tool, same, says in LIKE[name])
		family["none"] = NONE.get(name, "")


def near(name, most, cutoff):
	"""The programs of this computer whose names are written nearly like this one, the nearest first."""
	found = set()
	for folder in dict.fromkeys(os.environ.get("PATH", "").split(os.pathsep) + list(host._folders())):
		try:
			found.update(one for one in os.listdir(folder) if not one.startswith("."))
		except OSError:
			continue
	return difflib.get_close_matches(name, sorted(found - {name}), n=most, cutoff=cutoff) if name else []
