# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "newer" of tests/test_goose_tools.py on its own: a newer Goose looked for on GitHub, from the fork or from the original project as the user chooses, asked about twice,
kept beside the old one until it has done a small job, and put back where it does not. GitHub and the download are stand-ins: nothing goes online and no real Goose runs."""
import os
import runpy

os.environ["VC_PART"] = "newer"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
