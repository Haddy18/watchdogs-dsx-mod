## What changes

<!-- What the pull request changes. One change per pull request. -->

## Why

<!-- The bug it fixes, or what it adds. Link the issue if there is one. -->

## Testing

- [ ] `cd dll && ./build.sh` builds without errors.
- [ ] I played it in game with DSX and tried the actions this change touches (aim, fire, car).
- [ ] I updated `watchdogs.ini` comments, the README or `docs/` when the change needs it (new Lua call, offset or log line).
- [ ] For a game-state or shot-reader change: the build and NexusTools versions are noted, and the build mismatch is handled or logged.

Logs from the test session (`log = 1`, hook log + helper log):

```
%LOCALAPPDATA%\watchdogs-hook.log
%LOCALAPPDATA%\watchdogs-helper.log
```
