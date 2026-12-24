# VisionClaw's notes on Goose: an AI agent that writes programs, set up and followed by VisionClaw

Written on 2026-12-21 from VisionClaw's own code (claw/goose.py, claw/goosetask.py, goosetools.py) and from Goose 1.64.0 as tried on that day. These notes are asked only when a question names Goose, a coding project, or taking a program apart.

## What Goose is, and what VisionClaw does with it

Goose is a free AI agent that writes and changes programs in a folder on this computer. VisionClaw installs it when you ask, gives it VisionClaw's own model, hands it your tasks, asks you before anything that matters, says each step, and can put back what it changed. Nothing of your request or your program goes to the internet.

## How to set up Goose

Say: set up Goose. VisionClaw asks first. Its question says the version, the size, where it comes from, what it changes and what Goose itself sends. After a yes it installs Goose through Windows' own package manager, winget, points it at your model, and has it do one small job to see that it works. If you ask Goose for a task while it is missing, VisionClaw asks this question right then.

## How to start a coding project

Say: start a coding project called, and a name. VisionClaw makes a folder for it in Documents, Projects, with a file that tells Goose the program is for a blind person who uses NVDA and the keyboard. Every task you give Goose works in one such folder.

## How to have Goose write or change a program

Say: ask Goose to, and what you want, as in: ask Goose to write a dice game. A new program gets a project of its own, and you hear first how your model understands it. To change one, name it: in my dice game project. VisionClaw asks once for the task, says each change, and at the end where the finished program is. To go on with the last task, say: tell Goose to continue.

## How to give Goose a hint it always keeps, or take one out

Say: tell Goose to always, and what you want, as in: tell Goose to always use metric units. Add: in my Garden project, for that project alone. To hear them, say: which hints does Goose have. To take one out, say: forget the hint about, and a word from it. A hint counts from the next task on.

## What the file .goosehints and the folder .goosenotes are

Short notes that VisionClaw writes before each task, so that a model on your own computer writes better programs: what is on this computer, what models often get wrong in that language, your earlier tasks, and your own hints. Goose reads them at every step. To write in the file yourself, say: open the hints of my, the name, project.

## What VisionClaw asks while Goose works

You are asked before a command, before anything outside the project folder, and before a program Goose wrote is run. The question says in plain words what the command does. Where VisionClaw cannot explain it, it says so, reads the command word for word, and No is the first answer. Commands that delete for good or change Windows' security are never allowed.

## How to let Goose run without asking, with fewer questions

In NVDA's settings, category VisionClaw, set "While Goose works on a task, ask" to "Only before what cannot be put back; Goose writes and runs its commands by itself". Each step is still said. You are asked only where something is deleted, installed, downloaded, published, or changed outside the project folder.

## How to stop Goose

Press NVDA+Alt+X. In a question of VisionClaw's about Goose, the answer Stop the whole task does the same. What Goose changed until then stays, and you can put it back by saying: undo what Goose did.

## How to hear what Goose changed, and how to undo it

Say: what did Goose change. To put the project back as it was before the last task, say: undo what Goose did. VisionClaw asks first and names the files. To have the work back after that, say: bring back what I undid. This needs Git, which VisionClaw offers to install when it sets Goose up.

## How programs Goose writes are made accessible

In every language, VisionClaw tells Goose how to make the program readable with a screen reader, and reads its files afterwards for fields without a name and results that are not spoken. What is wrong goes back to Goose. To have an older project corrected, say: ask Goose to make my, the name, project accessible.

## How to run a program Goose wrote, or play the game it made

Say: run my, the name, program, as in: run my Garden program. What it does is enough too: run my walking program. VisionClaw finds the program in the project folder, asks first, runs it and reads what it says. A program that waits for typing, or has a window, opens in a window of its own. Python must be on the computer for a Python program.

## How to compile a program, or get an exe

VisionClaw builds the finished program by itself after every task and says where the file is, in the folder dist of the project. For an older project say: compile my, the name, program, or: make this an exe. What stops it goes back to Goose. A Python program needs PyInstaller for this, and you are asked before it is installed.

## How to get an installer or setup program for a program you made, and install it

Say it with the task, as in: write a dice game with an installer, or later: make an installer for my, the name, program. The file ends in Setup.exe. It asks first, puts the program into C:\Program Files for everyone, and into the Start menu. To install it here, say: install my Garden program. Windows may ask for permission.

## How to read what a program says that closes too fast, and how to close it

A finished program that only writes text opens in a small window that stays open. Read its text with the arrow keys. Tab goes to Run it again, Copy all of it, Speech settings and Close; Escape closes it. For an older project say: give my Garden program a window.

## How to change the voice, rate, pitch, volume or engine of a program you made

A program that talks by itself has a button Speech settings. There you choose what speaks, the engine, voice, variant, rate, pitch and volume, test them, and press OK. For a program without it, say: add speech settings to my dice game.

## How to make a program for Linux and the Orca screen reader

Say: write a program for Linux that, and what it should do. Copy the project folder to the Linux computer and start the file start.sh in it. VisionClaw cannot start it here or try it with Orca, because this computer runs Windows.

## How to make an app for an iPhone or iPad

Say: write an iPhone app that, and what it should do. It is written here in Swift, but only a Mac with Xcode can build it. The file README.md in the project says what to do on the Mac. A web page is ready at once and works on a phone too.

## How to make a program for older versions of Windows, such as 7, Vista or XP

Name the oldest Windows, as in: write a dice game that runs on Windows 7, Vista and XP. It is then written in C# and built with the compiler that comes with Windows. On XP it needs Microsoft's .NET Framework 2.0 or later. VisionClaw can try it only on this computer.

## Which programming languages there are, and what is downloaded for them

Name the language in your request: Python, C, C++, C#, Java, JavaScript, Rust, Go, a web page, an Android app. Where its tool is missing, VisionClaw offers to download it, after a question that names its size, maker and licence. To hear which are ready here, say: is Goose installed.

## How to get an Android app written, and put on your phone

Say what the app should do, as in: make me an Android app that tells the time. VisionClaw gets Java and Google's build packages after its questions; you accept Google's licence yourself. Then you hear where app.apk is and which words put it on the phone, which needs USB debugging turned on.

## How to run a command in the terminal or on the command line

Type the command as it is, as in: ipconfig, or say what you want to find out. It runs without a question, and you hear what came out. You are asked before a command that deletes, installs, publishes, changes Windows' settings, or changes a phone or another computer.

## How to decompile or reverse-engineer a program, and rewrite it

Say: decompile, and the name of the program's file, as in: decompile notes.exe. VisionClaw asks one question, gets the tools that are missing, reads the program without running it, puts its functions as C or C# into a coding project, and says what it does. To have it written again, say: rewrite notes.exe in Python.

## Which tools take a program apart, and how to get or remove them

Ghidra turns machine code into C and needs Java. ILSpy turns .NET programs into C#. Detect It Easy says what a program was made with. Rizin reads machine code. VisionClaw uses those that are on the computer and offers the others. To remove one, say: remove ghidra.

## How to keep a project or publish it to GitHub

Say: keep what Goose did, to keep the work in Git's record. Say: publish my, the name, project to GitHub, to put it on your own GitHub account. It is private unless you say public. You sign in to GitHub yourself in your own browser; VisionClaw never sees your password.

## What Goose sends to the internet by itself

Goose asks the website models.dev for a list of AI models when it starts, and its own window asks GitHub whether there is a newer version. No setting stops these two. VisionClaw turns off its usage statistics. Your words and your programs go only to VisionClaw's model on this computer.

## Which keys work in Goose's own window

In Goose's window, Alt+1 goes to the message box. Alt+2 goes to its question, where it asks for your permission. Alt+3 reads its last answer. Alt+4 says what it is doing. Alt+5 stops it. Alt+6 lists your chats. Alt+0 says these keys. Goose's answers are read as they come; a setting of VisionClaw turns that off.

## How to read Goose's window in browse mode

In browse mode, D goes from message to message, and B goes to every button, also to chats and cards that only take a click. Enter opens them. NVDA+Space changes between browse mode and focus mode.

## How to remove Goose

Say: remove Goose. VisionClaw asks first, puts back what stood in Goose's settings before, and uninstalls it. Your project folders stay, and so does Goose's own record of its sessions.
