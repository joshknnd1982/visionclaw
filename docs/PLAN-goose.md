# Plan: a bridge between VisionClaw and Goose Desktop (2026-12-21)

**Status on 2026-12-21: being built.** The owner answered Q1 to Q16 (the part "The owner's answers"), Goose 1.64.0 was
installed on his computer with his yes, and the bridge (G3 to G7, and opening Goose from G8) is written and tested with
stand-ins, and measured with the real Goose and Qwen4 35B A3B outside NVDA. **Not done: anything inside NVDA, the audit
under NVDA (G1 a), a smaller model, and the fork's fixes (G2).** What follows is the plan as it was written, before
anything was built or downloaded. One thing was fetched for reading: a shallow copy of the source of the owner's fork, into the planning
session's own temporary folder, which is no part of this repository and was deleted when the plan was written. This plan
is what the owner says yes or no to, phase by phase. Phase G0 is his answers to the questions in the part "Questions
for the owner"; no code is written before them.

## VisionClaw code: say it in plain words (2026-12-22, the evening)

**A session that lost its memory works from this part.** It holds what Josh asked for that evening, in his words, what is done and what is
open. Tick a line only when it is true.

### His words

1. "visionclaw code should be smart enough to know that I want to code, run various terminal commands, or just chat, all based on user prompts,
   just like how fronteer cloud models do." No feature for each tool: "you should not have to add this individual feature."
2. "visionclaw code, chat, and all other prompt dialogs must really lean on the user's installed models to lean into user intent. this must be
   easy to use like various fronteer cloud webUI models."
3. "recognise when user wants to run some sort of termainl command, and just do it. then give user the results."
4. "know via user prompt whether user wants to code in python, c, c++, c#, java, android, rust, etcetera, download needed headless tools or have
   goose do it, and let user agentically vibe code, all locally, offline with local models. make it smart."
5. "visionclaw code must use goose for all coding if possible, android, c, java, python, c++ rust, etcetera. we must make this easy for user,
   while minimizing development time overall, testing is for remote github users, future pull requests etcetera."
6. Of NVDA add-ons: "yes, I want those through goose too. whatever makes things easy for the end-user." And: "the old addon writer can always be
   a fallback."
7. "upon user request, visionclaw code plus goose must be able to compile all kinds of programs for the end-user, too, with minimal prompting.
   visionclaw code must always assume unless explicitly told otherwise the user is an agentic vibe coder."
8. "visionclaw code plus goose must never expect end-user to be able to read code, nor should it ever expect the user to know how to write or
   understand code either."
9. "when all done, push, commit, release to my github as a full release." "when all done, install it in my nvda too."

### His answers

- May VisionClaw offer the seven tools through winget (Node.js, Microsoft's OpenJDK 21, Go, .NET 10, rustup, LLVM-MinGW, Android's platform
  tools)? "All seven (Recommended)": each only when it is needed and missing, and after a question every time.
- Whole Android apps with Google's own tools? "Yes, before releasing", and: "but we won't test android apps or the various platform tools. other
  users plus myself will test later ... I want the feature fully built and released as another full release, but untested because tests can come
  later along with pull requests. just implement the **untested feature itself.**"
- May the graphics card be used about 15 minutes to measure his Qwen3.5 9B? "Yes, go ahead (Recommended)".

### What holds because of it

- The user is never shown code to decide anything, never asked a question about code, files, libraries or tools, and never told to type a
  command as the only way on. Goose is told so in AGENTS.md of every new project. Said in plain words: what the program does, where the
  finished file is, the words that run it.
- Plain code decides where the words are sure; where they are open the user's own model is asked one small question (`claw/intent.py`).
- A command runs without a question; what deletes, installs, publishes, or reaches a phone or another computer is asked about.
- An NVDA add-on is written by Goose where it is set up, checked by VisionClaw after every round, asked about before it is turned on; the old
  writer takes over by itself where Goose is missing or did not get it through the checks.
- No tool beyond those named above, Ghidra with Java, Detect It Easy, Rizin and ilspycmd without his yes to it.

### The list

- [x] Code, commands, talk and the computer told apart (`claw/cmdline.py`, `talk.py`, `intent.py`)
- [x] A file named by its path is the file that is opened or run
- [x] The language read from the words, its tools looked for, offered where missing (`claw/languages.py`, `languagetools.py`)
- [x] Android apps: Google's packages, the first files, the build without Gradle (built, never tried)
- [x] NVDA add-ons through Goose, the old writer as the fallback (built, never tried)
- [x] "Compile my Garden program", "make this an exe", a source file by its path (built, never tried with a real compiler)
- [x] Finished programs of any language run by the project's name
- [x] The first measurement: 29 of 40 of `requests-mean.json` right with Qwen3.5 9B, one question to the user, 87 seconds
- [x] The second measurement, on wordings written after the corrections: 36 of 40
- [x] The description window hands on what is something to do
- [x] The help, the notes, the skill, CLAUDE.md, STATUS, TESTPLAN, WHERE-WE-ARE
- [x] Every test passes (172 test files, in a clean copy)
- [x] Commit, push, the full release 1.27.0 marked Latest; the notes say what was never tried
- [x] That build installed in his NVDA (17:25; he restarted NVDA himself)
- [ ] Then the walk through from G7a (`docs/TESTPLAN.md`)

## What was asked

The owner, 2026-12-21:

> first: we must make a markdown plan to implement the following features.
> next: audit goose desktop for accessibility to prepare for this new visionclaw feature.
> next: if needed, visionclaw code must also use git bash for more powerful coding features.
> next; the feature: claude must make a bridge, between visionclaw and goose desktop from https://goose-docs.ai/
> I forked goose into my own repo now... https://github.com/joshknnd1982/goose
> next: visionclaw must take care of installation and setup for the user, assume the user is an agentic vibe coder who
> cannot read code and who cannot write code.
> next: this is just a markdown plan for now.
> finally: push the plan to my GitHub in appropriate repo. do not work on any code yet. we are in the planning stage.

So this file holds, in his order: the audit of Goose Desktop for accessibility (from its source; the audit under NVDA is
Phase G1), whether Git Bash is needed and what for, the bridge, and the installation and setup that VisionClaw does for
the user. It is pushed to `joshknnd1982/visionclaw`, where every plan of VisionClaw is kept (`docs/PLAN-*.md`). Nothing
was pushed to the fork `joshknnd1982/goose`: it is as it was forked.

**Who it is for.** A blind person who works the computer with NVDA, the keyboard, speech and braille, and who has an AI
agent write programs for them ("vibe coding"): they say what they want in plain words, and they cannot read, write or
debug code. So nothing in this plan may make their success or their safety depend on looking at code (rule 6 of
`CLAUDE.md`), every step is reached in plain words, and what a command or a change does is said in plain words taken
from the thing itself.

## What Goose is

Read on 2026-12-21, and nothing of it run: the source of the owner's fork `joshknnd1982/goose` at its `main`, commit
`d7dcf763dfddd8e2fe123320fcee593c555406e6` of 2026-12-18 (the fork had no commit of its own yet, so this is upstream's
code); GitHub's API for upstream's releases and issues; winget's own list, asked on the owner's computer; the front page
of goose-docs.ai; and the overview of the Agent Client Protocol at agentclientprotocol.com. The documentation of
goose-docs.ai is kept in the repository (`documentation/docs`) and was read there. Paths below are in the fork.

| Fact | What was read | Where |
|---|---|---|
| A general-purpose AI agent that runs on the user's own computer: a desktop app, a command-line program, and a server other programs can drive | "goose is a general-purpose AI agent that runs on your machine"; "Desktop app, CLI, or your own app" | goose-docs.ai, front page |
| Apache 2.0; upstream is `aaif-goose/goose`, "part of the Agentic AI Foundation (AAIF) at the Linux Foundation"; about 58,000 stars; a release about every week (1.61.1 on 2026-11-26, 1.62.0, 1.63.0, 1.64.0 on 2026-12-17) | GitHub's API; `README.md`; `LICENSE` | repository, releases |
| **Windows x64 only.** No Windows build for ARM64 | "Windows ARM64 is not currently supported."; the release's file list | `download_cli.ps1`; release `v1.64.0` |
| The Windows files of 1.64.0: `Goose-win32-x64-setup.exe` (163,337,512 bytes, SHA-256 `0bda3a23...acaf96`), the portable `Goose-win32-x64.zip` (237,395,743), a CUDA zip (410,082,641), the command-line program alone `goose-x86_64-pc-windows-msvc.zip` (54,034,204), and `goose-acp-x86_64-pc-windows-msvc.zip` (9,753,982) | names, sizes and digests | GitHub's API, release `v1.64.0` |
| **winget has it**: `AgenticAIFoundation.gooseDesktop`, `AgenticAIFoundation.gooseCLI`, `AgenticAIFoundation.gooseACP`, each 1.64.0, each with the same address and SHA-256 as GitHub's release. Goose's own pages do not mention winget | `winget show`, on the owner's computer | winget |
| The installer is for the current user only, needs no administrator rights, takes `/S` for an install without questions into `%LOCALAPPDATA%\Programs\Goose`, makes a Start menu and a desktop shortcut, and does not start Goose. Removing it keeps the user's settings and sessions | "no administrator rights are needed"; "Unattended install" | `documentation/docs/getting-started/installation.md` |
| The installer is signed; the publisher is "LF Open Source, LLC" | `publisherName` | `ui/desktop/src/app-update.yml` |
| The desktop app is Electron and React. It starts the command-line program that comes inside it, `resources\bin\goose.exe serve --platform desktop --enable-scheduler --host 127.0.0.1 --port <a free port>`, with a secret in the environment, and talks to it over a WebSocket at `/acp` | the arguments and the environment of the child | `ui/desktop/src/gooseServe.ts` |
| **The language between the app and its backend is the Agent Client Protocol (ACP)**: JSON-RPC 2.0, with `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, the stream of `session/update` messages (pieces of the answer, tool calls, plans), and `session/request_permission`, which the agent sends when it wants to use a tool | the dispatch table; the protocol's overview | `crates/goose/src/acp/server/dispatch.rs`; agentclientprotocol.com |
| The same protocol over standard input and output: `goose acp`, one JSON message to a line. This is how another program drives Goose | "This is also how goose Desktop talks to its backend." | `documentation/docs/oi-kit/acp/index.md`; `test_acp_client.py` |
| **The desktop app can use a backend that another program started**: the environment variables `GOOSE_EXTERNAL_BACKEND`, `GOOSE_EXTERNAL_BACKEND_URL` and `GOOSE_SERVER__SECRET_KEY`, or the setting "Use external backend" | `getExternalBackendFromEnv` | `ui/desktop/src/main.ts`; `documentation/docs/guides/remote-goose-server.md` |
| A permission request offers four answers: allow once, allow always, reject once, reject always | `RequestPermissionRequest` | `crates/goose/src/acp/server.rs` |
| **Goose's own default is to approve every tool call by itself.** Three modes: `auto` ("Automatically approve tool calls", the default), `approve` ("Ask before every tool call"), `smart_approve` (a model decides what is sensitive) | `enum GooseMode`, `#[default] Auto` | `crates/oi-kit-provider-types/src/goose_mode.rs` |
| Run without a terminal (`goose run`), Goose cannot ask: in `approve` it fails with "Tool approval required in non-interactive mode", in `auto` it allows everything | the message | `crates/goose-cli/src/session/mod.rs` |
| Its makers say of the callbacks: "Permission callbacks are not a sandbox: goose's configured mode determines when approval is requested", and of the agent: "goose may follow commands found embedded in content even if those commands conflict with the task given to goose." | the sentences | `documentation/docs/oi-kit/acp/index.md`; `SECURITY.md` |
| Its tools for coding (the extension "developer"): `write`, `edit`, `shell`, `tree`, `read_image` | the list | `crates/goose/src/agents/platform_extensions/developer/mod.rs` |
| **On Windows its shell is `cmd` unless told otherwise**, and with `cmd` a command of several lines is refused. The environment variable `GOOSE_SHELL` chooses another: `powershell` or `pwsh`, or any shell that takes `-c`, which is how Git Bash's `bash.exe` would be used. Nothing looks for Git Bash by itself, and neither Git Bash nor WSL is required | `windows_shell`, `build_shell_command` | `crates/goose/src/agents/platform_extensions/developer/shell.rs` |
| All its files can be put under one folder of the caller's choosing: `GOOSE_PATH_ROOT` (an absolute path) gives `config`, `data`, `state` and `.agents` under it; the desktop app hands its environment on to its backend | `Paths::get_dir` | `crates/goose/src/config/paths.rs` |
| Without that, on Windows: settings in `%APPDATA%\Block\goose\config\config.yaml`, sessions in a database under `...\data\sessions`, logs under `...\data\logs` | the table of files | `documentation/docs/guides/config-files.md`, `logs.md` |
| A model on this computer can be reached three ways: a "custom provider", one JSON file that names an address in OpenAI's form and may say that no key is needed (`"requires_auth": false`); Ollama; and Goose's own built-in engine, which is llama.cpp inside Goose (`llama-cpp-2`, version 0.1.146), downloads models from Hugging Face, and also takes the path of a model file that is on the disk already | the provider's fields; the crate's README | `crates/oi-kit-providers/src/declarative.rs`; `crates/oi-kit-local-inference` |
| **It needs a model that calls tools.** "goose extensively uses tool calling, so models without it can only do chat completion." "goose performs best with fewer than 25 total tools enabled." Where it is told nothing, it takes a model's context to be 128,000 tokens | the sentences; `GOOSE_CONTEXT_LIMIT` | `documentation/docs/getting-started/providers.md`, `guides/managing-tools/tool-permissions.md`, `guides/environment-variables.md` |
| Other tools reach it as MCP extensions: a program it starts (`stdio`) or an address (`streamable_http`). A client that drives it over ACP can hand it MCP servers for one session (`mcpServers` of `session/new`), without writing anything into its settings | the schema; `session/new` | `documentation/docs/guides/config-files.md`; `crates/goose/src/acp/server.rs` |
| A link `goose://extension?...` may only start `cu`, `docker`, `jbang`, `npx`, `uvx`, `goose` or `npx.cmd`, so no link can make it start a program of VisionClaw's | `allowedCommands` | `ui/desktop/src/components/settings/extensions/deeplink.ts` |
| **What it sends by itself, with no setting that stops it in a stock build**: at every start of the command-line program, a request for a list of models to `https://models.dev/api.json`; at every start of the desktop app, a look at GitHub for a newer version (turning that off is decided when the app is built; `GOOSE_DISABLE_AUTO_DOWNLOAD` only stops the download) | `CATALOG_URL`; the updater | `crates/goose/src/model_catalog.rs`; `ui/desktop/src/utils/autoUpdater.ts`; `CUSTOM_DISTROS.md` |
| Its usage statistics (PostHog) are sent only where the user said yes to them, and `GOOSE_TELEMETRY_OFF=1` forces them off. An extension started with `npx` or `uvx` is first looked up at `api.osv.dev`. A new session is given a name by one more question to the model, which `GOOSE_DISABLE_SESSION_NAMING` turns off | the code | `crates/goose/src/posthog.rs`; `crates/oi-kit-agent/src/mcp/malware_check.rs` |
| A file `AGENTS.md` or `.goosehints` in the folder it works in is read into its instructions when a session starts | `CONTEXT_FILE_NAMES` | `documentation/docs/guides/context-engineering/using-goosehints.md` |
| It takes dictation in the desktop app (a Whisper model on the computer, or a cloud service). It has no speech output of its own | the page on dictation; a search of the app's source for speech output, which found none | `documentation/docs/guides/sessions/in-session-actions.md`; `ui/desktop/src` |
| Upstream's rules for changes: "Do not begin implementation or open a pull request until the issue has reached **Ready**"; code written with AI is welcome where its sender reviewed it and answers for it | the sentences | `CONTRIBUTING.md`, `AGENTS.md` |
| Accessibility upstream: two open reports (#11566, screen reader support in the terminal; #8288, low vision in the desktop app); a pull request that improved the first screen for screen readers (#10021) was closed without being merged | GitHub's API | `aaif-goose/goose` |

## What fits, and what does not

**What fits.** Goose is a separate program under a licence that allows changing and passing on. It is driven through a
documented protocol over standard input and output, so VisionClaw can start it, read every step it takes, answer every
question it asks, and stop it, the same way it runs its own engine. It can keep all its files in a folder VisionClaw
names. It takes a model at an address on this computer with no key, which is what VisionClaw's engine is. winget
installs it for the current user without administrator rights. And its desktop app can be pointed at a backend that
VisionClaw started, so that VisionClaw may hear what happens in the window the user works in.

**What does not fit VisionClaw's rules as Goose comes, and what the plan does about each.**

| Goose as it comes | VisionClaw's rule | What the plan does |
|---|---|---|
| Approves every tool call by itself | The user has the final say; what changes something is asked about | The setup sets `approve`, reads it back before every task, and starts no task where it is not `approve` (rule 4 below) |
| Asks a list of models from models.dev at every start, and looks for a newer version | Local only | Said in the question before the install; the owner decides whether that is enough (question Q3) |
| Hands a model one large open-ended job | Bite-size steps; small models first | VisionClaw hands over one small job at a time and checks it before the next; what to expect of the user's model is measured (G1) and said before a task |
| Runs shell commands that no parser of VisionClaw's read | A script runs only when plain code can explain it | With PowerShell as Goose's shell, every command Goose asks to run is read by PowerShell's own parser and said in plain words before the user answers (the part "Git Bash") |
| Its questions show code and commands as they are | The user cannot read code | Every question is VisionClaw's, in plain words made from the request itself |
| Built and tested for large models with a context of 128,000 tokens | VisionClaw adapts to each user's hardware and model | The context Goose is told is what the engine really holds here; few tools; honest sentences about speed |

## The accessibility of Goose Desktop: an audit from its source

**What this audit is.** The source of the desktop app (`ui/desktop`, version 1.64.0, the commit named above) was read
on 2026-12-21, for a person who works Windows with NVDA, the keyboard, speech and braille and without sight. Counts are
searches over the 246 component files that are no tests. **Nothing was run.** What a library does when it runs (Radix,
react-select, react-toastify) is taken from what those libraries are known to do; their code is not in this copy and
was not read. So this audit
says what the code holds; what NVDA says and does in the running app is the audit of phase G1, with the owner, and the
last list of this part is its checklist. The findings marked "checked" were read again in the source by the session
that wrote this plan; the others rest on the helper session's reading and its counts.

**What it is built of.** Electron 45.4.1 and React 19; controls from Radix (dialog, menu, tabs, switch, select, tooltip,
collapsible and others), which bring roles and keyboard handling of their own; react-select for the lists of providers
and models; react-toastify for messages that pop up; 17 languages. Its lint rules have no accessibility plugin, and it
has no accessibility test (`ui/desktop/eslint.config.js`, `package.json`), so nothing guards what is right today.

**What should work with NVDA as it is** (to be confirmed in G1):

- The main window has Windows' own frame and a real menu bar: File (New Chat, Ctrl+T; New Chat Window, Ctrl+N; Open
  Directory, Ctrl+O), Edit (Find, Ctrl+F), View (Toggle Navigation, Ctrl+/), Window, Help.
- The message box is a real text field that takes the focus by itself; Enter sends, Shift+Enter makes a new line,
  Ctrl+Up and Ctrl+Down go through earlier messages while the box is empty. Ctrl+Alt+G, from any program, brings Goose
  to the front with the focus in the box.
- An answer is real web text: headings, lists, links and code can be read in browse mode. Each message has a Copy
  button with a name.
- The buttons that answer a permission question are real buttons with words: "Allow Once", "Always Allow", "Deny".
- The Settings pages are tabs with a heading for each page and for each setting. The Extensions page has named
  switches. The shortcuts can be changed there.
- Every picture has a text.

**What will be trouble, the most serious first.** "Fork" is the fix in the app's own code (phase G2); "VisionClaw" is
what VisionClaw can do for the app as it comes.

| # | What a blind keyboard user meets | Where in the source | Fork | VisionClaw, meanwhile |
|---|---|---|---|---|
| 1 | **The first screen cannot be worked with the keyboard.** "Use a Local Model" and "Connect to a Provider" are areas that only take a click: no role, no place in the Tab order, no key. Nothing else is on the screen until one is clicked. (checked) | `src/components/onboarding/ProviderSelector.tsx`, lines 144 to 180 | Make them buttons | The setup writes the provider before the app is first opened, so that this screen is not shown; G1 confirms that it is skipped |
| 2 | **A new answer is not announced.** The conversation has no live region; "goose is thinking", "goose is waiting" and the end of an answer are silent. In all of the app, seven places announce anything, none of them the conversation. (checked) | `BaseChat.tsx`, `MessageList.tsx`, `LoadingGoose.tsx` | Announce the state (working, waiting for you, done) and the finished answer; never every piece as it streams | A task through VisionClaw is spoken by VisionClaw (B2); for the window, VisionClaw listens on the shared backend where that works (B4), else a hotkey reads the newest answer |
| 3 | **A permission question is silent and does not take the focus**, and a question an extension asks runs out after 300 seconds. As Goose comes, there is no question at all: the default mode allows everything. (checked) | `ToolCallConfirmation.tsx`, `ToolApprovalButtons.tsx`, `ElicitationRequest.tsx` | Announce it; a key that goes to it | The setup sets the asking mode; VisionClaw asks the question itself, in plain words (B2) |
| 4 | **No key stops a running answer.** There is a Stop button, shown only while the message box is empty; otherwise the user types a word such as "stop" and sends it. (checked) | `ChatInput.tsx`, lines 1819 to 1830; `utils/interruptionDetector.ts` | A key, changeable with the others | NVDA+Alt+X for a task VisionClaw started |
| 5 | **Earlier chats cannot be opened with Tab**: the recent chats of the sidebar and the cards of the session history only take a click. The one real button that opens a session opens it in a new window and is named by a tooltip only | `Layout/NavigationPanel.tsx`, `sessions/SessionListView.tsx` | Make them buttons or links | "Open my last Goose session" through the protocol (`session/list`, `session/load`) |
| 6 | **Fields without a name**: the message box (its only text is a hint about keys, checked), the fields for a provider's key and address, the provider list, five search fields. A mistake in a field is not tied to the field and not announced | `ChatInput.tsx`; `settings/providers/modal/subcomponents/forms/DefaultProviderSetupForm.tsx` | Give each its label; tie the error to the field | The user never needs these fields: the setup writes the provider |
| 7 | **16 of 18 switches have no name**, among them every switch of the App settings and of the shortcuts; the choices of the approval mode and of the response style have none either | `settings/app/AppSettingsSection.tsx`, `settings/keyboard/KeyboardShortcutsSection.tsx`, `settings/mode/ModeSelectionItem.tsx` | Tie each to the heading beside it | The settings that matter are set by VisionClaw's setup, in words |
| 8 | **About 17 buttons show only an icon and have no name**, among them Attach, Microphone and Diagnostics beside the message box; about 24 more are named by a tooltip only | `ChatInput.tsx`, lines 1716 to 1815, and the list in the appendix | Name them | Object names (NVDA+Shift+Alt+B names one from its picture) |
| 9 | **The field that records a new shortcut takes every key, Tab and Escape too**, and has no role or name: pressing Tab to move on records Tab as the shortcut | `settings/keyboard/ShortcutRecorder.tsx` | Escape leaves, Tab moves on, a name | A sentence in the skill that says so |
| 10 | **13 windows that are drawn over the page are no dialogs to a screen reader**: no role, and the focus can leave them (recipes, schedules, the settings of the approval mode, diagnostics) | `ui/BaseModal.tsx` and twelve more | Use the app's own Radix dialog | None |
| 11 | **The focus is pulled into the message box** after every change of the chat's state, and by any letter pressed on a control that takes no text | `BaseChat.tsx`, lines 360 to 373; `hooks/useFocusOnTyping.ts` | Not while the user is somewhere else | None; G1 finds out how much it disturbs reading |
| 12 | Escape closes the whole Settings page; the list that opens for `@` and `/` does not say which item is chosen; messages have no heading to jump by; the window's title never changes; the page says no language; a message that pops up is gone after 3 to 5 seconds, with its buttons; the progress of a model download is silent | `settings/SettingsView.tsx`, `MentionPopover.tsx`, `MessageList.tsx`, `index.html`, `App.tsx` | One small fix each | The skill says the keys that do work |
| 13 | Only with the mouse: the width of the sidebar, quoting a marked part of an answer, the order of waiting messages, a chat's details (shown only in a tooltip) | `Layout/AppLayout.tsx`, `BaseChat.tsx`, `MessageQueue.tsx` | Later | None needed for coding |

**The running window, read on 2026-12-22.** The real Goose 1.64.0 was started on a Windows desktop of its own, with
settings of its own and a stand-in for the model, and 31 of its windows were read through IAccessible2 with NVDA's own
library, the way NVDA reads them (`tests/live_goosewindow.py`; what was read is in `tests/goosewindow.json`). It was not
under NVDA. An app module for NVDA was built from it, `addon/appModules/goose.py` with the plain code
`claw/goosewindow.py`.

| Row | What the running window showed | What the app module does |
|---|---|---|
| 1 | Confirmed; after VisionClaw's setup the first screen is not shown | Both areas are buttons for NVDA; B and Enter reach them |
| 2 | Confirmed: no live region in the conversation | The answer is said a paragraph at a time, and that Goose has finished |
| 3 | Confirmed: the focus stays in the message box. While it waits, the tool's button already says "Tool status: success" | The question is said; Alt+2 reads it and goes to the answers; the button says it was not run yet |
| 4 | Confirmed | Alt+5 presses Stop, Alt+4 says what Goose is doing |
| 5 | Confirmed; their own default action opens them | Alt+6 lists the sidebar's chats; B reaches chats and cards |
| 6 | Confirmed for the message box, the lists of Switch models, a new extension, a schedule's time. The fields of a new recipe and a schedule's name have names | Named by the text beside them; a list also says what is chosen |
| 7 | Confirmed: no switch of App and Keyboard, no choice of the mode or the style has a name | Named by the heading of their row |
| 8 | Confirmed; the actions of a chat in the history have names | Named by where they stand; "Edit", "Change", "Configure" are said with their row |
| 9 | Not tried | Nothing |
| 10 | Confirmed for diagnostics, a new recipe, a new schedule, a chat's name. The permission rules are a real dialog. The focus is put into the chat's name only | Said as a dialog with its title; the focus is put into it |
| 11 | Seen: after an answer the focus is in the message box | Nothing |
| 12 | The list of / and @: confirmed. Messages without a heading: confirmed | The item reached is said; D goes from message to message. Escape and the messages that pop up are as they were |
| 13 | Not tried | Nothing |

**What cannot be known without running it under NVDA** (the checklist of G1):

- Whether NVDA sees the page at all without help, and reads it as a web document with browse mode.
- Whether NVDA's Enter in browse mode, or its keys that click the mouse, work the areas that only take a click (rows 1
  and 5). If they do, row 1 is an inconvenience and not a wall.
- Whether Ctrl+, opens Settings on Windows (the code adds it to a menu that may not exist there).
- How NVDA behaves while an answer streams in, together with the focus being pulled away (row 11).
- Whether Shift+Tab from the message box reaches the permission buttons, as the order of the page suggests.
- Whether a message that pops up is spoken, and whether its buttons can be reached in time.
- How the buttons named only by a tooltip, and the two lists made with react-select, are read and worked.
- Whether NVDA passes Escape on to the Settings page when the user only wants to leave focus mode.
- Whether the two keys that work from any program (Ctrl+Alt+G, Ctrl+Alt+Shift+G) collide with NVDA's or the owner's own.
- The installer's own window; the icon in the notification area; the small Quick Launcher window, which has no frame.
- Dictation together with NVDA's speech: whether the microphone hears NVDA.
- Goose's command-line program in a terminal under NVDA: its spinners and its menus worked with the arrow keys.

**What follows from the audit for this plan.**

1. **The user must never have to pass the first screen, type a key into an unnamed field, or find the approval mode
   among unnamed choices.** The setup does all three by plain code before the app is first opened.
2. **Speech must not depend on the app's page.** A task handed over through VisionClaw is spoken and asked about by
   VisionClaw (B2), so the main way works on the day the bridge is built, before any fix of the fork exists.
3. **The fixes of the fork are few and small, and most are a name or a role.** Rows 1 to 9 are the first round of G2.
   They help every blind user of Goose, so each is offered to Goose's makers, in the way their rules ask.
4. **Nothing is called accessible from this reading alone.** Each row is confirmed or struck under NVDA in G1, and each
   fix is tried under NVDA with the owner before it is called a fix.

## Git Bash: is it needed, and what for

The owner asked: "if needed, visionclaw code must also use git bash for more powerful coding features." "Git Bash" is
three things that come with Git for Windows, and the answer is not the same for each.

**Read on the owner's computer on 2026-12-21, reading only:**

| Fact | Where |
|---|---|
| Git for Windows 2.56.1.2 is installed in `C:\Program Files\Git` | the registry, `HKLM\SOFTWARE\GitForWindows` (`CurrentVersion`, `InstallPath`) |
| `git.exe` is on the PATH (`C:\Program Files\Git\cmd`); `bash.exe` 5.3.20 is in `C:\Program Files\Git\usr\bin` with about 350 other programs and scripts, among them `grep`, `sed`, `awk`, `find`, `diff`, `patch`, `sort`, `tar`, `xargs`, `ssh` and `perl`; that folder is not on Windows' PATH as Git installs it | `where`, the folder's listing |
| GitHub's own command-line program `gh` 2.103.2 is installed and signed in | `gh --version`, `gh auth status` |
| winget names Git for Windows `Git.Git`: GPL 2.0, an Inno Setup installer from `github.com/git-for-windows/git/releases` with a SHA-256; it comes with Git Credential Manager, which signs in to GitHub through the user's browser | `winget show --id Git.Git -e` |
| VisionClaw today: in a PowerShell script, `git status`, `log`, `diff`, `show` and other commands that only look are sorted as looking; `clone`, `pull` and `fetch` are refused as reaching another computer; `commit` and `push` are "not done by VisionClaw in this version"; and `bash` is refused, because a program that runs a text as code cannot be explained | `claw/pscheck.py` (`p_git`), `claw/psrules.py` |
| VisionClaw's catalog of tools it may download has one entry, Microsoft Coreutils; a tool that is on the computer already is found where it is | `claw/toolpacks.py` |

**1. Git itself: needed.** A person who cannot read code cannot look at what an agent wrote and take a wrong part out
by hand. What they need instead is a way back: a restore point before every task, a plain sentence on what changed, one
word that puts everything back, one that keeps it, and one that publishes it. Git does exactly these. So VisionClaw
uses `git.exe` itself, by plain code: by its full path (read from the
registry key above, else the PATH), with a list of arguments and no shell, in a job that can be stopped, for a fixed
table of jobs (the part "The bridge", B5). No model writes a git command, and a project's own hooks are never run by
VisionClaw's calls. Where Git is not on a user's computer, it is offered through the tools catalog as a second entry
(`Git.Git` through winget), after the question that names every change. **That entry needs the owner's yes** (question
Q8), as the rule on the catalog says.

**2. The Unix tools that come with Git: not needed for the bridge, cheap and useful.** VisionClaw already uses a tool
the user names where it is on the computer, and says what is closest where it is not (Phase 5 of
`docs/skillschain.md`). The proposal: `claw/toolpacks.py` also looks in Git for Windows' `usr\bin`, so that `grep`,
`diff`, `find` and the like are there for every user who has Git, without a download. Only the tools and options of
`toolpacks.NATIVE`, which only read; each option used only after the installed tool's own `--help` named it; called by
full path with a list of arguments. A script still cannot call them: the checker's tables are not loosened.

**3. bash as a shell: not required by Goose, and not proposed for VisionClaw's own scripts.**

- *For Goose.* Goose's shell on Windows is `cmd` unless `GOOSE_SHELL` says otherwise, and `cmd` refuses a command of
  several lines, so the setup must choose a shell. The choice is between Windows PowerShell and Git Bash's `bash.exe`.
  **The proposal is PowerShell, for one reason that weighs most for this user: VisionClaw can say what a PowerShell
  command does, and cannot say what a bash command does.** VisionClaw has PowerShell's own parser (`claw/pscheck.py`),
  tables that sort every command (`claw/psrules.py`) and sentences made from both (`claw/psdescribe.py`); with them,
  "Goose wants to run a command" becomes "it would delete the folder build inside your project". For bash there is no
  such parser to ask: `bash -n` only says whether a text is bash at all. Against it stands that models have seen far
  more bash than PowerShell and may write it better; G1 measures both shells with the owner's models on the same small
  tasks before the default is fixed. Git Bash stays the user's choice in a combo box (rule 5 of `CLAUDE.md`), with its
  cost said in plain words: with it, a command is read out as it is written and VisionClaw cannot say what it does.
  Windows PowerShell 5.1 is on every Windows; `pwsh` is used only where the user has it and chooses it.
- *For VisionClaw's own script loop.* PowerShell stays the one way a script of VisionClaw's runs (`claw/psflow.py`:
  "Never build a second way"). A bash runner would need a reader of its own, written in Python, that accepts only what
  it can read for certain (plain commands, pipes, quoted texts; no substitution, no `eval`, no loops, no functions) and
  looks every command up in tables as `psrules` does. That is a large piece of work with a case in the tests for every
  rule, and what would run is far less than bash. **Not planned.** It is phase G9, built only if G1 shows that the
  models do the same small jobs clearly better in bash, and only with the owner's yes (question Q13).

So "if needed" comes out as: Git, yes; Git's tools, offered where Git is; bash scripts, only as Goose's shell where the
user chooses it, and not inside VisionClaw.

## The bridge

Five parts. Each stands on a fact of the table above, and each is tried in G1 before it is built.

```
  the user's words (Ask VisionClaw, the chat, by voice)
          |
      VisionClaw  (inside NVDA: plain code, questions, speech and braille)
        |     |          ^                         ^
   B2 tasks   B5 git     | B3 tools for Goose      | B1 the model
   (ACP)      (restore   | (MCP on 127.0.0.1)      | (llama.cpp's server
        |      points)   |                         |  on 127.0.0.1)
        v                |                         |
      goose.exe  (Goose's backend, a separate program) ------> the project folder
        ^
        | B4 the same backend, shown in the window
      Goose Desktop  (made workable with NVDA: the fork's fixes, VisionClaw's help)
```

### B1. The model: Goose uses the model VisionClaw already runs

Goose is given VisionClaw's own engine as a "custom provider": one JSON file that names
`http://127.0.0.1:<port>/v1/chat/completions`, says that no key is needed, and names the model with the context the
engine really holds. Nothing leaves the computer, the user downloads no second model, and every chip VisionClaw's
engine can use through Vulkan is used.

What the engine needs for it, each a named piece of work in G4:

- **A state "serving Goose"** in `claw/runtime.py`: the chosen model stays loaded with one context size for as long as
  a Goose task runs, instead of being resized for each question as VisionClaw's own questions are. The size comes from
  `runtime.contextCeiling` and from what G1 measures of Goose's first request (its instructions and the descriptions of
  its tools), never from a number written for one computer.
- **Turn-taking.** The engine has one slot (`-np 1`). While Goose works, a request of the user to VisionClaw waits its
  turn or, where the memory allows, is answered by the other model; the user is told which, by `claw/busy.py`. Never two
  large models loaded because of Goose without `claw/fitcheck.py` saying that they fit.
- **The address.** VisionClaw starts Goose's backend itself (B2), so it hands the engine's address over when it starts
  it. Where the desktop app is started from the Start menu instead, the provider file must hold an address that is still
  true: either the engine keeps one port for Goose, or VisionClaw writes the file again when the engine starts. Decided
  in G4 from what G1 shows.
- **A key of VisionClaw's own making** for the engine while it serves Goose (`--api-key`, which the engine's help
  names), so that no other program on the computer uses the model through the open port. Proposed; measured for cost,
  which should be none.
- **Tool calling.** llama.cpp's own page (`docs/function-calling.md` at build 13581) names Qwen 2.5 and Qwen 2.5 Coder
  among the models whose own way of calling tools it knows, and falls back to a general way for a model it does not
  know, which "may consume more tokens and be less efficient". Qwen3.5, Qwen4 and Gemma 4 are not on that page. **Which
  of VisionClaw's models call Goose's tools rightly is not known until G1 tries each one that is on the disk.**

Two other ways are kept as the user's choice, never the default:

- **Goose's own built-in engine**, given the path of a model file VisionClaw downloaded. No second download, but a
  second llama.cpp of another age (it may not know the newest kinds of model), a second copy in memory when VisionClaw
  has the model loaded too, and whether Goose's standard Windows build uses the graphics card at all is not known
  (its release has a CUDA build for Windows and Vulkan builds only for Linux). G1 reads it.
- **A provider of the user's own**: a cloud model, or Claude Code or Codex through Goose's ACP providers. That is the
  user's doing in Goose's own settings, with a key the user types into Goose's own field. **VisionClaw never types,
  reads, keeps or logs a key.** Whether VisionClaw's setup may offer this at all is the owner's decision (question Q4);
  if it may, VisionClaw says plainly, before a task and once for a session, that the request and the code then leave the
  computer, and its own tools for Goose that tell where the user is or look at the screen stay off unless the user says
  yes for that session (B3).

**What to expect is said before it is promised.** Goose's loop gives a model one long job with many tools, the opposite
of VisionClaw's small steps. It is likely, and not measured, that a small model often loses its way in it. So G1
measures the smallest and the largest model on the owner's disk on small tasks written before anything is run, the
result goes into
`advice.MEASURED`, and before a task VisionClaw says in one sentence what was measured for the model in use on a
computer like this one, or that nothing was.

### B2. Tasks: VisionClaw hands a job to Goose and stays in charge of every question

VisionClaw is an ACP client, in plain Python (`claw/acp.py`, no NVDA imports, so it is tested with plain Python against
a scripted stand-in for Goose). It starts `goose.exe acp` as a child the way it starts every child: full path, a list
of arguments, no shell, no window, in a job object that ends it with everything it started; the environment it gets is
written by plain code (the mode, the shell, telemetry off, the model's address) with nothing of the user's secrets in it.

One task, step by step:

1. **Before it starts, by plain code**: Goose is here and is a version VisionClaw was tested with; the folder to work in
   is a project folder inside the user's own folders (never VisionClaw's data, NVDA's folders, Windows' folders, or the
   whole home folder); the model is loaded; a restore point is made (B5).
2. `initialize`, then `session/new` with the project folder and VisionClaw's own tools (B3), then the mode is set to
   `approve` and **read back**. Where it is not `approve`, the task does not start, and that is said.
3. `session/prompt` with the user's own words, whole.
4. **What comes back is said as it comes**: the answer a sentence at a time through `claw/sentences.py`, as every
   answer; a tool call as one short step made by plain code from its kind and its target ("Goose is writing the file
   app.py"); the model's thoughts are not spoken and are in the box Last task. The task is a job on `plugin.board`, so
   status updates, NVDA+Alt+P and NVDA+Alt+X work as for every request.
5. **Goose asks VisionClaw before every tool call, and VisionClaw answers each request by plain rules or puts it to the
   user in plain words.** Goose's own question, which shows the tool's name and its arguments as they are, never
   reaches the user.
   - *Only looking, inside the project folder* (the folder's tree, a file read): allowed by plain code and said as a
     step ("Goose is reading app.py"), as VisionClaw's own tools that only read are not asked about. A read outside
     the project folder is asked about.
   - *A file written or changed*: said as its name and folder, whether it is new, and how many lines come and go,
     counted by plain code from the request's own content; never the code itself unless the user asks to hear it.
     Outside the project folder it is asked about every time, whatever the settings say. Inside it, where a restore
     point stands behind it, how often is asked is the owner's decision (question Q16); the proposal is the one he
     chose for VisionClaw's own general loop on 2026-12-12: one yes for the task, then each change said as it is made.
   - *A command*, with PowerShell as Goose's shell: read by PowerShell's own parser and said as VisionClaw says its own
     scripts. A command proven to only look follows the user's setting `psAsk` (asked, unless the user chose
     otherwise). A command that changes something is asked about every time, whatever the settings say. A command
     VisionClaw's tables refuse for its own scripts (deleting for good, security settings, start-up entries, ending
     NVDA) is answered with "reject" by plain code, and the user is told why. A command plain code cannot explain is
     the owner's decision (question Q6); the proposal is a question that says so, with No as its default.
   - *The answers*: Allow this once, No, Stop the task. "Allow always" is never offered for something that changes
     anything. The yes is for the exact request that was asked about.
   - A tool call that Goose made without asking means Goose is not in the mode VisionClaw set: the task is stopped and
     the user is told.
6. **When it ends**: why it ended, in plain words; what changed in the folder, counted by plain code from git (B5), not
   taken from what the model says it did; then the model's last answer. A task that stopped early is said to have
   stopped, with what was done.
7. **Stop**: NVDA+Alt+X sends `session/cancel`; a backend that has not stopped after a short wait is ended by its job.
   The waits follow the computer (`claw/pace.py`).

**What starts a task is the user's own message, and nothing else**: "ask Goose to ...", "have Goose ...", "with Goose,
...". Plain code reads it (`goose.wish`), kept narrow: the bird, a how-question and a question about Goose are no task.
Where the words ask for a program, an app or a website to be written and do not name Goose, the setting "Hand coding
projects to Goose" decides: Ask me (proposed default), Always, Only when I name Goose (question Q12). A line of a file,
a web page or an answer never starts a task, and what Goose's model writes is text to read, never an instruction to
VisionClaw.

**One small job at a time.** A request of several things is split by VisionClaw's own planner as always; each part
that is Goose's goes over as one task with a limit of turns, and plain code checks it (the files are there, the program
starts, the tests the project has pass) before the next part goes over. A job that failed is reported, not built on.

**Where it is talked to.** One job from the Ask VisionClaw window; a conversation of many turns in the VisionClaw chat
(each message one `session/prompt` of the same session). Both use the one tool underneath. No new window is planned.

**`goose run` is not used** for anything that can change something: without a terminal it can only allow everything or
fail.

### B3. VisionClaw's tools for Goose: so that what Goose builds is checked with a screen reader's facts

VisionClaw offers Goose a small MCP server: an address on 127.0.0.1, a free port, a token made when it starts, handed
to Goose for one session through `session/new` (the protocol carries headers for it), so that nothing is written into
Goose's settings. It is a thread of VisionClaw's own Python inside NVDA, with Python's standard library; nothing of
Goose runs inside NVDA. The MCP messages are read from the specification on the day they are written, never from memory.

The first tools, all of which only look or speak:

| Tool | What it gives Goose | Limits |
|---|---|---|
| `tell_user` | One or two sentences spoken and shown in braille by VisionClaw's own voice | Never while a question is open; not more often than a named limit; the text is text, never an instruction |
| `ask_user` | A question in VisionClaw's own question window, with the choices given | It begins "Goose's model asks:"; the answer goes back as text |
| `where_is_user` | The program, the window's title, and the kind, name and states of the control NVDA is on | Never what is typed in a field; nothing in a private place |
| `check_accessibility` | VisionClaw's own inspection of the window in front or of a web page: controls without a name, what the keyboard cannot reach, states that are missing | Reads NVDA's facts; presses nothing |
| `look_at_screen` | One question about the window in front, answered by VisionClaw's model that sees, said to be read from a picture | Not with the screen curtain on; nothing in a private place |
| `nvda_lookup` | Passages from NVDA's own help and the developer guide, found by plain code | The same passages `look_up` gives |

`check_accessibility` is the reason for this part: an agent that builds a window or a web page for a blind person can
ask what a screen reader would find in it, and correct it, before the user ever meets an unlabelled button. The
project's `AGENTS.md` (B5) tells it to.

What keeps it sound:

- **Whatever arrives here is a model's words, never the user's.** No tool with `changes=True` is offered in the first
  release. If one is ever added, it goes through its own check and its own question, which says that Goose's model
  chose it, whatever the settings say.
- **Only Goose started by VisionClaw may call it**: the token is made for one session and handed over in memory.
- **With a model that is not on this computer**, `where_is_user`, `check_accessibility` and `look_at_screen` are off
  unless the user said yes for that session, after a sentence that says what then leaves the computer.
- Nothing is learned from what these tools return, and nothing of them is given in a private place
  (`learnrules.privateReason`).

### B4. Goose Desktop itself: the window the user can also work in

Three things together make the desktop app workable; none of them alone is enough.

1. **The fork's fixes at the source** (the part "The accessibility of Goose Desktop", phase G2): names for controls
   that have none, an announcement for an answer that is being written and for a permission question, keys for what
   only the mouse does. A fix in the app's own code helps every blind user of Goose, with or without VisionClaw.
2. **VisionClaw starts the desktop app** ("open Goose") with the environment the setup needs: the mode, the shell,
   telemetry off, the automatic download of updates off, and the model's address. Where G1 shows that it works, also
   with `GOOSE_EXTERNAL_BACKEND`, pointing the app at a backend VisionClaw started with a secret of its own making: then
   VisionClaw is a second client of the same backend and can say the answer and the questions of the very session the
   user sees in the window, whatever the app's own page tells NVDA. **Whether a second client is sent the messages of a
   session another client is working in is not known; G1 tries it.** If it is not, this stays the fork's work (fix 1).
3. **VisionClaw's own help while the app is in front**, all of it data and none of it generated code: a skill
   `goose-desktop` with the app's keys (read from the app and its documentation on the day, never from memory), a row in
   `claw/apptypes.md`, a hotkey that reads the newest answer and one that goes to the message box (app helpers, as
   `helpers.json` keeps them), object names for what is left without a name, and the map of its windows
   (`program_access`).

Sessions are Goose's own: a task started from VisionClaw and a session started in the desktop app are kept in the same
store, so each should be found from the other side. Tried in G1.

### B5. The project folder and git: a way back that needs no reading of code

- **"Start a coding project called Garden"**: a folder in the user's own folders (Documents\Projects unless the words
  name another place), asked about once, never over a folder that is there; `git init`; and a file `AGENTS.md` that
  Goose reads into its instructions at every session. That file is written by plain code from a fixed text and the
  user's own words. It says who the program is for: a blind person who uses NVDA, the keyboard, speech and braille; so
  every control gets a name, everything is reached by the keyboard, nothing is told by colour alone, and a window or
  page is checked with `check_accessibility` before the work is called done. It is the user's own file and says so at
  its top.
- **A restore point before every task**: where the folder holds changes that are not kept yet, plain code keeps them
  first. Asked about once for a project (question Q9), then done and said.
- **"What did Goose change?"**: files new, changed and gone, with the number of lines, from git by plain code. "Explain
  the change in app.py" is a model's wording, said to be the model's.
- **"Undo that"** puts the folder back as it was at the restore point, after a question. What is taken back is set
  aside by git, not deleted, and "bring back what I undid" brings it back. A `goose:` entry in the list of changes, so
  that VisionClaw's one "undo that" covers it.
- **"Keep it"** keeps the work under a name plain code makes from the task's own words.
- **"Publish it to GitHub"**: asked every time, saying whether the place is private (the proposed default) or public
  and under which name. The sign-in is the user's own, in their browser, through Git's credential manager or GitHub's
  own program; VisionClaw never types a password or a token. Whether GitHub's program `gh` becomes a third entry of the
  tools catalog is part of question Q8.
- All of it is `git.exe` by plain code (`claw/gitjobs.py`): a fixed table of jobs, each with its read-back; never a
  shell; the project's own hooks not run; nothing outside the project folder; a push never forced.
- **A folder that came from somewhere else** (downloaded, unpacked or cloned) may hold a file of instructions that
  Goose reads as its own, written by a stranger. Before the first task in a folder VisionClaw did not make, it says so,
  names the instruction files it found there, and asks.

## Installation and setup, done by VisionClaw

The user says "set up Goose", or presses the button "Set up Goose for coding" in VisionClaw's settings. "What can you
download for me" names it. Since 2026-12-22, at the owner's word ("Yes, offer it then"), a job for Goose or "open Goose" while it is
missing brings the same question, and after a yes the job goes on (`goosetools.needGoose`). From then on the user answers questions in plain words and types nothing.

1. **A look, which changes nothing.** Is this Windows on x64 (Goose has no build for ARM64: said, and nothing more is
   done)? Is Goose here already, and which version? Is Git here? Is there room on the drive? Which models are on the
   disk, which would do this job, and does the memory hold one with the context Goose needs?
2. **One overview, said before anything is asked**: what Goose is, in two sentences; what would be installed, its
   version, its size, where it comes from, its licence, that it is for this user only and needs no administrator
   rights; what it puts on the computer (a folder, a Start menu entry, a desktop shortcut); **what Goose sends by
   itself** (the request to models.dev at every start, the look for a newer version); what VisionClaw sets (below); how
   it is removed; and what to expect of the model in use.
3. **The question**, always asked (`mustAgree`): yes or no. Where Git is missing, a second question for Git, with its
   own facts. A no installs nothing.
4. **The install**: winget by its full path with a list of arguments and no shell, the package
   `AgenticAIFoundation.gooseDesktop` at the version VisionClaw was tested with, as `claw/toolpacks.py` installs
   Coreutils; a job that can be stopped. The desktop app brings the command-line program with it, so one install serves
   both. VisionClaw starts nothing as administrator and answers no prompt of Windows.
5. **Read back, and only what was read is said**: the folder, the program's own word for its version (`goose.exe
   --version`), the entry in Windows' list of installed programs, the room it takes. What the installer did otherwise
   than asked is said with how to undo it. It is written into `data/tools/tools.json` like every tool.
6. **The setup, written by plain code.** Every line of it is read back before it is called done:
   - the custom provider that points at VisionClaw's engine, made the active one;
   - the mode `approve`. Goose's own default, approving everything by itself, is never left on by VisionClaw's setup;
   - its usage statistics off (the last screen of Goose's own first run has the box "Share anonymous usage data"
     checked when it opens; VisionClaw's setup leaves the choice off and reads it back); the automatic download of
     updates off;
   - PowerShell as its shell (question Q5);
   - only the extension "developer" turned on, with VisionClaw's own tools added for each session. Fewer tools are
     easier for a small model, and Goose's makers say so;
   - its own check of tool calls against known harmful patterns turned on (it has to be turned on, and it works on
     this computer; its optional second check by a model at another address is never turned on by VisionClaw);
   - a session named by plain code from its first words instead of by one more question to the model.
   Where Goose's own settings are kept is question Q7. What only the environment can set (the shell is read from the
   environment alone in the code read) is given when VisionClaw starts Goose, and the user is told that Goose started
   from the Start menu does not have it; G1 reads which settings that is.
7. **A test on this computer before "Goose is ready" is said**, as a new engine is tested before it is used: Goose
   answers over ACP; the mode read back is `approve`; the user's model answers one small question through Goose; and one
   small job is done in a folder of VisionClaw's own work folder (a file with a given word, read back by plain code),
   where VisionClaw's plain code allows exactly that one write and rejects anything else. The result is said as it was:
   ready, with how long the small job took; or installed, with what did not work and what can be tried (a larger model,
   more room, the words that get one).
8. **The first project** is offered once, in one sentence.
9. **A newer Goose** is looked for only when the user asks ("update Goose"), or once a day where the user chose that,
   as for the engine (question Q14). A newer version is installed only after a question and tested as in step 7; where
   the test fails, the user is told, and the version that worked is offered again, installed the same way. Goose's own
   automatic download of updates is left off, so that the version does not change under VisionClaw unasked.
10. **"Remove Goose"**: after a question; through winget; what VisionClaw wrote into Goose's settings is taken out and
    what stood there before is put back; the user is told what stays (Goose's own uninstaller keeps settings and
    sessions) and where it is. Nothing is removed that VisionClaw did not install, and a Goose the user installed
    themselves is never removed or changed without a question that says it was theirs.

## Rules it must keep (the owner's rules in `CLAUDE.md`, applied to it)

1. **User choice** (rule 5). Goose is offered, never forced and never set up by itself. Where there is more than one way
   (the shell, the model, how often to look for a newer Goose, when a coding request goes to Goose), the user chooses in
   a combo box or in words; VisionClaw suggests, and says why.
2. **Local only.** Installing Goose needs a new exception under "Local only", the thirteenth, which only the owner can
   give (question Q2). Proposed wording: only when the user asks for exactly this; always after a question
   (`mustAgree`, whatever the settings say) that names the program, its version, its size, where it comes from, its
   licence, what it changes on the computer, what Goose itself sends by itself, and how it is removed; only through
   winget, the package `AgenticAIFoundation.gooseDesktop` at a version VisionClaw was tested with, whose file is
   `Goose-win32-x64-setup.exe` at `github.com/aaif-goose/goose/releases` with the SHA-256 winget gives (later the same
   file name from `joshknnd1982/goose`, if the owner's fork publishes releases and he says so); never the script
   `download_cli.ps1`, which checks no checksum; a look for a newer Goose only when the user asks, or once a day where
   the user chose that, reading GitHub's list of releases of that one repository and sending nothing but the request.
   **Never another source without the owner's yes**; `tests/test_goose.py` fails when the package, the repository or
   the server changes.
3. **What Goose sends by itself is said, and VisionClaw adds nothing to it.** VisionClaw turns off what a setting turns
   off (the usage statistics, the automatic download of updates, the question to the model for a session's name) and
   says plainly what no setting turns off in a stock build. VisionClaw's own code still goes online only for the
   install and the look for a newer version.
4. **The user has the final say, and the mode is read, never assumed.** VisionClaw sets Goose to ask before every tool
   call, reads the mode back before every task, and starts none where it is anything else. A command that changes
   something, anything outside the project folder, and anything that cannot be undone is asked about every time,
   whatever VisionClaw's settings say; a yes is for the exact request asked about; a no is a no; and what cannot be
   undone is said to be so. Goose's makers say that these questions are no sandbox, and VisionClaw says the same: its
   reading of a command prevents accidents and is no promise.
5. **The user cannot read code** (rule 6). No question shows code as its only content. A command is said in plain
   words from PowerShell's own parser; a change to a file as its name, its place and how much comes and goes; what a
   model says a thing is for is said to be the model's.
6. **Only the user's own message starts anything.** Never at start-up, never after an error, never because Goose's
   model, a file, a web page or an answer said so. What reaches VisionClaw from Goose (an answer, a tool call, a call
   to VisionClaw's own tools) is text to read and a model's choice, never the user's words.
7. **Goose works in a project folder and nowhere else by VisionClaw's doing**: inside the user's own folders, never
   VisionClaw's data folder, the add-on's folder, NVDA's folders or Windows' own. A command that would end or change
   NVDA is refused by the tables that already protect it (`psrules.PROTECTED_PROGRAMS`).
8. **Never cut off speech and braille; never break the screen reader.** Goose is a separate program outside NVDA.
   Nothing of Goose is loaded into NVDA. VisionClaw's server for Goose is its own Python on 127.0.0.1 with a token, and
   an error in it never reaches NVDA. NVDA itself is never modified.
9. **Plain code decides what plain code can decide** (rules 2 and 7): what the words ask, which folder, which model
   fits, what a command does, what changed, when a task is done. A model writes the program the user asked for; it
   never decides what VisionClaw allows.
10. **One small thing, then check it.** One small job goes to Goose at a time; plain code looks at what really
    happened before the next; a job that failed is reported, never built on. Every tool that changes something declares
    its check before the step and its look after it (`precheck=`, `readback=`), from the start.
11. **It adapts to the computer and the model.** No number for one model: the context Goose is told, the waits, the
    limit of turns and what is said about speed come from the catalog's facts, `claw/fitcheck.py`, `claw/pace.py` and
    what was measured. A change is measured on the smallest and the largest model on the disk, and what was not
    measured is said.
12. **Everything temporary is deleted, and no new kind of lasting file is made.** The work sheet of a task, the folder
    of the test job and what a stopped install left are taken away however the job ended. What stays is the user's:
    their project folders, Goose's own settings and sessions (which are Goose's, and said to be), and the entry in
    `data/tools/tools.json`.
13. **The log and the private chat.** A task from the Ask VisionClaw window is written to VisionClaw's log like every
    request, with what looks like a secret hidden. A task from the VisionClaw chat is not written there, as nothing of
    a chat is. Nothing is learned from a task in a private place.
14. **Every key VisionClaw gives a job is one every keyboard has**, and every sentence is one a blind person can follow:
    keys as NVDA names them, places in words, nothing by colour.
15. **Tests never install, download, start or drive the real Goose, never run a real git command outside a folder of
    their own, and never go online.** Stand-ins for winget, for Goose (a scripted program that speaks the protocol's
    lines), for the engine and for git's runner. A real install, and a real task, only with the owner present and his
    yes at that moment.
16. **Languages.** Inside NVDA, Python. The desktop app's fixes in the fork are TypeScript, which is the app's own
    language; Goose's backend is Rust, and a fix there is written in Rust only where no other way exists, and said.
17. **Upstream's rules are kept in the fork's dealings with upstream**: an issue first, work only once it is marked
    Ready, every line reviewed before it is sent. **Nothing is posted to another project's page without the owner's yes
    for that very post.**
18. **Honest reporting, and the help in the same change.** "Tested with stand-ins" is not "works in NVDA". Every part
    gets its section in both help files, a line in its recipe's `HELP` with words a user would say, a note with a gate
    (`claw/knowledge/visionclaw-goose.md`) and a line in `offers.overview`.

## Questions for the owner (phase G0)

Each has a proposal. Nothing is built until they are answered.

- **Q1. May Goose be installed on your computer for phase G1**, by the developer session, through winget
  (`AgenticAIFoundation.gooseDesktop` 1.64.0, 163 MB, signed by its makers, for your user only, no administrator
  rights)? It is needed for the audit under NVDA and for every measurement. Asked again at that moment.
- **Q2. The thirteenth exception under "Local only"**, in the wording of rule 2 above. Yes, or changed how?
- **Q3. Goose sends two requests by itself that no setting stops**: for a list of models to models.dev whenever its
  backend starts, and to GitHub for a newer version whenever the desktop app starts. Proposal: offer the stock, signed
  Goose and say both plainly in the question before the install. The other way is that VisionClaw offers only a build
  of your fork with both taken out; that build would not be signed (nothing is paid for), so Windows may warn about it,
  and every user would depend on the fork being kept up with Goose's weekly releases.
- **Q4. Which model may Goose use?** Proposal: VisionClaw's own local model is what the setup sets and suggests. May
  the user also choose, in Goose's own settings, a cloud model or Claude Code or Codex, with VisionClaw saying plainly
  that the request and the code then leave the computer, and never typing or keeping a key? Or local models only?
- **Q5. Goose's shell.** Proposal: Windows PowerShell as the default, because VisionClaw can then say what every
  command does; Git Bash and `cmd` as the user's choice in a combo box, with what each costs said; the default fixed
  only after G1 measured both.
- **Q6. A command that VisionClaw cannot explain.** Proposal: the question says so in its first sentence, reads the
  command out word for word, and has No as its default; "allow always" is never offered. The other way: such a command
  is always refused.
- **Q7. Where Goose's settings are kept.** Proposal: Goose's own usual place, so that Goose works the same however it
  is opened; VisionClaw changes only the lines it names, keeps what stood there first, and puts it back on removal.
  The other way: a folder of VisionClaw's own (`GOOSE_PATH_ROOT`), which touches nothing of a Goose you set up
  yourself, but is used only when Goose is started through VisionClaw.
- **Q8. Git for Windows as a second entry of the tools catalog** (`Git.Git` through winget, GPL 2.0), offered where Git
  is missing, with the usual question; Git's own Unix tools used where Git is installed; and GitHub's program
  (`GitHub.cli`) as a third entry for "publish it to GitHub"? Each is its own yes.
- **Q9. Restore points.** May VisionClaw keep the state of a project by itself before every task, after one yes for
  that project, so that "undo that" always has something to go back to?
- **Q10. What your fork is for.** Proposal: the accessibility fixes of the audit, each tried under NVDA with you, each
  offered to Goose's makers as its own issue in the way their rules ask, posted only after your yes; built on your
  computer from a clone outside this repository. Building it needs Node.js, pnpm and Goose's Rust toolchain on your
  computer, each named with its size and asked about at that moment. Should the fork also publish its own builds for
  VisionClaw's users (see Q3), or stay a place for fixes that go upstream?
- **Q11. VisionClaw's tools for Goose** (B3): the six of the table, all of which only look or speak. Yes? Any you do
  not want offered?
- **Q12. A request to write a program that does not name Goose.** Proposal: the setting "Hand coding projects to
  Goose" with Ask me (the default), Always, and Only when I name Goose.
- **Q13. bash scripts inside VisionClaw's own loop.** Proposal: not built; decided again after G1.
- **Q14. A newer Goose.** Proposal: looked for only when the user asks, with once a day as a choice, as for the
  engine; tested on the user's computer before it is used; Goose's own updater left off.
- **Q15. NVDA add-ons written with Goose.** An idea for later, not planned here: Goose, with `nvda_lookup`, writes an
  add-on that then goes through VisionClaw's own checks and the user's yes before it is turned on. Wanted?
- **Q16. How often a task asks about files it writes inside the project folder.** Proposal: the setting "When Goose
  changes files in your project, ask" with "Once for the task" (the default: one yes that names the task and the
  folder, then each change is said as it is made, and "undo that" takes all of it back), and "Before every change".
  Commands that change something, anything outside the project folder and anything that cannot be undone are asked
  about every time under both.

## The owner's answers

Given on 2026-12-21, in two windows of questions, to the session that began building. The words in quotes are those of
the answer he chose; "Recommended" stood in the answer's own text.

- **Q1.** "Yes, install it now (Recommended)". Goose Desktop 1.64.0 was installed on his computer through winget that day.
  Whether it stays or is removed he decides after the measurements.
- **Q2 and Q3**, asked together. "Yes, and say both requests (Recommended)". VisionClaw's own code may install Goose: only
  when the user asks, always after a question, only through winget from Goose's makers; and the question says the two
  requests that no setting stops. Written into `CLAUDE.md` as the thirteenth exception under "Local only".
- **Q4.** "Local models only", which is **not** what this plan proposed: VisionClaw hands Goose a task only when Goose
  uses a model on this computer. So the setup offers no cloud model, Claude Code or Codex; VisionClaw's tasks always
  name VisionClaw's own model, whatever Goose's settings say; and what B1 and B3 say about a model that is not on this
  computer is not built.
- **Q5.** Taken as proposed: PowerShell as Goose's shell, Git Bash or `cmd` as the user's choice, the default fixed after
  both were measured.
- **Q6.** "Ask, with No as default (Recommended)": the question says first that VisionClaw cannot explain the command,
  then reads it word for word.
- **Q7.** Taken as proposed: Goose's settings in Goose's own usual place.
- **Q8.** "Git for Windows (Recommended)" and "GitHub's program gh (Recommended)": both may be offered through winget where
  they are missing, each with its own question.
- **Q9.** Taken as proposed: a restore point before each task, after one yes for the project.
- **Q10.** "Fixes, offered to Goose's makers (Recommended)": the accessibility fixes in his fork, each tried by him with
  NVDA, each offered to Goose's makers only after his yes for that very post. After the bridge.
- **Q11.** Taken as proposed: all six tools that look or speak.
- **Q12.** Taken as proposed: "Ask me" where a coding request does not name Goose.
- **Q13.** Taken as proposed: no bash scripts inside VisionClaw.
- **Q14.** Taken as proposed: a newer Goose is looked for only when asked, or once a day by choice.
- **Q15.** Taken as proposed: NVDA add-ons written with Goose are left for later.
- **Q16.** "Once for the task (Recommended)": one yes names the task and the folder, then each change is said and undo
  takes all of it back; a setting changes it to before every change. A command that changes something, anything outside
  the project folder and anything that cannot be undone is asked about every time. **Added on 2026-12-22**, after his first real
  task asked five times about commands: "This is annoying. Give the user an option to turn this off, so goose just runs and
  executes commands with minimal user input." So the setting has a third choice, in which commands run without a question
  (`goose.freed`); what changes something outside the project folder, or says that it deletes, installs, downloads or publishes, is
  still asked about, and what is refused stays refused.

Q5, Q7, Q9 and Q11 to Q15 were put to him as one question with their proposals, and he answered "Yes, take all of them
(Recommended)".

## Phases

Each phase ends when its "Done when" line is true, and is ticked here. Phases G2 and G3 to G8 do not wait for each
other: the fork's fixes are work in another repository.

- [x] **G0. The owner's answers.** Done 2026-12-21, in the part "The owner's answers". Q1 to Q16 answered and written into this file; the thirteenth exception written into
  `CLAUDE.md` in his words. No code. *Done when:* every question has his answer here.
- [ ] **G1. On the owner's computer: the audit under NVDA, and the measurements.** With his yes at that moment, Goose is
  installed through winget. (a) The checklist of the audit, walked through with the owner under NVDA, each row
  confirmed or struck, also with VisionClaw's own inspection (`check_access`) on Goose's window. (b) From a terminal
  outside NVDA, with VisionClaw's engine and every model on the disk: whether the model calls Goose's tools rightly;
  how large Goose's first request is; how long the first word takes; and a set of small coding tasks, written before
  anything is run, done once with PowerShell and once with Git Bash as the shell, each judged by plain code
  (`tests/live_goose.py`). (c) What goes out, read from the computer's own list of connections, with the setup's
  settings in place. (d) Whether a second client of one backend hears a session the desktop app works in; whether
  sessions are shared between the desktop app and `goose acp`. (e) Whether the first screen is skipped once a provider
  is set. (f) Which settings the settings file takes and which only the environment. (g) Goose's own built-in engine
  with a model file of VisionClaw's: which kinds it knows, and whether it uses the graphics card. Everything written
  into `docs/STATUS.md`. *Done when:* each of (a) to (g) has a result or a reason why not, and the owner said whether to
  go on.
- [ ] **G2. The fork: fixes for the desktop app.** The build tools installed with the owner's yes; a clone outside this
  repository; rows 1 to 9 of the audit that G1 confirmed, one small change each, each tried under NVDA with the owner;
  an accessibility lint and a test so that a fix stays; each offered upstream as Q10 says. *Done when:* the owner worked
  the first screen, a whole task with a permission question, and the settings in the fork's build with NVDA.
- [ ] **G3. Install, setup, test, update and removal** (`claw/goose.py`, `goosetools.py`; the jobs `goose_setup`,
  `goose_info`, `goose_update`, `goose_remove`). *Done when:* `tests/test_goose.py` passes with stand-ins for winget and
  for Goose, the question names every change, and one real install, setup and removal were done on the owner's
  computer with his yes, with what was read back written down.
- [ ] **G4. The model link** (`claw/runtime.py`, `engine.py`): the state "serving Goose", the address, the key,
  turn-taking, what is said about speed. *Done when:* the tests pass, every older routing and answer set is unchanged
  request for request with the smallest and the largest model, and a real task ran against the real engine from a
  terminal.
- [ ] **G5. Tasks** (`claw/acp.py`, `goosebridge.py`; the job `goose_task`): the protocol's client, the questions in
  plain words, speech a sentence at a time, the stop, the routing of the user's words. Two wording sets written before
  the code, one held out. *Done when:* the tests pass with the scripted stand-in, the sets are measured, and the tasks
  of G1 were done again through VisionClaw's own code from a terminal.
- [ ] **G6. VisionClaw's tools for Goose** (`claw/mcpserve.py`, `mcpbridge.py`). *Done when:* the tests pass, and the
  real Goose, asked from a terminal to build a small window, called `check_accessibility` and corrected what it found.
- [ ] **G7. Projects and git** (`claw/gitjobs.py`, `gittools.py`): a new project, restore points, what changed, undo,
  keep, publish; Git in the tools catalog. *Done when:* the tests pass in folders of their own, and undo gave back the
  same files byte for byte in a real project folder made for the test.
- [ ] **G8. Goose Desktop from VisionClaw**: opening it with the setup's environment, the shared backend where G1
  showed it works, the skill, the note, the row in `claw/apptypes.md`, the hotkeys. *Done when:* the owner opened Goose
  with VisionClaw, heard an answer and a permission question, and read the newest answer with the hotkey.
- [ ] **G9. Only with a yes after G1: bash.** Not planned.
- [ ] **G10. The help, the measurements, the walk through inside NVDA, the release.** Both help files, the changelog,
  the steps in `docs/TESTPLAN.md`; measured with the smallest and the largest model on the disk; walked through with
  the owner; released as "Releasing" says. *Done when:* every step of the walk through was really run, or the owner
  closed it in his own words and the release notes say which.

### What G1 measured on 2026-12-21

On the owner's computer, outside NVDA, with the only chat model on it, Qwen4 35B A3B UD-Q4_K_XL, on llama.cpp b13344, without
thinking, 16,384 tokens of context, through VisionClaw's own code (`python -u tests/live_goose.py`; `docs/STATUS.md`):

- **(b)** Eight small coding tasks, written before any model was run on them and judged by plain code: **8 of 8 right with
  PowerShell in 238 seconds, 7 of 8 with Git Bash in 241.** In a run before, one task counted as wrong because the request
  "prints Hello, Josh." can be read with or without its full stop; the judge now takes both. The one miss with Git Bash: a
  search command that VisionClaw cannot explain got a no, and the model gave up. The model called Goose's tools rightly every
  time. With PowerShell the user was asked 11 times in the eight tasks, with Git Bash 12 times.
- **(f)** The settings file sets the provider and the mode; the shell comes from the environment only.
- **Not measured**: (a) the audit under NVDA, (c) the connections going out, beyond Goose's own log of its request to
  models.dev, (d) a second client, (e) whether the first screen is skipped, (g) Goose's own engine; a smaller model; thinking;
  a large task.

### What was built on 2026-12-21, and where it differs from the plan

- **G3**: `claw/goose.py`, `claw/goosehome.py`, `goosetools.py`. "Update Goose" installs the version VisionClaw was tried with
  and looks nowhere online; the choice to look once a day is not built, because only a pinned version is ever installed.
  What is kept is in `data/goose/goose.json`, not in `tools.json`.
- **G4**: `runtime.serving` and `claw/modelrelay.py`: Goose talks to an address of VisionClaw's own, never to the engine's, so
  that the model is loaded only when it is asked, the port stays the same and the engine itself needs no key.
- **G5**: `claw/acp.py`, `claw/goosetask.py`, `goosebridge.py`. A request in the chat goes through the same tool.
- **G6**: `claw/mcpserve.py` and `Bridge.tools`.
- **G7**: `claw/gitjobs.py`; there is no `gittools.py`, its tools are in `goosetools.py`.
- **G8**: opening Goose, the skill, the note, the row of `apptypes.md`. Not built: hotkeys in Goose's window, the shared backend.
- **Tried with the real Goose 1.64.0 and a scripted model, from a terminal**: `approve` read back from the environment and from
  the settings file alone; every tool call asked about; a no respected; a stop ends a running command in 0.1 seconds; the
  first question 7,800 characters with VisionClaw's session and 18,200 with Goose's own; **the shell comes from the environment
  only**, so Goose opened from the Start menu uses `cmd`.

## What this plan does not know yet

- Whether any of VisionClaw's models does a coding task in Goose's loop well enough to be worth offering, and on which
  computers. This is the question that decides the whole plan, and only G1 answers it.
- How NVDA reads the running desktop app (the audit's checklist).
- Whether the first screen is skipped once a provider is set; whether a second client hears another client's session;
  whether the desktop app and `goose acp` share sessions while both run.
- How large Goose's first request is, and so how much context a model needs before it can begin.
- Whether Goose's standard Windows build uses the graphics card for its own built-in engine.
- What Git for Windows' installer changes at each of its choices, and whether it needs administrator rights: to be
  read in its own documentation before the catalog entry is written.
- How well the protocol's messages are kept between Goose's weekly releases. Goose's own custom methods are named
  `_goose/unstable/...`; the plan uses only the protocol's standard methods wherever they do the job.
- The exit codes of Goose's command-line program: no table of them was found.
- Whether Goose, driven over the protocol, can hand its file writes and its commands to the client that drives it (the
  protocol has methods for that, `fs/...` and `terminal/...`). If it can, VisionClaw's own checked ways could carry
  them out; no use of them was found in what was read, so the plan does not count on it.

## What was done for this plan, and what was not

Done on 2026-12-21: the owner's fork read at the commit named above, in a shallow copy in the planning session's
temporary folder; two wide readings of it by helper sessions, one for the accessibility audit and one for how Goose is
built, driven, set up and installed, with their most important findings read again in the source; GitHub's API and
winget's list asked; Git for Windows and GitHub's program found on the owner's computer; llama.cpp's own page on tool
calling read at the build VisionClaw ships.

Not done: nothing of Goose was downloaded as a program, installed, started or run; nothing was run under NVDA; no
model was asked anything; no file of VisionClaw's code was changed; nothing was written to the fork or to upstream; no
issue or pull request was opened anywhere.

## What comes next

Phase G0: the owner reads this plan, or has it read to him, and answers Q1 to Q16. The questions that decide the most
are Q1 (may Goose be installed on his computer for the audit under NVDA and the measurements), Q3 (what Goose sends by
itself), Q4 (which models Goose may use), Q5 (PowerShell or Git Bash as Goose's shell) and Q10 (what the fork is for).
After his answers comes G1, which is the first time anything of Goose runs, and which says whether a model on his
computer can do this work at all. The prompt for that session is the first one in `next_prompt.md`.

**Which Claude model does the work.** The owner, 2026-12-21, after reading this plan's summary: "I think opus 5.6 should
be used for all this, at high." So every session on this plan, and every helper session it starts, uses Claude Opus 5.6
at high thinking effort, never max. The session that wrote the plan was Claude Fable 5.2.

**Where the next prompt is kept.** The owner, the same day: "and ensure the prompts are always in next_prompt.md in
case sessions get deleted." So every session on this plan writes its next prompt into `next_prompt.md`, as that file's
first section, before it prints the same prompt in the chat, and commits and pushes the file.

## Appendix: where the audit's findings are, for phase G2

Kept here because the copy of the source they were read in is not kept. All paths are under `ui/desktop/src` of the
fork at the commit named at the top; read them again at the fork's newest commit before changing anything, since
upstream releases every week.

**Goose's keys, as its source has them** (`utils/settings.ts`, lines 65 to 77; wired in `main.ts`). All can be changed
in Settings, Keyboard. None uses Insert or Caps Lock, so none uses NVDA's own key.

| What it does | Key | Where it works |
|---|---|---|
| Bring Goose to the front, with the focus in the message box | Ctrl+Alt+G | From any program |
| The small Quick Launcher window | Ctrl+Alt+Shift+G | From any program |
| New chat; new chat window; open a folder | Ctrl+T; Ctrl+N; Ctrl+O | In Goose (File menu) |
| Settings | Ctrl+, | In Goose, if its menu exists on Windows (not known) |
| Find; next; previous | Ctrl+F; Ctrl+G; Ctrl+Shift+G | In Goose (Edit menu) |
| Show or hide the sidebar | Ctrl+/ | In Goose (View menu) |
| Always on top | Ctrl+Shift+T | In Goose (Window menu) |
| Send; a new line | Enter; Shift+Enter | In the message box |
| Earlier messages | Ctrl+Up, Ctrl+Down | In the message box while it is empty |
| Change a sent message: leave; send it as a new branch | Escape; Ctrl+Enter | While editing it |

On a keyboard layout where Ctrl+Alt is the AltGr key, AltGr+G would bring Goose to the front; to be tried in G1.

**The buttons that show only an icon and have no name** (row 8): Attach, Microphone and Diagnostics
(`components/ChatInput.tsx`, lines 1716 to 1815); the gear beside the Manual and Smart modes
(`settings/mode/ModeSelectionItem.tsx`, 94 to 101); delete and cancel for a speech model
(`settings/dictation/LocalModelManager.tsx`, 260 and 269); cancel and delete for a local model
(`settings/localInference/LocalInferenceSettings.tsx`, 406 and 556); edit and remove for an environment variable
(`settings/extensions/modal/EnvVarsSection.tsx`, 183 and 194); remove a header
(`settings/extensions/modal/HeadersSection.tsx`, 171, and
`settings/providers/modal/subcomponents/forms/CustomProviderForm.tsx`, 661); delete a schedule
(`schedule/SchedulesView.tsx`, 229); close the recipe editor (`recipes/CreateEditRecipeModal.tsx`, 524); download an
app (`apps/AppsView.tsx`, 386); expand a tool's argument (`ToolCallArguments.tsx`, 57 to 63); a section's arrow
(`parameter/ParameterInput.tsx`, 122 to 134). Named by a tooltip only: the actions of a row in the session history
(`sessions/SessionListView.tsx`, 755 to 807), previous, next and close of the search bar
(`conversation/SearchBar.tsx`, 236 to 263), the buttons of the message queue (`MessageQueue.tsx`), copy code
(`MarkdownContent.tsx`, 213 to 218).

**The areas that only take a click** (rows 1 and 5, and more): the two choices of the first screen
(`onboarding/ProviderSelector.tsx`, 146 to 179); the recent chats of the sidebar (`Layout/NavigationPanel.tsx`, 198 to
205); the cards of the session history (`sessions/SessionListView.tsx`, 725 to 728); the rows of the approval mode and
of the response style (`settings/mode/ModeSelectionItem.tsx`, 79 to 82;
`settings/response_styles/ResponseStyleSelectionItem.tsx`, 66 to 67); the provider cards
(`settings/providers/subcomponents/CardContainer.tsx`, 40 to 48); the model rows of Switch Model
(`settings/models/subcomponents/SwitchModelModal.tsx`, 772); the local model rows
(`onboarding/LocalModelPicker.tsx`, 311 and 377); the extension rows of the menu beside the message box
(`bottom_menu/ExtensionMenu.tsx`, 119). About 25 in all.

**The windows drawn over the page that are no dialogs** (row 10): `ui/BaseModal.tsx`, `ParameterInputModal.tsx`,
`recipes/CreateEditRecipeModal.tsx`, `recipes/ImportRecipeForm.tsx`, four under `recipes/shared`
(`CreateSubRecipeInline.tsx`, `InstructionsEditor.tsx`, `JsonSchemaEditor.tsx`, `SubRecipeModal.tsx`),
`schedule/ScheduleModal.tsx`, `sessions/SessionListView.tsx` (line 217), `settings/mode/ConfigureApproveMode.tsx`,
`settings/models/bottom_bar/ModelsBottomBar.tsx` (line 319), `ui/Diagnostics.tsx`.

**The seven places that announce anything today** (row 2): the lost connection (`BaseChat.tsx`, 538); a mistake in an
extension's question (`ElicitationRequest.tsx`, 227); a notice about a helper session (`SubagentSessionNotice.tsx`,
27); a permission answer that came too late (`ToolApprovalButtons.tsx`, 146); a tool's spinner
(`ToolCallWithResponse.tsx`, 983); a mistake while a message is changed (`UserMessage.tsx`, 287); the test of an
extension's connection (`settings/extensions/modal/ExtensionConnectionTest.tsx`, 63).

**The first run, as the source has it** (row 1): a check that the backend answers
(`onboarding/OnboardingGuard.tsx`); "Welcome to goose" with the two choices; then a list of providers with the focus in
it and a button "Add a custom provider"; then the provider's form, or a sign-in in the browser; where the provider
gives no model, a field for one; then "Connected to ..." with a check box "Share anonymous usage data" **that is
checked when the screen opens** (`onboarding/OnboardingSuccess.tsx`, line 51) and a button "Get Started". The setup of
this plan must leave the user with that choice turned off, and read it back.

## Added by the owner on 2026-12-22: running finished programs, and reverse-engineering tools

1. **"Run my Garden program"** (his yes: "Yes, build that"): the program of a coding project found, run after a question, and what it says spoken
   (`claw/gooserun.py`, the job `goose_run`).
   Later the same day he said yes to four tools ("Yes, all four": Ghidra with Java, Detect It Easy, Rizin, ilspycmd), and they were built in: `claw/takeapart.py`,
   `claw/revtools.py`, `taketools.py` (`docs/STATUS.md`, "A program taken apart"). His words then: "visionclaw must always understand user intent. if user wants to
   decompile or reverse-engineer something, visionclaw and its models must detect and know this no matter how the user words it or what words user types into
   visionclaw chat, and offer tools to complete user request, must detect whether tolls are installed, if not, install tools for user. must be as easy to use as a
   fronteer coding model."
2. **Reverse-engineering tools.** His words: "also, visionclaw plus goose should be able to find various reverse-engineering tools and use them, too. User must be
   able to tackle any coding project, locally, offline with local models." Not built yet. What it needs, in this order:
   - Find the tools that are on the computer already, by plain code, and tell Goose of them in the project (AGENTS.md or a tool of VisionClaw's), so that a local
     model knows what it may use.
   - A short list of tools VisionClaw may offer to download, each with its size, source, licence and what it is for, read on the day and put to him first: no tool is
     offered or downloaded without his yes to that tool (CLAUDE.md, the seventh exception). Tools that work from a command line come first, because a window that NVDA
     cannot read helps nobody.
   - Every tool runs on this computer, offline once it is here, with local models only.
   - What Goose does with a tool goes through the same reading and questions as any command; a program that is only looked at is never run by the look.
   - **Understand what a job needs, then find it or get it.** His words the same day: "visionclaw plus goose must understand user intent, find tools, download and
     install needed tools including git and git bash if needed plus others." So plain code works out from the user's own words and from what Goose asks to run which tools
     the job needs, says which are here, and offers the missing ones in a question of its own for each, then goes on with the job. Git for Windows, which brings Git
     Bash, is offered already when Goose is set up; it is to be offered as well when a job needs it later. Goose itself never installs anything: its commands that
     install or download are asked about in every setting, and VisionClaw's own way installs only what he said yes to.
   - Measure it with a real model on small programs made for the test before saying it works.
   **Candidates, read on 2026-12-22** (GitHub's API and winget's list; nothing downloaded, nothing tried; he has said yes to none of them yet):

   | Tool | For | Size of the download | Licence | From |
   |---|---|---|---|---|
   | Git for Windows, with Git Bash | keeping and undoing work, Bash commands | already in `goose.PACKAGES` | GPL 2 | winget `Git.Git` |
   | Detect It Easy 4.0.0 | saying what kind of program a file is and what made it | 29 MB | MIT | winget `horsicq.DIE-engine` |
   | Rizin 0.9.1 | ordinary Windows programs (EXE, DLL) read as machine instructions | 11 MB | LGPL 3 | winget `Rizin.Rizin` |
   | ILSpy's command line tool, ilspycmd | .NET programs turned back into C# | not read; ILSpy's own window is 19 MB | MIT | NuGet, through dotnet, which is on his computer |
   | jadx 1.5.7 | Android apps and Java programs turned back into Java | 71 MB, or 96 MB with its own Java for its window | Apache 2 | winget `Skylot.jadx` |
   | FLOSS 3.1.1 in winget, 3.2.0 on GitHub | texts inside a program, hidden ones too | 31 MB | Apache 2 | winget `Mandiant.FLOSS` |
   | Ghidra 12.2 | ordinary programs turned back into C, the strongest and the heaviest | 543 MB, and Java as well | Apache 2 | GitHub `NationalSecurityAgency/ghidra` |

   Here already on his computer: git, Python, dotnet, cmake, Rust, Visual Studio's build tools (dumpbin comes with them), ffprobe. Not here: Java, Node.js.
   To be read before one is offered: its installer, what it changes, whether its command line tool is in the package, and whether it goes online by itself.

   **What it is for, in his words** (2026-12-22): "and what about gitra? goose must be able to do what cloud coding models do, read assembly and rewrite in modern programming
   languages based on that reverse-engineered code." By "gitra" Ghidra was understood, and he was told so. Read that day, nothing downloaded:
   - Ghidra 12.2 needs a Java development kit of version 25, 64-bit, 4 GB of memory and 1 GB on the drive. It is unpacked, not installed, and changes no setting of Windows.
     Its own window is not needed: it has a way to work without one (`support/analyzeHeadless`), which writes a program's functions as C. That is the way VisionClaw uses.
   - **How a local model does it**: never a whole program at once (16,384 tokens here). Plain code has the tool list the functions and what calls what; then one function at a
     time, the decompiled C beside its assembly, is written in the new language, with the names found so far kept in a file of the project; each is built and tested before the
     next. Where the old program can be run, its answers and the new one's are compared on the same input; without that, a rewrite is said to be unproven.
   - **Measure first** on small programs written and compiled for the test, whose source is known: a sum, a loop, a text search, a small structure, a file format. Say how many
     come out the same. Only then say what Goose with his model can do. A large program may be beyond a local model, and that is said, not hidden.
   - **Measured on 2026-12-22** with his two models on nine small programs (`docs/STATUS.md`, "A program written again, measured with two models"). The way described above, one function at a
     time, is what it became; VisionClaw compares, and Goose corrects.
   - A program being taken apart is only read, never run without a question.

## Added by the owner on 2026-12-22, evening: accessibility first, in every language

His words: "before we go on: no matter what programming language end-user chooses to code in, accessibility apis and accessibility guidelines must always be a priority for visionclaw code plus goose."

- [x] Goose is told it with every task, in old projects too, in the terms of the language (`claw/accessible.py`, `says`); AGENTS.md of a new project has it as a part of its own.
- [x] Plain code reads the files after each round; what the task brought in goes back to Goose, at most twice; what was there before is said, with the words that have it corrected.
- [x] A program's own window that comes up is looked at with NVDA's own facts; a Java window is started with the Access Bridge for that run alone.
- [ ] Measured with a real model writing windows, pages and console programs (needs the graphics card: ask him first).
- [ ] Tried inside NVDA (G7f, and a program with a window of its own).

## Added by the owner on 2026-12-22, night: finished programs by themselves

His words are in `docs/STATUS.md`, "Finished programs, installers, add-ons installed in NVDA, older Windows and older NVDA", and in `CLAUDE.md`, the rule on Goose and the rule on add-ons.

- [x] Every coding project ends in the finished program, built by plain code (`claw/building.py`, `builder.py`); an error of the source goes back to Goose.
- [x] An installer where the words ask for one (`claw/setup.cs.txt`), kept with the project.
- [x] Programs for Windows 7, 8, 8.1, 10, Vista and XP (C# and the compiler of Windows), or a question where the language asked for does not reach that far.
- [x] Every add-on VisionClaw writes is installed in NVDA like any other (`addoninstall.py`), also one Goose wrote, and may be made for NVDA 2016.1 and later (`claw/oldnvda.py`).
- [x] Fewer questions: a new program gets its project unasked; with "Only before what cannot be put back" the task begins at once where everything can be put back.
- [x] Built for real outside NVDA: C, C++, C#, Rust, Python, the installer.
- [ ] Tried inside NVDA (G7f, G7g, G7j to G7m of `docs/TESTPLAN.md`).
- [ ] Tried by others: Go, Java, Node.js, Android, an older Windows, an older NVDA (G7i, G7n).

## Added by the owner on 2026-12-23: a window that stays open, speech settings, and accessibility in every coding task

His words are in `CLAUDE.md`, the rule on Goose, and in `docs/STATUS.md`, its end.

- [x] A finished program that only writes text gets a window that stays open and can be closed (`claw/window.cs.txt`), in every language; not a tool of the command line.
- [x] Installed programs go into C:\Program Files (`claw/setup.cs.txt`), with an install for one person where Windows refuses; "install my Garden program".
- [x] A program that talks has settings for engine, voice, variant, rate, pitch and volume: ready for Python and C#, asked of Goose elsewhere, checked by plain code.
- [x] The rules for Linux (Orca, AT-SPI, Speech Dispatcher), Android, iPhone, web pages, programs written again, command output, and NVDA add-ons by both writers.
- [x] The same rules in Goose's own instructions, in the fork `joshknnd1982/goose`: main, the branch `accessible-1.64.0`, and its release `accessible-1.64.0-1` with a Goose Desktop for Windows.
- [x] A new Python program with a window started once where nobody sees it, and its errors corrected before the user gets it (`claw/trystart.py`, `claw/pyorder.py`).
- [x] Released: VisionClaw 1.29.0.
- [x] Tried outside NVDA: the window and both settings windows on a hidden desktop, and real builds in C, C++, C#, Rust and Python.
- [ ] Tried inside NVDA (G7o to G7q of `docs/TESTPLAN.md`), on Linux with Orca, on a Mac, on a phone. With a real model so far one talking timer, on the processor alone.

## Added by the owner on 2026-12-23, midday: terminal commands and tools

His words: "visionclaw plus goose must be able to help the user easily run terminal commands such as android ADB, and install such tools as well, among other useful headless cli tools." His choice: "Any tool in winget (Recommended)", and all thirteen offered by VisionClaw itself.

- [x] Install, update, remove any command-line tool by its name, after a question each time (`claw/anytool.py`, `tooltools.py`).
- [x] A tool that a command needs is offered before it runs; a job whose words name no tool gets the one that does it.
- [x] Android phones: what is wrong said in plain words; the phone's sound and keyboard through scrcpy; a shell in a window of its own.
- [ ] Tried inside NVDA (G7r and G7s of `docs/TESTPLAN.md`), with a real phone (G7t).
- [ ] Programs with windows, such as Zoom, through winget: not covered by his yes. Ask him before building it.

## Added by the owner on 2026-12-23, evening: the model is watched

His words: "visionclaw plus goose must monitor the models closely, and if a model gets stuck, stop it and tell the user why, or feed the error back into the models and try again, breaking the stuck loop, coding must be successful for the vibe coding user."

- [x] An answer that goes in circles, never ends or gives no sign is ended; the same step over and over ends a round; the model is told what went wrong, at most three times, then the user hears why (`claw/modelrelay.py`, `goosetask.py`, `goose.STUCK`).
- [x] A file is asked for as a form the model can finish, never with a tool it has to use.
- [x] G7q on 1.30.0 inside NVDA: finished by itself in 5 and a half minutes (2026-12-23, 17:39). What was wrong with the keyboard in that window is corrected by plain code since (`claw/pykeys.py`).
- [ ] The watch itself had nothing to stop there. A Gemma 4 model was not tried.

## Added by the owner on 2026-12-24: hints and notes for the model

His words: "make visionclaw plus goose, always use .goosehints files to help it as much as possible. I want coding to be as best as you can make it for local computers, local offline coding", and "visionclaw plus goose must help the AI models as much as possible with goosehints file plus other markdown notes so users have the most capability on their local machines."

- [x] `.goosehints` and the notes in `.goosenotes`, written before each task by plain code and kept short (`claw/goosehints.py`, `claw/goosenotes/`).
- [x] The user's own hints, for one project or for all, said in words, read out, taken out, opened in Notepad (`goose_hints`, `goose_hint`); a file of somebody else's left alone.
- [x] What was asked before in a project, and which parts of a library are not on this computer, told at the next task.
- [x] Tried with the real Goose 1.64.0 outside NVDA: all of it stands before the model at every step.
- [x] Released: VisionClaw 1.31.0.
- [ ] Tried inside NVDA (G7u of `docs/TESTPLAN.md`). The notes on Go, Java and Node.js were not tried at all: those tools are not on the owner's computer.
