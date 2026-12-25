# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "library" of tests/test_goose_tools.py on its own: a library the user's own words name is asked about before a program is written (claw/libraries.py). pip, Goose and the model are stand-ins; nothing is
downloaded or installed."""
import os
import runpy

os.environ["VC_PART"] = "library"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
