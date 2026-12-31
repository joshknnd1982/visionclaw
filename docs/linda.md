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

VisionClaw does the same things as on Windows, with the same questions before it changes something. Some of them it does by another way:

**The screen reader and the desktop**

- You can say Linda or NVDA when you ask about the screen reader's settings, voices, keys and add-ons.
- When you say Word, Excel, Notepad, File Explorer or the command prompt, VisionClaw takes LibreOffice and the text editor, the file
  manager and the terminal of this computer.
- Opening things goes through the applications menu and your folders as the desktop knows them. What is thrown away goes to the trash.
- The file you are on is taken from the file manager, Caja, and from Sona's Desktop, in the place of File Explorer: for a chat about
  it, and for describing a picture.
- "What is in the system tray", "what is on the taskbar" and "read my notifications" are answered from the desktop: the tray and the
  notification list are those of Sona Linux, and the taskbar is the list of open windows.
- Windows of other programs can be listed, brought to the front, minimized and closed in an X11 session, which is what Sona starts. In a
  Wayland session no program may do that, and VisionClaw says so.
- Touch gestures with one finger and pen strokes are done with the mouse. Swiping with several fingers turns the wheel.
- A game controller works the pointer as on Windows.
- Text in pictures is read by Tesseract, and spelling is checked by Hunspell, with American and British English.

**Models, engine and data**

- The engine is llama.cpp's server from the system's packages, built with Vulkan. The second engine, Janas, is in the package too. A
  newer engine, FFmpeg or VisionClaw comes with a newer package; VisionClaw looks for a newer version of itself and tells you.
- Models, skills, memories and logs are in ~/.local/share/visionclaw (or in $XDG_DATA_HOME/visionclaw). Linda's add-on folder can be
  deleted without losing them. The models are the same files as on Windows, are asked about before they are downloaded, and are
  checked with SHA-256.
- A portable copy is one file to install on another computer, or a Linda folder on a flash drive with your settings, your add-ons and
  VisionClaw with everything. The file start-linda.sh in that folder starts Linda with it. The other computer needs Linda and
  VisionClaw's package, because programs are not in the copy.

**Commands and programs**

- What VisionClaw does with a PowerShell script on Windows, it does with commands in bash. It reads you a command word for word and asks
  before it runs, but cannot explain it as it explains PowerShell.
- Command-line tools you ask for come through Nix, into your own profile, or from the project's releases on GitHub. Both only after a yes.
  The same holds for the tools that take a program apart, for Git, for the languages your own programs are built with, and for Goose.
- Goose works with bash, and VisionClaw asks about every command Goose wants to run. If you let Goose run by itself in the settings,
  VisionClaw still asks about commands that look as if they delete for good, install, go online, press keys or reach outside your
  project folder. It looks for words, so it cannot catch every command.
- What VisionClaw adds to the window of Goose Desktop is there: the names, the quick navigation and the reading of answers.
- A program Goose writes for you is finished when its file start.sh builds it and starts it. It gets an entry in the applications menu.
  A program with a window is made with GTK, which Linda reads. For Windows it makes an .exe and an installer instead.
- Android apps are built with Google's packages for Linux, which you are asked about, with their licence.

**Documents**

- Formatting a document, checking its layout, and asking the chat about the document in front are done in LibreOffice Writer, in the
  place of Microsoft Word. A LibreOffice that was installed as a Flatpak or a Snap keeps other programs out, and VisionClaw says so.
- PDF files are made pictures with Poppler, and Word, Excel and PowerPoint files are read as on Windows.

**Looking**

- Photos in Telegram are read from the files that Paper Plane keeps, or that you saved from Telegram Desktop, in the place of Unigram's.
- The native helpers look through AT-SPI, the accessibility interface of Linux, in the place of UI Automation and MSAA. What a
  control is and can do, and setting a slider to a number, goes through AT-SPI too.

## What is not there

VisionClaw says so in words when you ask for one of these; it never tries something else in silence:

- Running or writing a script for Windows PowerShell for this computer.
- Updating, going back to or removing the engine or FFmpeg, and installing a newer VisionClaw: they belong to the package.
- Several fingers on the screen at once, and the pressure of a pen: Linux lets no ordinary program make up such a device.
- Listing, moving or closing other programs' windows in a Wayland session.
- The clipboard's history: neither Sona's desktop nor MATE keeps one.
- Photos in the chats of WinZapp, a WhatsApp program for Windows only. A photo that is on the screen, as in WhatsApp in the browser, is
  described like any other.

## For developers

`claw/host.py` says which system it is, and `onlinux` does on Linux what Windows does elsewhere. `linux/make_addon.py` lays the
add-on out for Linda, `linux/visionclaw-linda-setup.sh` is the command above, and the tests are in `linux/tests`: `test_layer.py`
needs only the package, and the others run in the sandbox of Linda's own tests (`.github/workflows/nix.yml`).
