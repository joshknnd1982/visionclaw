# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw on Linux - what claw/pocket.py and claw/pscheck.py need to know of files there: when a file was made, and the
# places VisionClaw's abilities neither read nor change.

# Parts of a path, in small letters and with a backslash for each slash, as those in claw/psrules.py are written.
SECRET_PARTS = (
	"\\.mozilla\\", "\\.config\\google-chrome", "\\.config\\chromium\\", "\\.config\\microsoft-edge", "\\.config\\vivaldi", "\\.config\\opera",
	"\\.thunderbird\\", "\\.password-store\\", "\\keyrings\\", "\\kwalletd\\", "\\.pki\\", "\\.var\\app\\org.mozilla.", "\\.var\\app\\com.google.chrome", "\\.var\\app\\com.brave.")
LASTING_PARTS = (
	"\\autostart\\", "\\.config\\systemd\\", "\\.config\\environment.d\\", "\\.bashrc\\", "\\.bash_profile\\", "\\.bash_login\\", "\\.bash_logout\\", "\\.profile\\", "\\.zshrc\\", "\\.zshenv\\",
	"\\.zprofile\\", "\\.config\\fish\\", "\\.xprofile\\", "\\.xsession\\", "\\.xinitrc\\", "\\.xsessionrc\\", "\\.local\\share\\applications\\", "\\.local\\share\\dbus-1\\", "\\.local\\bin\\")


def madeAt(path):
	"""When a file was made, in seconds, or 0 where the disk does not keep it."""
	from . import looks
	from ..claw.pocket import PocketError
	try:
		found = looks.ran("stat", "--format=%W", "--", path)
		return int(found[1]) if found and found[0] == 0 else 0
	except (PocketError, ValueError):
		return 0
