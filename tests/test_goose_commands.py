# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "commandLine" of tests/test_goose_tools.py on its own: work on the command line, a missing tool offered through a stand-in for winget, and an
Android phone. Commands that only look really run, from a short list; nothing is installed or downloaded, no phone is asked, and no window opens."""
import os
import runpy

os.environ["VC_PART"] = "commands"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
