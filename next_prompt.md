# The next prompt

Written on 2026-12-12 by the session "Visionclaw resume", which stopped at Josh's word while the session "Visionclaw
universal agent capabilities" builds the universal loop. Use this prompt once that work has given Josh a test build.
Where it disagrees with `docs/WHERE-WE-ARE.md`, that file wins; a session that changes where we are updates both.

Recommended: Claude Fable 5.2, thinking effort high (never max).

```
Read CLAUDE.md in full, then docs/WHERE-WE-ARE.md, then the last sections of docs/STATUS.md and docs/PLAN-universal.md.
We are in the Phase 10 walk-through inside NVDA, now on the universal loop's test build. Item 1 ("copy this" in Notepad)
passed on 1.23.6 on 2026-12-12; item 2 (removing an add-on or app helper by name) was not run. First tell me how the
universal loop changed what I hear before VisionClaw acts (one yes per task), then walk me through the open items of
docs/TESTPLAN.md one at a time, saying what the question or answer should be but never telling me in advance to answer
yes. Include "copy this" again: the answer should now say that the clipboard holds the selected text, with how many
words. Download nothing, build nothing and install nothing in my NVDA without my yes. Fix what breaks, each fix with a
test that fails on the old code; run all tests before each commit, commit only your own files, push; a test build goes
to GitHub as a pre-release. At the end, record where we are in docs/WHERE-WE-ARE.md, tell me what to do next and give
me the next prompt in the chat.
```
