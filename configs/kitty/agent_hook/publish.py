"""Write a turn status to the Kitty pane that launched the agent."""
import json
import os
import subprocess
import sys


AGENT_KEYS = {"claude", "codex", "opencode", "pi", "antigravity"}
STATUSES = {"Ready", "Running", "Done", "Failed", "Cancelled"}


def hook_ancestors():
    # Hook runners may start a new process group. The interactive agent is still an ancestor.
    try:
        rows = subprocess.check_output(["ps", "-A", "-o", "pid=,ppid="], text=True, timeout=1)
    except (OSError, subprocess.SubprocessError):
        return []
    parents = dict(map(int, line.split()) for line in rows.splitlines() if line.strip())
    pid = os.getppid()
    owners = []
    while pid > 1 and pid not in owners:
        owners.append(pid)
        pid = parents.get(pid, 0)
    return owners


def publish(agent, status, session=None, owner=None):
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
        variables = [variable]
        if session is not None:
            binding = f"{agent}_session"
            if isinstance(session, str) and session:
                owners = [int(owner)] if owner else hook_ancestors()
                if owners:
                    binding += "=" + json.dumps([owners, session], separators=(",", ":"))
            variables.append(binding)
        subprocess.run(
            ["kitten", "@", "--to", address, "set-user-vars", "--match", f"id:{window_id}", *variables],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        # A missing pane or socket must not interrupt the agent.
        pass


def read_event():
    try:
        event = json.load(sys.stdin)
    except (OSError, ValueError):
        return {}
    return event if isinstance(event, dict) else {}


if __name__ == "__main__":
    if len(sys.argv) in (3, 5):
        publish(*sys.argv[1:])
