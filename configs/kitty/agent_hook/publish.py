"""Write a turn status to the Kitty pane that launched the agent."""
import json
import os
import subprocess
import sys


AGENT_KEYS = {"claude", "codex", "opencode", "pi", "antigravity"}
STATUSES = {"Ready", "Running", "Done", "Failed", "Cancelled"}


def publish(agent, status):
    address = os.environ.get("KITTY_LISTEN_ON", "")
    window_id = os.environ.get("KITTY_WINDOW_ID", "")
    if agent not in AGENT_KEYS or (status and status not in STATUSES):
        return
    if not address.startswith("unix:") or not window_id.isascii() or not window_id.isdecimal():
        return
    variable = f"{agent}_turn_status"
    if status:
        variable += f"={status}"
    try:
        subprocess.run(
            ["kitten", "@", "--to", address, "set-user-vars", "--match", f"id:{window_id}", variable],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        # A missing pane or socket must not interrupt the agent.
        pass


def read_event():
    try:
        event = json.load(sys.stdin)
    except (OSError, ValueError):
        return {}
    return event if isinstance(event, dict) else {}


if __name__ == "__main__":
    if len(sys.argv) == 3:
        publish(*sys.argv[1:])
