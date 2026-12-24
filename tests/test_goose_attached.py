# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The part "attached" of tests/test_goose_tools.py on its own: files attached to a coding task, from the words to the files, with a scripted Goose. Copies go into the
project, the user's own files are never changed, and Goose's model is told of them and kept from writing them. Nothing is downloaded and no real Goose runs."""
import os
import runpy

os.environ["VC_PART"] = "attached"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_goose_tools.py"), run_name="__main__")
