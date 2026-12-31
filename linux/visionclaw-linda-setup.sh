#!/usr/bin/env bash
# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# Puts VisionClaw into the add-ons of Linda, the screen reader of Sona Linux, for the user who runs it, updates it, or takes
# it out again. Everything it says is one plain line after another, so that Linda reads it in a terminal.
#
# A copy it made has a mark in it (the file .visionclaw-linda-setup). A copy without that mark was put there by something
# else, by Sona Manager or by hand: it is replaced only after a yes, and it is kept, not deleted.
set -euo pipefail

addon='@addon@'
version='@version@'
store='@out@'
mark=.visionclaw-linda-setup

config=${XDG_CONFIG_HOME:-}
[[ $config == /* ]] || config=$HOME/.config
data=${XDG_DATA_HOME:-}
[[ $data == /* ]] || data=$HOME/.local/share
folder=$config/linda/addons
target=$folder/visionClaw
root=$data/visionclaw/nix-package

usage() {
	cat <<END
visionclaw-linda-setup: VisionClaw $version for the screen reader Linda.

Without an option it installs VisionClaw for you, or updates the copy it installed before.
  --remove   take VisionClaw out of Linda again; your models, settings and skills stay
  --status   say whether VisionClaw is installed for you, and which version
  --yes      answer its question with yes
  --wait     wait for Enter at the end
  --help     this text
END
}

say() { printf '%s\n' "$*"; }

action=install yes=0 wait=0
for option in "$@"; do
	case $option in
		--remove) action=remove ;;
		--status) action=status ;;
		--yes) yes=1 ;;
		--wait) wait=1 ;;
		--help | -h) usage; exit 0 ;;
		*) say "There is no option $option."; usage; exit 2 ;;
	esac
done

finish() {
	if ((wait)); then
		read -r -p "Press Enter to close. " _ || true
	fi
	exit "$1"
}

# A yes in words. Nothing else is one, and where nobody can answer it is a no.
agreed() {
	if ((yes)); then
		return 0
	fi
	local answer=
	read -r -p "$1 Type yes and press Enter, or only press Enter for no: " answer || true
	[[ ${answer,,} == yes || ${answer,,} == y ]]
}

there() { [[ -e $target || -L $target ]]; }
ours() { [[ -d $target && ! -L $target && -f $target/$mark ]]; }
versionOf() {
	local found
	found=$(sed -n 's/^version *= *//p' "$1/manifest.ini" 2>/dev/null | head -n 1) || true
	printf '%s' "${found:-of an unknown version}"
}

if [[ $(id -u) == 0 ]]; then
	say "Run this as yourself and not as the administrator, without sudo: add-ons belong to one user."
	finish 1
fi

case $action in
	status)
		if ! there; then
			say "VisionClaw is not installed in Linda for you. This package has version $version. To install it, run: visionclaw-linda-setup"
		elif ours; then
			say "VisionClaw $(versionOf "$target") is installed in Linda for you by this command. This package has version $version."
		else
			say "VisionClaw $(versionOf "$target") is installed in Linda for you, but not by this command. It is in $target."
		fi
		finish 0
		;;
	remove)
		if ! there; then
			say "VisionClaw is not installed in Linda for you, so there is nothing to remove."
			finish 0
		fi
		if ! ours; then
			say "The VisionClaw in $target was not installed by this command, so it is not removed. Remove it where it was installed: in Sona Manager, or in Linda's add-on store."
			finish 1
		fi
		if [[ -d $target/data ]]; then
			mkdir -p -- "$data/visionclaw"
			mv -T -- "$target/data" "$data/visionclaw/from-the-add-on-$(date +%Y%m%d-%H%M%S)"
		fi
		rm -rf -- "$target"
		rm -f -- "$root"
		say "VisionClaw was taken out of Linda. It is gone when Linda starts the next time. Your models, settings and skills are still in $data/visionclaw."
		finish 0
		;;
esac

kept=
if there && ! ours; then
	say "There is already a VisionClaw, $(versionOf "$target"), in $target, and this command did not install it."
	if ! agreed "Replace it with version $version? The copy that is there is kept in another folder."; then
		say "Nothing was changed."
		finish 1
	fi
	kept=$data/visionclaw/replaced-$(date +%Y%m%d-%H%M%S)
fi

before=
if ours; then
	before=$(versionOf "$target")
fi
mkdir -p -- "$folder" "$data/visionclaw"
# Made whole beside the add-ons first, and then put in place, so that Linda never finds half of it.
new=$(mktemp -d "$config/linda/visionclaw-new-XXXXXX")
trap 'rm -rf -- "$new"' EXIT
cp -r --no-preserve=mode,ownership,timestamps -- "$addon/." "$new/"
chmod 755 "$new"
printf '%s\n' "$store" >"$new/$mark"
if [[ -n $kept ]]; then
	mv -T -- "$target" "$kept"
elif there; then
	if [[ -d $target/data ]]; then
		mv -T -- "$target/data" "$new/data"
	fi
	rm -rf -- "$target"
fi
mv -T -- "$new" "$target"
# The add-on names programs of this package by their paths. This keeps them there when the system cleans up old packages.
if command -v nix-store >/dev/null 2>&1; then
	nix-store --realise "$store" --add-root "$root" >/dev/null 2>&1 || true
fi

if [[ -n $before && $before == "$version" ]]; then
	say "VisionClaw $version was put into Linda again."
elif [[ -n $before ]]; then
	say "VisionClaw was updated in Linda, from $before to $version."
else
	say "VisionClaw $version was installed in Linda for you."
fi
if [[ -n $kept ]]; then
	say "The copy that was there is now in $kept."
fi
say "Restart Linda to use it: press Linda+Q, choose Restart, and press Enter. Then press Linda+Alt+C and say or type what you want done."
finish 0
