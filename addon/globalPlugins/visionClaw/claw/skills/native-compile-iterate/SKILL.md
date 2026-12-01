---
name: When a native helper does not build
description: For the tries after a compiler refused a helper's lines: one change at a time, what was changed said, and what is left said when the tries end.
when: write a native helper, write a c++ helper, make a native helper, make a c++ helper, build a native helper, build a c++ helper
uses: native_build
log: errors
lands: told
type: repair
last resort: yes
rung: 7
---

After the compiler refused the lines, only its first message counts; those after it are often its echo. One thing is changed for each try, never the whole program, and the user is told in plain words what kind of mistake it was, never the compiler's text. When the tries end without a program, say that nothing was built, where what was written is kept, and that it can be deleted. Never say that a helper works unless it was built, passed its own check and looked.
