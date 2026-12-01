"""Run under kitty +runpy with assertions enabled."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS

from kitty.config import load_config
from kitty.constants import unserialize_launch_flag
from kitty.session import parse_session

config = Path(__file__).resolve().parents[1] / "configs/kitty"
sys.path.insert(0, str(config))
from save_agent_session import save_session

options = load_config(str(config / "kitty.conf"))
assert any(m.definition == "kitten save_agent_session.py" for ms in options.keyboard_modes[""].keymap.values() for m in ms)

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    output = root / "work.kitty-session"
    pi_file = root / "a 'quoted' session.jsonl"
    pi_file.touch()
    first = "12345678-abcd-1234-abcd-000000000001"
    second = "12345678-abcd-1234-abcd-111110000002"
    db = str(root / "state_5.sqlite")
    subprocess.run(["sqlite3", db, f"create table threads(id text); insert into threads values ('{first}'), ('{second}');"], check=True)
    windows = {}
    lines = ["new_tab Project", "layout splits", f"cd {tmp}"]
    for wid, (agent, argv, session) in enumerate([
        ("codex", ["codex"], first), ("codex", ["codex"], second),
        ("opencode", ["opencode", "--server", "http://localhost:8080"], "ses_ABC123"),
        ("pi", ["node", "/pi-coding-agent/dist/cli.js"], str(pi_file)),
        ("claude", ["claude"], first), ("antigravity", ["agy"], second),
        ("shell", ["zsh"], None),
    ], 1):
        pid = wid + 100
        window = NS(id=wid, child_title="", user_vars={}, child=NS(foreground_environ={"CODEX_HOME": tmp},
                    foreground_processes=[{"pid": pid, "cmdline": argv}]))
        if agent == "codex":
            window.child_title = f"project | {session[:29]}..."
        elif session:
            window.user_vars[agent + "_session"] = json.dumps([[pid], session])
        windows[wid] = window
        lines.append(shlex.join(["launch", unserialize_launch_flag + json.dumps({"id": wid}),
                                 "--var=keep=ok", "--var=claude_session=stale", "--title=a b",
                                 *(["/bin/zsh"] if agent == "shell" else [])]))
    lines.append("focus")
    boss = NS(window_id_map=windows, serialize_state_as_session=lambda *_: lines)
    path, missing = save_session(boss, output)
    assert path == output and not missing
    original = path.read_bytes()
    assert b"--var=keep=ok" in original and b"stale" not in original
    tab = next(parse_session(original.decode(), options)).tabs[0]
    assert [w.run_command_at_shell_startup for w in tab.windows] == [
        ["codex", "resume", first], ["codex", "resume", second],
        ["opencode", "--server", "http://localhost:8080", "--session", "ses_ABC123"],
        ["pi", "--session", str(pi_file)], ["claude", "--resume", first],
        ["agy", "--conversation", second], (),
    ]
    assert all(w.launch_spec.opts.cwd == tmp for w in tab.windows)
    assert tab.windows[-1].launch_spec.args == ["/bin/zsh"]
    windows[3].child.foreground_processes[0]["pid"] += 50
    subprocess.run(["sqlite3", db, f"insert into threads values ('{first[:-1]}2')"], check=True)
    path, missing = save_session(boss, output)
    assert missing == ["#1 Codex", "#3 OpenCode"] and path.name == "work.partial.kitty-session"
    restored = next(parse_session(path.read_text(), options)).tabs[0].windows
    assert not restored[0].run_command_at_shell_startup and not restored[2].run_command_at_shell_startup
    assert original == output.read_bytes()

print("Kitty save/restore checks passed")
