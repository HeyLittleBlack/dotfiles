"""Save kitty's native layout with pane-specific agent resume commands."""
import json
from pathlib import Path
import re
import shlex
import subprocess

from kittens.tui.handler import result_handler
from kitty.config import atomic_save
from kitty.constants import unserialize_launch_flag
from kitty.launch import parse_launch_args
from kitty.session import default_save_as_session_opts

from agent_sessions import agent_name


RESUME = {
    "Codex": ["codex", "resume"],
    "Claude": ["claude", "--resume"],
    "OpenCode": ["opencode", "--session"],
    "Pi": ["pi", "--session"],
    "Antigravity": ["agy", "--conversation"],
}
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-"
TRANSIENT = tuple(f"--var={agent.lower()}_{key}=" for agent in RESUME for key in ("turn_status", "session"))


def codex_session(window):
    # Codex 0.172 shortens the title item to 29 UUID characters plus three dots.
    match = re.search(r"(?<![0-9a-f-])(" + UUID + r"(?:[0-9a-f]{12}|[0-9a-f]{5}\.\.\.))$", window.child_title)
    if not match:
        return None
    token = match[1]
    if not token.endswith("..."):
        return token
    env = window.child.foreground_environ
    home = Path(env.get("CODEX_SQLITE_HOME") or env.get("CODEX_HOME") or Path.home() / ".codex")
    db = home / "state_5.sqlite"
    if db.is_file():
        # kitty's embedded Python on macOS does not always ship a loadable sqlite3 module.
        try:
            query = f"SELECT id FROM threads WHERE id GLOB '{token[:-3]}*' LIMIT 2"
            result = subprocess.run(["sqlite3", "-readonly", str(db), query], check=True,
                                    capture_output=True, text=True, timeout=1)
        except (OSError, subprocess.SubprocessError):
            return None
        ids = result.stdout.splitlines()
        if len(ids) == 1 and re.fullmatch(UUID + "[0-9a-f]{12}", ids[0]):
            return ids[0]
    return None


def bound_session(window, agent, pids):
    raw = window.user_vars.get(agent.lower() + "_session")
    if raw:
        try:
            owners, session = json.loads(raw)
        except (ValueError, TypeError):
            return None
        if not isinstance(owners, list) or not any(pid in owners for pid in pids) or not isinstance(session, str):
            return None
        if agent == "Pi":
            path = Path(session)
            if session.isprintable() and path.is_absolute() and path.suffix == ".jsonl" and path.is_file():
                return session
        elif agent == "OpenCode":
            if re.fullmatch(r"ses_[A-Za-z0-9_-]+", session):
                return session
        elif re.fullmatch(UUID + "[0-9a-f]{12}", session):
            return session
    return None


def resume_command(window):
    agents = {}
    for proc in window.child.foreground_processes:
        argv = proc.get("cmdline") or []
        agent = agent_name(argv)
        if agent:
            agents.setdefault(agent, []).append(proc)
    if not agents:
        return None, None
    if len(agents) > 1:
        return "/".join(agents), None
    agent, procs = next(iter(agents.items()))
    session = codex_session(window) if agent == "Codex" else bound_session(window, agent, [p["pid"] for p in procs])
    if not session:
        return agent, None
    # Keep the service selection when the client uses a non-default backend.
    options = []
    valued = {"Codex": ("--remote", "--remote-auth-token-env"), "OpenCode": ("--server",),
              "Antigravity": ("--project",)}.get(agent, ())
    switches = {"OpenCode": ("--standalone",), "Antigravity": ("--remote-agent",)}.get(agent, ())
    argv = procs[-1]["cmdline"]
    for i, arg in enumerate(argv[1:], 1):
        if arg == "--":
            break
        if arg in valued and i + 1 < len(argv):
            options.extend([arg, argv[i + 1]])
        elif arg in switches or any(arg.startswith(key + "=") for key in valued):
            options.append(arg)
    exe, action = RESUME[agent]
    return agent, [exe, *options, action, session]


def save_session(boss, path):
    opts = default_save_as_session_opts()
    opts.os_window_geometry = True
    missing = []
    saved = []
    for line in boss.serialize_state_as_session(str(path), opts):
        if line.startswith("launch "):
            launch, marker, *args = shlex.split(line)
            if not marker.startswith(unserialize_launch_flag):
                raise ValueError("Unrecognized kitty session format")
            data = json.loads(marker[len(unserialize_launch_flag):])
            window = boss.window_id_map[data["id"]]
            agent, command = resume_command(window)
            original_cmd = parse_launch_args(args).args
            option_count = len(args) - len(original_cmd)
            options = [arg for arg in args[:option_count] if not arg.startswith(TRANSIENT)]
            if agent:
                # Restart in the pane's shell so quitting the agent returns to its prompt.
                original_cmd = []
                if command:
                    data["cmd_at_shell_startup"] = command
                else:
                    missing.append(f"#{window.id} {agent}")
            line = shlex.join([launch, unserialize_launch_flag + json.dumps(data), *options, *original_cmd])
        saved.append(line)
    if missing:
        path = path.with_suffix(".partial.kitty-session")
        saved.insert(0, "# Conversation unavailable for " + ", ".join(missing))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_save(("\n".join(saved) + "\n").encode(), str(path))
    return path, missing


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    path = Path.home() / ".local/share/kitty/sessions/work.kitty-session"
    try:
        path, missing = save_session(boss, path)
    except Exception as exc:
        boss.show_error("Kitty session save failed", str(exc))
        return
    if missing:
        boss.show_error("Layout saved with missing conversations",
                        f"{path}\n\nThese panes will open at a shell prompt:\n" + ", ".join(missing))
    elif window := boss.window_id_map.get(target_window_id):
        window.desktop_notify(99, memoryview(f"i=kitty-session-save;Session saved to {path}".encode()))
