"""Run with Kitty's Python, compiling this file with optimize=0 to enable assertions."""
import curses
import json
from pathlib import Path
import runpy
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from kitty.config import load_config
from kitty.fast_data_types import wcswidth


config = Path(__file__).resolve().parents[1] / "configs/kitty/kitty.conf"
errors = []
options = load_config(str(config), accumulate_bad_lines=errors)
assert not errors, errors
assert any(
    mapping.definition == "kitten agent_sessions.py"
    for bindings in options.keyboard_modes[""].keymap.values()
    for mapping in bindings
)

kitten = runpy.run_path(str(config.with_name("agent_sessions.py")))
processes = [
    ["opencode"],
    ["/bin/codex"],
    ["/bin/codex"],
    ["/home/user/.local/share/claude/versions/2.1.310"],
    ["node", "/lib/node_modules/@earendil-works/pi-coding-agent/dist/cli.js"],
    ["/bin/agy"],
    ["zsh", "codex"],
    ["node", "other.js", "pi"],
]
windows = [{"id": 42, "title": "Project", "cwd": "/project", "foreground_processes": [
    {"cmdline": cmdline, "cwd": "/work"} for cmdline in processes
]}, {"id": 43, "cwd": "/idle", "foreground_processes": [{"cmdline": ["zsh"]}]}]
tree = [{"tabs": [{"windows": windows}]}]
assert list(kitten["agent_sessions"](tree)) == [
    (42, name, "Project", "/work")
    for name in ("OpenCode", "Codex", "Claude", "Pi", "Antigravity")
]
windows[0]["user_vars"] = {
    "claude_turn_status": "Running",
    "codex_turn_status": "Cancelled",
    "opencode_turn_status": "Done",
    "pi_turn_status": "Failed",
    "antigravity_turn_status": "Ready",
}
assert [entry[1] for entry in kitten["agent_sessions"](tree)] == [
    "OpenCode [Done]", "Codex [Cancelled]", "Claude [Running]", "Pi [Failed]", "Antigravity [Ready]"
]
windows[0]["program_status"] = [
    {"app": "another-program", "state": "done"},
    {"app": "codex", "state": "blocked"},
]
assert [entry[1] for entry in kitten["agent_sessions"](tree)] == [
    "OpenCode [Done]", "Codex [Blocked]", "Claude [Running]", "Pi [Failed]", "Antigravity [Ready]"
]
del windows[0]["user_vars"]["codex_turn_status"]
windows[0]["program_status"][1]["state"] = "working"
assert list(kitten["agent_sessions"](tree))[1][1] == "Codex [Running]"

hooks = config.parent / "agent_hook"
publisher = runpy.run_path(str(hooks / "publish.py"))
with (
    patch.dict("os.environ", {
        "KITTY_LISTEN_ON": "unix:/tmp/kitty-test", "KITTY_WINDOW_ID": "42", "KITTY_CODEX_HOOKS": "1"
    }),
    patch("subprocess.run") as publish,
):
    for agent, event, variable in (
        ("claude", {"hook_event_name": "SessionStart"}, "claude_turn_status=Ready"),
        ("claude", {"hook_event_name": "UserPromptSubmit"}, "claude_turn_status=Running"),
        ("claude", {"hook_event_name": "Stop"}, "claude_turn_status=Done"),
        ("claude", {"hook_event_name": "StopFailure"}, "claude_turn_status=Failed"),
        ("claude", {"hook_event_name": "SessionEnd"}, "claude_turn_status"),
        ("codex", {"hook_event_name": "SessionStart"}, "codex_turn_status=Ready"),
        ("codex", {"hook_event_name": "UserPromptSubmit"}, "codex_turn_status=Running"),
        ("codex", {"hook_event_name": "Stop"}, "codex_turn_status=Done"),
        ("codex", {"hook_event_name": "Interrupt"}, "codex_turn_status=Cancelled"),
        ("antigravity", {"hookEventName": "PreInvocation"}, "antigravity_turn_status=Running"),
        ("antigravity", {"hookEventName": "Stop", "fullyIdle": True}, "antigravity_turn_status=Done"),
        ("antigravity", {"hookEventName": "Stop", "terminationReason": "ERROR"}, "antigravity_turn_status=Failed"),
    ):
        with patch("sys.stdin", StringIO(json.dumps(event))), patch("sys.stdout", StringIO()):
            runpy.run_path(str(hooks / agent / "hook.py"), run_name="__main__")
        expected = [
            "kitten", "@", "--to", "unix:/tmp/kitty-test", "set-user-vars", "--match", "id:42", variable
        ]
        if agent == "claude" and event.get("hook_event_name") == "SessionEnd":
            expected.append("claude_session")
        assert publish.call_args.args[0] == expected
    with patch("subprocess.check_output", side_effect=PermissionError):
        publisher["publish"]("claude", "Running", "new-session")
        assert publish.call_args.args[0][-2:] == ["claude_turn_status=Running", "claude_session"]
    publish.reset_mock()
    with patch.dict("os.environ", {"KITTY_WINDOW_ID": "-1"}):
        publisher["publish"]("claude", "Done")
    with patch("sys.stdin", StringIO('{"hookEventName": "Stop", "fullyIdle": false}')), patch("sys.stdout", StringIO()):
        runpy.run_path(str(hooks / "antigravity/hook.py"), run_name="__main__")
    with (
        patch.dict("os.environ", {"KITTY_CODEX_HOOKS": ""}),
        patch("sys.stdin", StringIO('{"hook_event_name": "Stop"}')),
        patch("sys.stdout", StringIO()),
    ):
        runpy.run_path(str(hooks / "codex/hook.py"), run_name="__main__")
    publish.assert_not_called()

with (
    patch.dict("os.environ", {"KITTY_LISTEN_ON": "unix:/tmp/kitty-test"}),
    patch("subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(tree))) as remote,
    patch("curses.wrapper", return_value=42) as picker,
):
    assert kitten["main"]([]) == 42
    assert remote.call_args.args[0][1:] == ["@", "--to", "unix:/tmp/kitty-test", "ls"]
    assert picker.call_args.args[0] is kitten["choose_session"]

sessions = [(index, "Codex", f"Window {index}", "/work") for index in range(3)]
screen = Mock()
draw = kitten["draw_session_row"]
draw(screen, 0, 79, curses.A_BOLD, "Agent", "Window title", "Working directory")
draw(screen, 1, 79, curses.A_REVERSE, "Codex", "窗格标题" * 8, "/work")
header, row = (screen.addstr.call_args_list[:3], screen.addstr.call_args_list[3:])
assert [call.args[1] for call in header] == [call.args[1] for call in row] == [2, 28, 53]
assert wcswidth(row[1].args[2]) <= 23
screen.reset_mock()
draw(screen, 0, 20, curses.A_NORMAL, "Codex", "窗格标题", "/work")
assert all(call.args[1] + wcswidth(call.args[2]) <= 20 for call in screen.addstr.call_args_list)
screen.getmaxyx.return_value = (9, 80)
with (
    patch("curses.set_escdelay"),
    patch("curses.use_default_colors") as default_colors,
    patch("curses.init_pair"),
    patch("curses.color_pair", return_value=0),
    patch("curses.curs_set") as cursor,
):
    for keys, expected in (
        ([curses.KEY_UP, curses.KEY_DOWN, curses.KEY_DOWN, curses.KEY_DOWN, "\n"], 2),
        (["j", "l", "h", "k", "\r"], 0),
        ([curses.KEY_RIGHT, curses.KEY_LEFT, "\x1b"], None),
        (["/", "w", "2", "x", "\n", curses.KEY_BACKSPACE, "\n"], 2),
        (["/", "w", "2", " ", "x", " ", "\x17", "\n"], 2),
        (["/", "w", "2", "\x15", "\n"], 0),
    ):
        screen.get_wch.side_effect = keys
        assert kitten["choose_session"](screen, sessions) == expected

    assert default_colors.call_count == 6
    screen.chgat.assert_any_call(5, 1, 78, curses.A_BOLD | curses.A_REVERSE)
    assert cursor.call_args_list[0].args == (0,)
    assert cursor.call_args_list[-1].args == (1,)
    screen.move.assert_called_with(1, len("  Search: "))
    screen.get_wch.side_effect = ["/", "o", "p", "n", "c", "\n"]
    assert kitten["choose_session"](screen, [
        (1, "Codex", "opnc", "/work"),
        (2, "OpenCode", "Project", "/work"),
    ]) == 2
assert kitten["matches_query"]("Claude 中文标题 /my/repo", "cld 中文 mrp")

calls = []
boss = SimpleNamespace(
    window_id_map={42: object()},
    set_active_window=lambda window_id, **kwargs: calls.append((window_id, kwargs)),
)
for answer in (None, 43, 42):
    kitten["handle_result"]([], answer, 1, boss)
assert calls == [(42, {"switch_os_window_if_needed": True})]

print("Kitty agent session checks passed")
