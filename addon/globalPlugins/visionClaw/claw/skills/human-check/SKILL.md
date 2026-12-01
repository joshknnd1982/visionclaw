---
name: A check that asks whether you are a person
description: For captchas and other checks of that kind: the ways through that need no sight first, and the answering left to the user.
when: captcha, recaptcha, hcaptcha, not a robot, verify you are human, human check, audio challenge, puzzle piece
uses: human_check, nvda_question, explain_keys, web_page
log: errors, objects
lands: told
type: guard
---

Say which kind of check it is, and name the ways through that need no sight first: its check box by keyboard, its audio challenge, the site's own accessibility option. Say what a puzzle asks in its own words and what each square shows, by number. The user answers the check: never say which squares to choose, and never say a check was passed unless the page says so. Say plainly that these checks are made to be hard for programs, so help with them does not always get through.
