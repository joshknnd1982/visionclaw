# Building VisionClaw

## Licence

VisionClaw's Python code is licensed under the GNU General Public License, version 2 or later. See `LICENSE`.
It is a fork of VisionMate by Athiban Vijay; files that came from VisionMate keep his copyright line and carry
a "Modified for VisionClaw" line. The bundled engine (llama.cpp, MIT) and the separately downloaded models
(Qwen, Apache 2.0) keep their own licences.

## The engine

The engine is llama.cpp's server, built with Vulkan, and its DLLs. The binaries are not in this repository.
VisionClaw uses the same engine build as VisionMate 5.0.1:

1. Download `VisionMate.nvda-addon` from https://github.com/athee06/VisionMate/releases and open it as a ZIP
   archive, or use the `engine` folder of an installed VisionMate
   (`%APPDATA%\nvda\addons\visionMate\engine`).
2. Copy every `.dll` from its `engine` folder into `addon/engine/`.
3. Copy `vmengine.exe` into `addon/engine/` under the name `vcengine.exe`.

The engine's licence files are already in `addon/engine/`. This documents assembly from released binaries; it
does not claim a reproducible engine build. Any llama.cpp server build new enough for Qwen3.5 that supports
`--list-devices`, `--device` and `response_format` JSON schemas will work.

Or take llama.cpp's newest build straight from its own releases, checked the way a user's download is checked
(`claw/engines.py`): its size and SHA-256 against GitHub's, every DLL kept, the server kept as `vcengine.exe`, and
its version and options asked before it is put into `addon/engine`:

```
python tools/update_engine.py --fetch
```

Either way, `addon/engine/engine.json` must say which build is there; `python tools/update_engine.py --describe`
writes it for whatever is in `addon/engine`, and `python build.py` refuses an `engine.json` that does not fit the
files. A new build is tested here only by its version and options: run `python tests/live_orchestrator.py` with a
model before a release that carries it. Users can get a newer build later themselves, after a question, and go back
(the help's part "The engine that runs the models, kept up to date").

## Test

```
python tests/run_all.py
python tests/live_orchestrator.py
```

`run_all.py` needs only Python 3.10 or later with Pillow. `live_orchestrator.py` also needs the engine and a
model on the computer: models downloaded by VisionClaw, or VisionMate's vision data.

## Native helpers

```
python tools/build_native.py
```

compiles the five small C++ programs in `native/` from a clean copy with Visual Studio Build Tools 2022 (the C++
build tools and a Windows SDK; nothing is installed by the script), reads what each program imports and holds it
against what a helper may import, and writes the programs to `addon/native` with their SHA-256 in
`MANIFEST.json`; a copy of the manifest is kept in `native/MANIFEST.json`, which is in git, while the programs are
not. The build gives the same bytes each time (`/Brepro`). `python build.py` refuses a program in `addon/native`
that the manifest does not name. Building runs none of the helpers; `python tests/live_native.py --yes` does, on a
small window of its own, reading only.

## Package

```
python build.py
```

writes `dist/VisionClaw-<version>.nvda-addon` and a copy named `dist/VisionClaw.nvda-addon`. Change `version`
and `changelog` in `addon/manifest.ini` before distributing a changed package; never replace a released
version's file with different bytes. The models are not in the package: users choose and download them in
VisionClaw's models window. `claw/catalog.py` holds each model's download address, size and SHA-256.

Test in NVDA before publishing a full release (`docs/TESTPLAN.md`).
