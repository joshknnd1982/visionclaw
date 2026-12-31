# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Would Sona Community take this package? Its own checker (tools/check-program.py of its catalog) looks at the recipe,
builds it with the catalog's nixpkgs, where nothing that is not free is allowed, and looks at what came out.

	python3 linux/tests/check_community.py CATALOG COMMIT

CATALOG: a checkout of github.com/sona-linux/sona-community. COMMIT: the commit of this repository, which must be on GitHub.
Sona Community also wants the commit on the main branch or with a tag. That is said here, but it is no failure, because this
runs on a branch, before there is a release.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

catalog, commit = sys.argv[1:]
spec = importlib.util.spec_from_file_location("checker", os.path.join(catalog, "tools", "check-program.py"))
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

source = {"type": "github", "owner": "joshknnd1982", "repo": "visionclaw", "rev": commit}
fetched = subprocess.run(["nix", "flake", "prefetch", "--json", f"github:{source['owner']}/{source['repo']}/{commit}"], capture_output=True, text=True, check=True)
program = {
	"name": "visionclaw", "about": "Carries out what you ask in plain words, offline, as an add-on for the screen reader Linda",
	"author": "joshknnd1982", "homepage": "https://github.com/joshknnd1982/visionclaw", "license": "GPL-2.0-or-later",
	"source": dict(source, hash=json.loads(fetched.stdout)["hash"]), "recipe": {"kind": "package.nix"}}
path = os.path.join(tempfile.mkdtemp(), "visionclaw.json")
with open(path, "w", encoding="utf-8") as f:
	json.dump(program, f, indent=2)

started = time.monotonic()
root = checker.check_source(program) if checker.check_contents(program, "visionclaw.json") else None
if root:
	checker.check_recipe_files(program, root, catalog)
	paths = checker.check_build(program, path, catalog)
	if paths:
		checker.check_output(paths)
print(f"It took {(time.monotonic() - started) / 60:.0f} minutes; the check on GitHub may take 60.")
found = list(checker.problems)
if root:
	checker.check_reachable(program)
print("\nNOT READY: " + "; ".join(found) if found else "\nREADY: apart from the tag, Sona Community's check passes.")
sys.exit(1 if found else 0)
