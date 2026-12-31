# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - Goose, where the system's own packages bring it: where its programs and its settings are, and what
# in a command points beyond a project folder there (claw/goose.py asks these).
#
# Read on 2026-12-30 in Goose's own source, crates/goose/src/config/paths.rs: its settings are in the folder config of
# GOOSE_PATH_ROOT where that is set, else in $XDG_CONFIG_HOME/goose, or ~/.config/goose.

import os
import re

from ..claw import host

# The names the desktop window's program goes by in packages.
_DESKTOP = ("goose-desktop", "Goose", "goose-ui")

DESKTOP = "In Sona Manager, All Software, look for Goose. What VisionClaw does with Goose needs no such window."
# Said before Nix's own question for Goose.
WHOSE = "It is the Goose of its makers, as NixOS packages it; VisionClaw tells it with every task that its programs are for somebody who uses a screen reader."
BROKEN = "In Sona Manager, Installed Programs, look for it, or have whoever looks after this computer update the system. Nothing was downloaded."
UPDATES = ("Goose came with the system's own packages, and a newer one comes the same way: when the system is updated. VisionClaw downloads no program "
	"for this system.")


def program():
	return host.program("goose")


def desktop():
	return next((path for path in map(host.program, _DESKTOP) if path), "")


def configFolder(environ=None):
	environ = environ or os.environ
	root = environ.get("GOOSE_PATH_ROOT") or ""
	if os.path.isabs(root):
		return os.path.join(root, "config")
	base = environ.get("XDG_CONFIG_HOME") or ""
	return os.path.join(base if os.path.isabs(base) else os.path.join(os.path.expanduser("~"), ".config"), "goose")


# --- What a command reaches (claw/goose.reaches) ---
#
# Beside what claw/goose.py knows of every system. Words to look for, not a reading of the command: whatever deletes for
# good, installs, changes the system, its services or its settings, stops another program, goes online or presses keys is
# asked about, also where the user lets Goose run its commands by itself.
LASTING = re.compile(
	r"(?<![\w.-])(?:sudo|doas|pkexec|eval|base64\s+(?:-[a-z]*d[a-z]*|--decode)|xxd\s+-r\S*|su(?=\s+(?:-|\w))|systemctl|loginctl|service(?=\s+\w)|systemd-run|journalctl(?=[^\n]*--(?:vacuum|rotate|flush))|hostnamectl|timedatectl|localectl|"
	r"nix(?:-[a-z]+(?:-[a-z]+)*)?|nixos-[a-z-]+|home-manager|sona|flatpak|snap|apt(?:-get|-key)?|aptitude|dpkg|dnf|yum|rpm|pacman|yay|paru|zypper|emerge|apk|pipx|"
	r"kill|pkill|killall5?|xkill|fuser(?=[^\n]*\s-[a-z]*k)|chmod|chown|chgrp|chattr|setfacl|crontab|at(?=\s+(?:now|\d|-))|gsettings|dconf|xfconf-query|kwriteconfig\d*|"
	r"gio\s+(?:trash|remove|move|copy|mount|set|open|launch)|trash(?:-[a-z]+)?|truncate|ln|mkfs\S*|fdisk|sfdisk|cfdisk|gdisk|sgdisk|parted|wipefs|blkdiscard|losetup|cryptsetup|"
	r"swapon|swapoff|u?mount|udisksctl|poweroff|reboot|halt|nmcli|rfkill|bluetoothctl|iptables|nft|ip\s+(?:link|addr|route)\s+(?:add|del|set|flush)|sysctl|modprobe|rmmod|insmod|"
	r"passwd|chpasswd|useradd|usermod|userdel|groupadd|groupmod|groupdel|chsh|visudo|docker|podman|gpg|ssh-(?:keygen|add|copy-id)|"
	r"nc|ncat|netcat|socat|telnet|ftp|lftp|aria2c|wpctl\s+set\S*|pactl\s+(?:set|load|unload|move)\S*|amixer|alsactl|xrandr|xset|xrdb|xdg-(?:open|mime|settings)|"
	r"xclip|xsel|wl-copy|notify-send|spd-say|mail|sendmail|msmtp)(?![\w-])|\s-delete\b|(?<!\d)>{1,2}\s*/(?!dev/null\b)", re.IGNORECASE)
HANDS = re.compile(r"(?<![\w.-])(?:xdotool|ydotool|dotool|wtype|xte|xvkbd|wmctrl|evemu-[a-z]+|uinput|python-xlib|Xlib)(?![\w-])", re.IGNORECASE)
HOMES = re.compile(
	r"(?<![\w/])~(?=[\w/\s\"';&|)]|$)|\$\{?(?:HOME|OLDPWD|TMPDIR|USER|LOGNAME|XDG_[A-Z_]+)\b|(?<![\w.-])cd\s*(?=$|[;&|\n])|(?<![\w.-])cd\s+-(?=\s|$|[;&|])")
# A slash alone is the whole computer, as in "cd / && ls"; also in a division, which is then asked about too.
_START = r"(?:(?<![\w/.:~$}*?<-])/(?=[\w.@+~*?\s;&|)\"'\[{-]|$)|(?<=\s-[A-Za-z])/(?=[\w.@+~-])|(?<![\w.])\.\.(?![\w.]))"
PLACE = re.compile(rf"\"(?P<double>{_START}[^\"]*)\"|'(?P<single>{_START}[^']*)'|(?P<bare>{_START}[^\s\"'|;<>&),]*)")
# Where only programs are, which a command may name by their whole path to run them; and the place that keeps nothing.
_PROGRAMS = re.compile(r"^(?:/nix/store/[^/]+/(?:s?bin|libexec)/|/run/current-system/sw/bin/|/usr/(?:local/)?bin/|/bin/|/etc/profiles/per-user/[^/]+/bin/)[\w.+-]+$|^/dev/(?:null|stdin|stdout|stderr)$")


def runsOnly(path):
	return bool(_PROGRAMS.match(path)) and ".." not in path
