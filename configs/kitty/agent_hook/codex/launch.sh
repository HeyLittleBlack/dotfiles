#!/bin/sh
# The shared Codex daemon can pass another pane's environment to hooks.
KITTY_CODEX_HOOKS=1 exec codex --no-daemon "$@"
