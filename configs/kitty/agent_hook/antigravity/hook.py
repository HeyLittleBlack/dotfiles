import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publish import publish, read_event


def turn_status(event):
    name = event.get("hookEventName")
    if name == "SessionStart":
        return "Ready"
    if name == "PreInvocation":
        return "Running"
    if name == "Stop":
        reason = event.get("terminationReason")
        if reason == "USER_CANCELED":
            return "Cancelled"
        if event.get("error") or reason in ("ERROR", "MAX_INVOCATIONS", "MAX_FORCED_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED"):
            return "Failed"
        if event.get("fullyIdle") is True:
            return "Done"
    return None


if __name__ == "__main__":
    event = read_event()
    state = turn_status(event)
    if state is not None:
        publish("antigravity", state, event.get("conversationId"))
    print("{}")
