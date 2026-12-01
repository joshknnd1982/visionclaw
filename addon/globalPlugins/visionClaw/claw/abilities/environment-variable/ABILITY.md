---
name: Say what an environment variable is set to
description: Says the value of one environment variable.
type: system
when: environment variable, env variable, variable set to, environment variables
params:
- name | name | the variable's name | before: environment variable, env variable, variable
powershell: [Environment]::GetEnvironmentVariable({name})
lead: {name} is set to:
none: There is no environment variable called {name}.
---
