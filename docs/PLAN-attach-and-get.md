# Files attached to a coding task, and getting what a request needs (plan)

Written on 2026-12-24 by the session that began to build it. The owner's words and answers are here word for word, so that a later
session can go on where this one stopped. Where this file and `CLAUDE.md` differ, `CLAUDE.md` wins.

## The owner's words (2026-12-24)

1. "a remote visonclaw user on his own local computer wants a way to attach files in visionclaw code plus goose code. this can be
   useful for reverse-engineering among other various coding tasks."
2. "visionclaw plus visionclaw code plus goose must do very very smart generalizations for all users of all computer architectures.
   If dependenccies, tools, nvda addons, helpers in any programming language or online through github or winget are needed,
   visionclaw plus visionclaw code plus goose must ask the user, then go get it and install it and be able to use it for the  user
   in the background to help the user for whatever request the user may put to visionclaw, its chat, and its coding abilities,
   including coding, building, compiling, reverse-engineering, anything on windows, mac, linux, IOS, androis and for any
   programming language too."
3. "you have my yes for building it right now ahead of time."
4. "when all done, put it on my github as a new full release with all source code and whats new docs."

## His answers to the questions put to him that day

| Asked | His answer |
| --- | --- |
| How Goose gets files attached to a coding task | "Copies in the project (Recommended)": copies in a folder `attached` of the project; the originals are never changed; a document also gets a plain-text copy; said first where the project folder is in OneDrive |
| Files attached in the Ask window with a request that is no coding task | "Go on in the chat (Recommended)": the chat is opened with the files attached and the request sent, and that is said |
| A library a program needs, from its language's own index (PyPI, npm, NuGet, crates.io, Go modules) | "Yes, one question per task": one question lists every library the task needs, with its name, version, index, and that nobody at VisionClaw checked it |
| A tool winget does not have, from its project's own releases page on GitHub | "Yes, asked each time (Recommended)": only a release file of a repository the user named or that plain code found as the tool's own; the question names the repository, the file, its size, its licence where GitHub states one, and that nobody checked it; kept in VisionClaw's own tools folder, never on the PATH, listed, removed in words; a model alone can never name a download |
| An NVDA add-on VisionClaw did not write | "Store and GitHub releases": from NVDA's Add-on Store, and also an add-on file from a GitHub releases page after a question that says nobody reviewed it and that an add-on runs inside NVDA with all of NVDA's rights; VisionClaw asks first, NVDA does the installing and asks its own question; the restart is asked about, never done by itself |

## What follows from them

- These are new exceptions under "Local only" in `CLAUDE.md`, each written there when its part is built: libraries from the five
  indexes; a release file from a GitHub repository; an NVDA add-on from the Add-on Store or a GitHub release.
- What stays as it was: nothing is got without a question; only the user's own words, or plain code, say that something is
  needed, and a model at most chooses among what plain code found; what was got is on a list and can be removed in words; every
  fact in a question is read from its source on the day, never from a model; Goose itself is still told to install nothing, and
  what its model runs is judged by plain code as before.
- Other systems (Mac, Linux, iOS, Android): VisionClaw runs on Windows. It gets what builds for another system where such a tool
  runs on Windows, after a question, and says plainly what cannot be built or tried on this computer.

## Parts, in the order they are built

- [x] **A. Files attached to a coding task.** The Ask window's Attach files button, Control+O and Control+V; the chat's attached
  files go along with a coding task; copies in the project's folder `attached`, out of git's record and of what is published; code
  files begin a new project as copies; a program to take apart is the attached file; any other request goes on in the chat.
- [x] **B. A tool from a GitHub release**, asked each time (`claw/anytool.py` gets a second source).
- [x] **C. An NVDA add-on VisionClaw did not write**, from the Add-on Store or a GitHub release.
- [x] **D. Libraries a program needs**, one question per task.
- [x] **E. Released** as a new full version on GitHub, 1.32.0, with what is new in both help files.

What was built, tested and not tried is written into `docs/STATUS.md` as each part is done.

## Facts read for part C (NVDA's Add-on Store), from `nvda-source/` at release-2026.3.1, 2026-12-24

Read by a helper session from the source, nothing run. Paths are below `nvda-source/source/`. Read them again for a newer NVDA.

- **The list**: `addonStore.dataManager.addonDataManager` (None in the Windows Store version of NVDA). `getLatestCompatibleAddons(onDisplayableError=None)`
  returns a copy of `{Channel: {addonId: AddonStoreModel}}` (channels stable, beta, dev, external). Every call asks the server for a
  hash first (`https://addonStore.nvaccess.org/cacheHash.json`) and for the list where it changed
  (`https://addonStore.nvaccess.org/<lang>/all/<YYYY.M.m>.json`); NVDA itself calls it from background threads, so it needs no window and
  blocks on the network. With no data it returns an empty collection and raises nothing. NVDA keeps a copy in
  `<configDir>\addonStore\_cachedCompatibleAddons.json` (keys `cacheHash`, `data` as a string, `cachedLanguage`, `nvdaAPIVersion`).
- **One add-on** (`addonStore/models/addon.py`, `AddonStoreModel`): `addonId, displayName, description, publisher, addonVersionName,
  license, sourceURL, URL, sha256, homepage, changelog, licenseURL, reviewURL, channel, addonVersionNumber, minNVDAVersion,
  lastTestedVersion, legacy, scanResults`; `isCompatible`, `canOverrideCompatibility`. The store's window hides `legacy` ones and shows
  the stable channel first. Ids are compared without regard to case.
- **A local file handed to NVDA**: `gui.addonGui.handleRemoteAddonInstall(addonPath)` (gui/addonGui.py:266), which is what opening an
  `.nvda-addon` file runs. Main thread only (NVDA reaches it with `wx.CallAfter`). It calls `installAddon(gui.mainFrame, addonPath)`
  (116), which asks NVDA's own question, "Are you sure you want to install this add-on? Only install add-ons from trusted sources.",
  blocks an add-on that needs a newer NVDA, warns about one last tested with an older NVDA, asks before an update of one that is
  installed, and installs. On success it calls `promptUserForRestart()` (26): "Changes were made to add-ons. You must restart NVDA for
  these changes to take effect. Would you like to restart now?" It never restarts without a Yes.
- **What blocks it**: `NVDAState.shouldWriteToDisk()` is False in secure mode and in the launcher; `config.isAppX`. NVDA's own
  entry point from a file refuses in secure mode, the launcher and on the lock screen; `handleRemoteAddonInstall` itself checks only
  `config.isAppX`, so VisionClaw checks the others first.
- **The SHA-256** of a store add-on is in the store's own record (`sha256`), compared without regard to case
  (`addonStore/network.py`, `_checkChecksum`). It is NV Access's record of the file that was submitted, so it shows more than that the
  file arrived whole. A GitHub release has no such record.
- **Installed already**: `addonHandler.getAvailableAddons()`; `addon.name`, `addon.version`, `isPendingInstall`, `isPendingRemove`,
  `isDisabled`.
- VisionClaw's own `addoninstall.py` installs the add-ons it wrote by calling `installAddonBundle` directly, with no dialog of NVDA's.
  For an add-on it did not write, NVDA's own dialogs must come, so that path is not used.

## Facts read for part B (a tool from a GitHub release), 2026-12-24

Read by a helper session: VisionClaw's own code, and GitHub's REST documentation (docs.github.com) fetched that day.

- **Our code**: `claw/anytool.py` has `Shelf(tools)` over `toolpacks.Tools` (`data/tools/tools.json`). An entry of a winget tool has the keys
  `id` ("winget:" and the id), `name, version, route, source, when, request, commands, path, state`; `lastUsed` and `removed` are set later. An
  update appends a new entry of the same id; `ours()` takes the latest. `tooltools.getAny(plugin, task, name, request, why, update, guess)` is the
  one way in (find, facts, question through `plugin.clawAsk`, which always asks, install as a job, read back). `get_tool`, `remove_tool` and
  `tools_info` are the three jobs, read by `toolpacks.wish`, which calls `anytool.wish` first: a second source inside them needs no new kind of
  request. `Shelf.find` never reads an entry's stored path, so a tool in a folder of VisionClaw's own has to be found there on purpose
  (`cmdtools.known` asks `Shelf.find`).
- **The closest model for a zip from GitHub** is `revtools.Kit.get`: downloaded and checked by `net.download(url, dest, size, sha256, onProgress,
  cancel, hosts)`, unpacked into `<own>.incoming` with a limit, the program looked for, `os.replace` into place, an entry with `"route": "zip"`;
  `Kit.remove` renames to `.leaving` and deletes; `Kit.clean` sweeps at start-up. `goosefork.entries` refuses odd zip layouts and links.
  `janas._asset(release, name, least, most)` is the most general reader of one release file. `net.fetchText(url, limit=, hosts=)` checks the host
  after redirects. `engines.HOSTS` is `api.github.com, github.com, release-assets.githubusercontent.com, objects.githubusercontent.com`.
- **Pins**: `tests/test_toolpacks.py` holds `toolpacks.HOSTS` and `ROUTES` (the packs' catalog only); `tests/test_nvda_stub.py` counts the
  registry's tools; `tests/test_help.py` wants every kind of request in both help files.
- **GitHub**: `GET https://api.github.com/repos/{owner}/{repo}/releases/latest` is the newest release that is no draft and no prerelease.
  An asset has `name, size, browser_download_url, content_type, state, digest`; `digest` is "string or null" in the schema, and GitHub's
  changelog of 2025-06-03 says it computes a SHA-256 for every uploaded asset from then on, so an older asset may have none.
  `GET /repos/{owner}/{repo}` gives `description, license.spdx_id, stargazers_count, archived, fork, owner.login, html_url`.
  `GET /search/repositories?q=<name> in:name` finds repositories whose name holds a word; there is no exact-name search without an owner, so
  plain code filters. Without signing in: 60 requests an hour, 10 searches a minute; a `User-Agent` is required, `Accept:
  application/vnd.github+json` is recommended. A release file is answered with a redirect to `release-assets.githubusercontent.com`.

## Part F, added by the owner while this was built (2026-12-24)

His words: "and visionclaw plus visionclaw code plus goose must be smart enough to know if and when the user wants addons and or scripts made for various
screen readers, nvda, jaws for windows, sandfly and sReader android screen readers, and how to make and implement them."

What follows from it, before anything is built:
- Plain code reads from the user's own words which screen reader a script or an add-on is for; NVDA stays as it is (the add-on writer and Goose).
- How each screen reader's scripts are made, built and put in place is read on the day, from the screen reader on the computer or from its maker's own
  pages, never from memory. What could not be read is said to the user, and nothing is guessed.
- A script for another screen reader is a coding project like every other: written by Goose's model with a note of facts beside it, built by plain code
  where a compiler is on the computer, and put in place only after a question that says where it goes and how it is taken out again.

- [x] F. Scripts and add-ons for other screen readers: JAWS for Windows, and the Android screen readers the owner named.

## Facts read for part D (libraries a program needs), 2026-12-24

Read by a helper session: VisionClaw's own code, and each index's own documentation fetched that day.

- **Our code today**: PyInstaller is the only thing VisionClaw's own code installs with pip (`builder.Builder._pyInstaller`: looked for with
  `importlib.util.find_spec`, asked with `mustAgree(building.pyInstallerQuestion(...))`, installed with
  `python -m pip install --disable-pip-version-check --no-input pyinstaller==<pinned>`, looked for again). Nothing checks a program's own
  imports before the build: a missing module surfaces as an error of the unseen start, of a run, or as a line kept for the next task
  (`goosehints._ERRORS`). `gooserun._python(...)` gives a Python program's imported modules (`used`); `goosehints._IMPORTED` maps 14
  distribution names to import names. Three places choose a Python: `goosetools.pythonFor(folder)` (the project's `.venv` first),
  `Languages.pythonFacts(folder)` (the same order; packages from `importlib.metadata.distributions()`, cached), and the build (`look("python")`).
- **How Goose's own install commands are judged**: `pip`, `pip3`, `npm`, `dotnet`, `winget` are class INSTALL in `psrules.PROGRAMS` and refused
  outright, whatever the setting; `python -m pip install`, `cargo add`, `go get` are asked about with No first, also under "free"
  (`goose._LASTING`). Goose is told everywhere to install nothing (`goose.agentsText`, `languages._ALWAYS`, the kits, `goosehints.computer`,
  `everywhere`, the notes python.md, node.md, rust.md, go.md, java.md). Builds are forced offline (`builder.py`: `CARGO_NET_OFFLINE`,
  `GOPROXY=off`; `building.plan`: cargo `--offline`, dotnet `--source <empty folder>`).
- **Where a look at what is missing fits**: in `Builder.build` after `checkSteps` and before the unseen start, or in `Finish.build` before
  `make.build`: the source exists there, and a `mustAgree` is at hand. Both are reached after every round of Goose and from "compile my ...".
- **PyPI** (docs.pypi.org/api/json): `GET https://pypi.org/pypi/<project>/json`; `info.version` is the newest version that is no pre-release and
  not yanked; `info.summary, author, maintainer, license, license_expression, home_page, project_urls, requires_dist, requires_python`;
  each file under `urls[]` has `filename, size, digests.sha256, packagetype, yanked`. A User-Agent that names the program is asked for.
  There is no official table from an import's name to a project's name ("you cannot blindly install the PyPI package foo if you see import
  foo", packaging.python.org); `importlib.metadata.packages_distributions()` knows only what is installed already.
- **pip** (pip.pypa.io): `python -m pip install "name==1.2.3"`, run as a child, never imported; `--dry-run --report -` says what would be
  installed (pip 22.2 and later); `--only-binary :all:` takes no source package, so nothing is built or run while installing; `--target <dir>`
  installs into a folder. A script started from its folder finds a library installed into the Python that runs it, or into its own folder.
  A venv is used by starting its own `Scripts\python.exe`.
- **npm** (github.com/npm/registry docs): `GET https://registry.npmjs.org/<package>/latest`: `description, license, homepage, maintainers,
  dist.tarball, dist.integrity, dist.unpackedSize`; `npm install <name>@<version> --ignore-scripts` runs no script of the package.
- **NuGet** (learn.microsoft.com/nuget/api): everything starts at `https://api.nuget.org/v3/index.json`; `SearchQueryService` gives `version,
  owners, totalDownloads, verified, licenseUrl, projectUrl`; `dotnet add package <NAME> --version <V>`.
- **crates.io** (crates.io/data-access): `GET https://crates.io/api/v1/crates/{name}`, at most one request a second, with a User-Agent;
  a version has `license, crate_size, checksum`; `cargo add <crate>@=<version>`.
- **Go** (go.dev/ref/mod): `https://proxy.golang.org/<module>/@latest`; `go get module@version`; pkg.go.dev's API gives licences.
- Only PyPI and pip can be tried on the owner's computer: Node.js, .NET's SDK, Go are not on it; cargo is.

## Part G, added by the owner while this was built (2026-12-24)

His words: "feel free to modify my fork of goose so people using goose alone can still do all of this stuff, too." with the address of the fork,
github.com/joshknnd1982/goose.

- [x] G. The fork of Goose read first: which of attached files, getting what a task needs after a question, and screen reader scripts can live in
  Goose itself, and which only make sense with VisionClaw beside it. What is changed there is said plainly, with what was built and tried and what
  was not. **Done on 2026-12-24**: in Goose itself live the rules (ask before any install, a copy of a file the person gives, the system's
  accessibility interfaces) and three built-in skills with the steps; what only VisionClaw has is plain code: reading a store's or GitHub's
  facts on the day, pinned installs that are read back, the list of what was installed, the copies in the folder `attached`, the parts for speech
  and sounds. Released as `accessible-1.64.0-2` with an installer (`docs/STATUS.md` has what was built and tried).

## Part H, added by the owner while this was built (2026-12-24)

His words: "there must be a button in visionclaw to update to the latest goose, for the user, from my github fork or from the original goose project,
depending on user choice."

This changes the rule that a newer release of the fork is pinned by hand after its files were read: his words are the yes for a release found by the
button. What stays: only when the user presses the button or asks in words, a question before anything goes online and one before the download, the
file held against the size and SHA-256 GitHub gives (which shows that it arrived whole, not who made it), and the question says that nobody at
VisionClaw read a release found this way.

- [x] H. A button "Look for a newer Goose now" in the settings, and the same in words: the newest release of the owner's fork or of the original
  project, as the user chooses.

## Facts read for part F: the two Android screen readers (web pages read on 2026-12-24 by a helper session)

Both are real Android screen readers, both forks of Backtalk (itself a fork of Google's TalkBack), and both take scripts written as plain text files.

- **SandFly**: github.com/aaron-gh/SandFly, by Aaron Hewitt, Apache 2.0, package `io.github.aaron_gh.sandfly`, published as GitHub releases.
  Scripts are **Lua 5.4**: one `.lua` file (up to 1 MB) or a `.zip` with `main.lua` (up to 5 MB, 200 files). `main.lua` begins with
  `local manifest = { ... }` of plain values; required `id, name, author, minApiVersion, testedApiVersion`; optional `version, description, homepage,
  apps, permissions, settings, rules, commands, navigation, readingControls, onDemand, keepLoaded`. Permissions: `screen, actions, speech, passwords,
  input, network, clipboard, system, notifications, events, dialogs, files, java`. Documented API version 10. The global is `sf`: `sf.speak(text,
  {interrupt, rate, pitch, language, wait})`, `sf.message`, `sf.speech.stop()`, `sf.braille.show`, `sf.playSound`, `sf.vibrate`;
  `sf.screen.focused()`, `sf.screen.find/findAll/waitFor/click`, `sf.app()`; an item has `text, contentDescription, id, className, role, bounds` and
  `item:click()`, `item:focus()`, `item:setText()`, `item:tap()`; events `sf.onFocus, onSpeech, onNotification, onAnnouncement, onAppEnter,
  onAppLeave, onWindowChange, onTextChange, onContentChange, onEvent, onActions`; commands in the manifest `{ id=, title=, gesture=, keys=, menu=,
  control= }` with `sf.onCommand(id, fn)`; keys such as `'sf+shift+n'`, gestures such as `swipeUpThenRight`. Limits: 2 s a call, 30 ms for a speech
  hook, 32 MB. Docs: `docs/scripting.md` and `docs/user-guide/en/21-scripts.md` in that repository; examples in `docs/scripting/examples/` and
  github.com/aaron-gh/sandfly-scripts. Put on the phone: SandFly settings, Scripts, Import script, and choose the file; or share the file to SandFly;
  or Scripts, New script from code; or a script source (a public repository). Taken off: the script's page, Remove; its Turn on switch; Scripts, Turn
  off all scripts. The install dialog lists the permissions; `java` gives a script all of SandFly's access in every app.
- **SReader**: by Jakob Strasser (Strassertech), announced on AppleVis on 2026-11-16, APKs at github.com/Jokyboy129/sreader-releases (v1.10.1 of
  2026-12-21). No licence is stated on a page that could be read, and its own scripting guide was not found; its own site answers a program with
  a challenge, which was not worked around. Its maker says its scripts are exactly Backtalk's, so what follows is **Backtalk's** guide
  (github.com/trypsynth/backtalk, `docs/scripting.md`): **JavaScript** (QuickJS-NG), one `.js` file (up to 1 MB) or a `.zip` with `main.js`;
  `main.js` holds `export const manifest = { ... }`; required `id, name, author`; optional `minBuild, version, description, homepage, apps,
  permissions, settings, rules, commands, navigation`. Permissions: `screen, actions, speech, passwords, input, network, clipboard, system,
  notifications, events, dialogs, screenOff`. The global is `backtalk` (that SReader keeps this name follows from its maker's sentence, and is not
  documented): `backtalk.speak(text, {interrupt, rate, pitch, language})`, `backtalk.stopSpeech()`, `backtalk.playSound`;
  `backtalk.screen.focused()`, `.find`, `.findAll`, `.waitFor`; `node.click()`, `node.perform()`, `node.focus()`, `node.setText()`, `node.tap()`;
  hooks `backtalk.onFocus, onSpeech, onNotification, onNotificationPosted, onAnnouncement, onScreenOn, onAppEnter, onWindowChange, onTextChange,
  onContentChange, onEvent, onActions`; commands `{ id, title, gesture, keys: 'backtalk+u', voice, menu, control }` with `backtalk.onCommand`,
  `backtalk.onVoiceCommand`, `backtalk.bind`; `backtalk.storage`, `backtalk.ui`, `fetch`. No file system, no `require`, no Java. Examples:
  github.com/trypsynth/backtalk-scripts. Put on the phone: Apps, Scripts, Import script (SReader's own steps were not read; these are Backtalk's).
- **Jieshuo (Commentary)**, by nirenr, for comparison: plugins and tools in Lua 5.3 (AndroLua), `main.lua` in a zip named `.ppk` or `.xpk`; docs at
  github.com/nirenr/jieshuo. The owner did not ask for it.
- **Google TalkBack** has no scripts or add-ons of its own.

## Facts read for part F: JAWS scripts (JAWS 2027 on the owner's computer, read on 2026-12-24 by a helper session; nothing run or compiled)

Read in the Script Manager's help `jscript.chm`, `jkey.chm`, `JFW.chm`, `SettingsCenter.chm` (under `C:\ProgramData\Freedom Scientific\JAWS\2027\Locale\enu\Help`),
in the shipped scripts under `C:\ProgramData\Freedom Scientific\JAWS\2027\Scripts`, and in text stored inside the programs. FSDN's help file is not on the
computer, and Freedom Scientific's site refused every fetch with 403, which was not worked around.

- **Compiler**: `scompile.exe` in JAWS's program folder (`HKLM\SOFTWARE\Freedom Scientific\JAWS\2027`, value `Target`; x64 only). Its options, read from the
  program's own text: `--help`, `--verbose`, `--dir` (working directory), `--vs`, and the source file. **Not read**: where the `.jsb` is written, its exit codes.
  That needs one real run, with the owner's yes.
- **Folders**: the user's own scripts go into `%APPDATA%\Freedom Scientific\JAWS\<version>\Settings\<language>` (`enu` here; the registry's
  `PrimaryLanguage`); a file there is used in place of the shared one. Shared: `...\ProgramData\...\Scripts` (.jss .jsb .jsh .jsm) and `Scripts\enu` (.jsd .jkm).
- **Files**: `.jss` source; `.jsb` compiled, the only form JAWS loads; `.jsh` header; `.jsm` messages; `.jsd` what keyboard help says of each script;
  `.jkm` key map. A script file is named after the program's executable (`notepad.jss`); `Default.jss` holds for every program, and a user's own copy of
  it should hold only what is changed.
- **Key map**: sections `[Common Keys]`, `[Desktop Keys]`, `[Laptop Keys]`; a line is `Insert+F7=SelectALink`. A program's key wins over the default's.
- **.jsd entry**: `:script Name`, `:Synopsis`, `:Description`, `:Category`; keyboard help says the synopsis at one press and the description at two.
- **Language**: `Script Name ()` ... `EndScript`; `int function Name (int n)` ... `EndFunction`; `include "hjconst.jsh"`; `var int i, string s`; `if ... elif ...
  else ... endIf`, `while ... endWhile`, `for i=0 to n ... endFor`; comments begin with a semicolon. Speech: `SayMessage(outputType, long, optional short)`,
  `SayFormattedMessage`, `Say(string, outputType)`; `SayString` is documented as obsolete; output types are `OT_...` in `HJConst.JSH`. Where the user is:
  `GetFocus`, `GetCurrentWindow`, `GetWindowName/Class/Type`, `GetControlID`, `GetObjectName/Type/Value/State`, `GetAppFileName`. Events: `AutoStartEvent`,
  `AutoFinishEvent`, `FocusChangedEvent(handle, handle)`, `WindowActivatedEvent`, `KeyPressedEvent`, `NameChangedEvent`, `ValueChangedEvent`. The default
  is called by the same name, or `default::Name(...)`; a script with `PerformScript Name()`.
- **After a compile**: JAWS does not reload by itself; the shipped script `RefreshScripts` (Control+Insert+Escape) reloads the configuration without a restart.
- **Care**: `SpeechOff()` mutes speech until `SpeechOn()`; `Pause` inside a `While` loop freezes the computer; a `.jsb` of another JAWS version is refused
  ("not of the proper version"), so a script is compiled with the JAWS it is for. Taking the user's `.jsb` away brings the shared one back (inferred from the
  rule that the user's file wins; no document says it).

## Facts read for part G: the fork of Goose (github.com/joshknnd1982/goose, read on 2026-12-24 by a helper session; nothing changed)

- The fork has one commit of its own (2026-12-23), on `main` and on the branch `accessible-1.64.0` the release was made from: ten files, all prompts
  (`crates/goose/src/prompts/system.md` with its "# Accessibility" part, `subagent_system.md`, `tiny_model_system.md`, `apps_create.md`,
  `apps_iterate.md`), four insta snapshots under `crates/goose/src/agents/snapshots/`, and `README.md`. No file of the window was changed.
- The release `accessible-1.64.0-1` is the official Goose Desktop 1.64.0 with `goose.exe` built here with Rust and put in its place. GitHub Actions never ran
  on the fork. A change of a prompt or a built-in skill can be released the same way; a change of the window needs Node and pnpm, which are not on this
  computer, or GitHub Actions (`.github/workflows/bundle-windows.yml`, by hand, unsigned; whether it runs on the fork is not known).
- **Attaching files is there already**: a button in `ui/desktop/src/components/ChatInput.tsx` that has no accessible name (only an English tooltip
  "Attach file"), drag and drop, and `@` with a list of files. A file that is no picture is sent as its whole path in the message, and the model opens it
  with its tools; a picture is sent as a picture. The released 1.64.0 takes one file a time. The message box has no accessible name either.
- **Standing knowledge**: `crates/goose/src/prompts/system.md` goes with every request (3,354 bytes); built-in skills are Markdown files in
  `crates/goose/src/skills/builtins/` (front matter `name`, `description`, then the text), of which every request gets one line each and the text only
  when the model loads the skill: the place for long texts such as how screen reader scripts are made.
- **Asking before an install**: a fresh Goose is in the mode `auto`, where an install runs unasked unless the prompt tells the model to ask first; there
  is no "always ask before an install or a download". `smart_approve` asks for everything that does not only read.
- **Build**: Rust 1.99.0 (`rust-toolchain.toml`; this computer has 1.100.1), Node 24 and pnpm 10 for the window (neither is here).

## Part I, added by the owner while this was built (2026-12-24)

His words: "and no matter what the user wants to make, accessibility guidelines must be followed at all times, using all accessibility tools, libs,
dependencies for the platform and programming language used."

What follows from it: accessibility comes first in everything that is made, as the rule of 2026-12-22 has it (`claw/accessible.py`), and now also in what
is got for it: a library that a platform or a language needs to speak to a screen reader counts among what a task needs, is named in the one question of
part D, and is got like any other library. A script or add-on for a screen reader (part F) is held to the same. The existing check is extended; no second
one is built. The same sentence goes into the standing text of the fork of Goose (part G).

- [x] I. Accessibility libraries count among what a task needs; the rule is written into CLAUDE.md, the notes and the fork.

## Part J: a game played by ear (2026-12-24, the same afternoon)

The owner: "visionclaw plus visionclaw code plus my goose fork must be very smart and accurate generalizers, so if the user wants to make an audiogame, they must be perfectly capable of delivering on
that request."

- [x] J. Words for a game played by ear are read, also "audiogame" in one word; VisionClaw's own part for sounds (`claw/gamesound.py.txt`) goes into a Python project beside its part for speech; the
  note `audiogame` for Goose's model; the built-in skill `audiogames` in the fork, for every system and language.

Facts, each read or tried on the day:

- Windows' Media Control Interface, through `mciSendString` of `winmm.dll` (Microsoft Learn, "setaudio command" and "play command", read 2026-12-24): a file opened with `type mpegvideo` is a
  digital-video device, which knows `setaudio <alias> volume to <0..1000>`, `left volume to`, `right volume to`, and `play <alias> from 0 repeat`. "If there is only one channel", the right volume
  "has no effect": so a made sound is written with two channels and its place is written into the sound itself.
- Tried on the owner's Windows 11 at volume 0: three aliases played at once (`status <alias> mode` gave "playing" for each), a `repeat` went on after three lengths, `stop` ended it, `status length`
  gave the length in milliseconds. Python's standard library alone (`ctypes`, `wave`, `array`, `math`).
- Not tried: anything aloud; a sound file of one channel moved left or right; MP3; another Windows; a real model writing a game with the part; inside NVDA.
- What a model cannot do, and the part does for it: make a sound without a sound file, play several at once, and place one left or right.
