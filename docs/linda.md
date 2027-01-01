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
- Answers about the system's keys come from notes of their own for Sona: the desktop, the main menu, the windows, the file manager and
  the aids for vision, hearing and typing. They were checked with the source of Sona and Linda.
- What a key with the Windows key (Super) does on the Sona desktop is read from the desktop's own list of keys, with the keys you set
  yourself in Sona Manager, and VisionClaw says it without an AI model: "what does Windows+L do". On another desktop, such as MATE or
  LinDeck Classic, it does not know that list.
- Opening things goes through the applications menu and your folders as the desktop knows them. What is thrown away goes to the trash.
- The file you are on is taken from Sona Files, the file manager of Sona, and from Sona's Desktop, in the place of File Explorer: for a
  chat about it, and for describing a picture. Caja, which Sona had before, and the file managers of other desktops work too.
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

- What VisionClaw does through PowerShell on Windows, its abilities, it does by itself on Linux, without Goose: text in files, facts about
  files, programs, services, the network and the system, zip files, new files and folders, and settings of the desktop. You ask with the
  same words. What only looks runs at once, except two that ask: reading the clipboard, which may hold something private, and the controls of
  a window as one of VisionClaw's helpers sees them. What changes something asks first, and "undo that" puts it back where that is
  possible. Say "which abilities do you have" to hear them.
- What no ability does is done with commands in bash, which Goose works out with your model. A command that only looks runs at once. One
  that changes something, deletes, installs or goes online is read to you word for word and asked about first. VisionClaw cannot explain
  such a command as it explains PowerShell.
- The settings of the desktop, such as dark mode, hidden files, the mouse and how fast keys repeat, are changed in Sona's own desktop, in
  MATE and in GNOME. On another desktop VisionClaw says that it cannot reach them. The time zone and the formats of dates and numbers
  belong to the system in Sona: VisionClaw reads them, and where the system refuses a change it says where Sona Manager has them.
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
- Ten of the abilities, because what they are about is only there on Windows: the registry, showing or hiding the endings of files, where
  the taskbar's buttons are, and six about PowerShell itself.
- Updating, going back to or removing the engine or FFmpeg, and installing a newer VisionClaw: they belong to the package.
- Several fingers on the screen at once, and the pressure of a pen: Linux lets no ordinary program make up such a device.
- Listing, moving or closing other programs' windows in a Wayland session.
- The clipboard's history: neither Sona's desktop nor MATE keeps one.
- Two of VisionClaw's own notes, about Goose and about the tools it gets, still describe some things as they are on Windows, such as
  installing with winget.
- Photos in the chats of WinZapp, a WhatsApp program for Windows only. A photo that is on the screen, as in WhatsApp in the browser, is
  described like any other.

## For developers

`claw/host.py` says which system it is, and `onlinux` does on Linux what Windows does elsewhere. `linux/make_addon.py` lays the
add-on out for Linda, `linux/visionclaw-linda-setup.sh` is the command above, and the tests are in `linux/tests`: `test_abilities.py`
and `test_deskkeys.py` need only Python and the add-on, `test_layer.py` only the package, and the others run in the sandbox of
Linda's own tests (`.github/workflows/nix.yml`).
