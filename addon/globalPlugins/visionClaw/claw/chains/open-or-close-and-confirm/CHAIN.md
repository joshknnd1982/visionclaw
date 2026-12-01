---
name: Open or close a program and confirm
description: Opens or closes a program, looks at the open windows to see that it really happened, and says where you are now.
when: and make sure it really opened, make sure it really opened, and make sure it opened, make sure it opened, and make sure it closed, make sure it closed, and check that it opened, and check that it closed, and confirm it opened, and confirm it closed, and check that it is gone
type: open-close
risk: change
lands: told
links:
- act: recipe open_thing or window; words {rest}; title {rest}; verify window
- where: recipe where_am_i; words where am I; title say where you are now; needs act
---
Say whether a window of the program is open now, then where the focus is, in words.
