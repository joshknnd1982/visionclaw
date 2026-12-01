---
name: Why did NVDA do that
description: Looks in NVDA's own log, at the control you are on and at the add-ons that are running, and says what each shows about what NVDA just did.
when: find out why nvda, work out why nvda, investigate why nvda, look into why nvda, why did nvda do that
type: query
risk: read
lands: stay
log: errors, add-ons
links:
- log: recipe nvda_log; words what errors are in NVDA's log; title read what NVDA logged
- control: recipe about_focus; words tell me everything about the control I am on; title look at the control you are on
- addons: recipe nvda_info; words which add-ons are installed and running; title look at the add-ons that are running
---
Name each add-on exactly as NVDA names it, and say whether it is running. Say plainly where nothing that was found points to a cause.
