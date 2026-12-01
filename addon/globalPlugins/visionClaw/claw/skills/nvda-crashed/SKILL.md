---
name: NVDA crashed or closed by itself
description: For NVDA closing, crashing or restarting by itself: how its last run ended, from the log NVDA keeps of it, in plain words.
when: nvda crashed, nvda crash, nvda closed by itself, nvda restarted by itself, keeps crashing, last time nvda, nvda-old
uses: nvda_log
log: errors, session, freezes, add-ons
lands: stay
type: repair
---

Say how the run before ended in the words of the result: closed normally, crashed, closed with Windows, frozen, or not told. Say the last error before it and the add-on it came from where the log names one. Say that NVDA keeps only the log of the run before, so a crash further back cannot be read. Guess no cause the log does not give.
