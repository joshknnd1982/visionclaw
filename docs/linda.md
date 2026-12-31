# VisionClaw in Linda, on Sona Linux

Linda is the screen reader of Sona Linux: NVDA's own source, brought to Linux. VisionClaw runs in it as the same add-on, from a
Nix package. This page says how to install it, what is different from Windows, and what is not there.

## Installing it

With the package installed, run this command in a terminal, as yourself and without sudo:

    visionclaw-linda-setup

It puts VisionClaw into your own add-ons for Linda, in ~/.config/linda/addons/visionClaw. Then restart Linda. Run the same command
again after the package was updated.

- `visionclaw-linda-setup --remove` takes it out again. Your models, settings and skills stay.
- `visionclaw-linda-setup --status` says whether it is installed for you, and which version.

Where another VisionClaw is there already, which this command did not install, it asks before it replaces it, and keeps the old copy.

To build the package from this repository: `pkgs.callPackage ./package.nix { }`.

## The keys

They are the same as on Windows, with the Linda key in place of the NVDA key: Linda+Alt+C asks VisionClaw, Linda+Alt+M chooses and
downloads the models, Linda+Alt+X stops, and so on. Linda's settings have a category VisionClaw.

## What is different

- The engine is llama.cpp's server from the system's packages, built with Vulkan. VisionClaw does not download or update it.
- Models, skills, memories and logs are in ~/.local/share/visionclaw (or in $XDG_DATA_HOME/visionclaw). Linda's add-on folder can be
  deleted without losing them. The models are the same files as on Windows, are asked about before they are downloaded, and are
  checked with SHA-256.
- Programs come from the system. VisionClaw installs none itself: it says which one is missing and where to get it, which in
  Sona is Sona Manager, All Software.
- Opening things goes through the applications menu, the trash and your folders as the desktop knows them.
- The windows of other programs can be listed, brought to the front, minimized and closed in an X11 session, which is what Sona
  starts. In a Wayland session no program may do that, and VisionClaw says so.
- Commands you ask for run in bash. VisionClaw reads you a command word for word and asks before it runs, but cannot explain it as it
  explains PowerShell on Windows.
- Goose works with bash too, and VisionClaw asks about every command Goose wants to run. If you let Goose run by itself in the
  settings, VisionClaw still asks about commands that look as if they delete for good, install, go online, press keys or reach
  outside your project folder. It looks for words, so it cannot catch every command.
- Checking spelling uses Hunspell, with American and British English.
- You can say Linda or NVDA when you ask about the screen reader's settings.

## What is not there

VisionClaw says so in words when you ask for one of these; it never tries something else in silence:

- Jobs and scripts for Windows PowerShell.
- The Janas engine and its best fit.
- Native helpers, which are small Windows programs.
- Working with a game controller, fingers on the screen for you, and pen strokes.
- Changing or checking the formatting of a document inside Microsoft Word.
- Taking a program apart.
- Downloading command-line tools, FFmpeg, a voice for Windows' own speech, or a newer VisionClaw or engine.
- What VisionClaw adds to the window of Goose Desktop. Linda reads that window as it reads any other of its kind.

## For developers

`claw/host.py` says which system it is, and `onlinux` does on Linux what Windows does elsewhere. `linux/make_addon.py` lays the
add-on out for Linda, `linux/visionclaw-linda-setup.sh` is the command above, and the tests are in `linux/tests`: `test_layer.py`
needs only the package, and the others run in the sandbox of Linda's own tests (`.github/workflows/nix.yml`).
