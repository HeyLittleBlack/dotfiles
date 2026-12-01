import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publish import publish, read_event


STATES = {
    "SessionStart": "Ready",
    "UserPromptSubmit": "Running",
    "Stop": "Done",
    "Interrupt": "Cancelled",
    "SessionEnd": "",
}


if __name__ == "__main__":
    event = read_event().get("hook_event_name")
    if os.environ.get("KITTY_CODEX_HOOKS") == "1" and isinstance(event, str) and event in STATES:
        publish("codex", STATES[event])
    print("{}")
