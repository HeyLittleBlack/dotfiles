import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publish import publish, read_event


STATES = {
    "SessionStart": "Ready",
    "UserPromptSubmit": "Running",
    "Stop": "Done",
    "StopFailure": "Failed",
    "SessionEnd": "",
}


if __name__ == "__main__":
    event = read_event()
    name = event.get("hook_event_name")
    if isinstance(name, str) and name in STATES and not event.get("agent_id"):
        publish("claude", STATES[name], "" if name == "SessionEnd" else event.get("session_id"))
