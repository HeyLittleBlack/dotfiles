"""Install or remove the Kitty hooks in the five agents' user settings."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile
import time


HERE = Path(__file__).resolve().parent


def update_json(path, update):
    path = path.resolve()
    original = json.loads(path.read_text()) if path.exists() else {}
    updated = update(original.copy())
    if updated == original:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_name(f"{path.name}.kitty-hook-backup-{time.time_ns()}")
        shutil.copy2(path, backup)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as pending:
        pending_path = Path(pending.name)
        try:
            json.dump(updated, pending, indent=2, ensure_ascii=False)
            pending.write("\n")
            pending.close()
            if path.exists():
                pending_path.chmod(path.stat().st_mode & 0o777)
            pending_path.replace(path)
        finally:
            pending_path.unlink(missing_ok=True)
    print(f"Updated {path}")


def update_hooks(settings, fragment, uninstall):
    hooks = settings.get("hooks", {}).copy()
    for event, additions in fragment.items():
        commands = {hook["command"] for entry in additions for hook in entry["hooks"]}
        entries = []
        for entry in hooks.get(event, []):
            kept = []
            for hook in entry["hooks"]:
                command = hook.get("command", "")
                if "kitty/claude_kitty_hook.py" in command or (uninstall and command in commands):
                    continue
                kept.append(hook)
            if kept:
                entries.append(dict(entry, hooks=kept))
        if not uninstall:
            entries.extend(entry for entry in additions if entry not in entries)
        if entries:
            hooks[event] = entries
        elif hooks.get(event):
            del hooks[event]
    if uninstall and not hooks and settings.get("hooks"):
        return {key: value for key, value in settings.items() if key != "hooks"}
    return dict(settings, hooks=hooks) if hooks else settings


def update_list(settings, key, value, uninstall):
    entries = settings.get(key, [])
    if uninstall:
        return {**settings, key: [entry for entry in entries if entry != value]} if value in entries else settings
    return settings if value in entries else {**settings, key: [*entries, value]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    choices = ("all", "claude", "codex", "antigravity", "pi", "opencode")
    actions.add_argument(
        "--install", nargs="?", const="all", choices=choices,
        help="Install Kitty integration entries for one agent or all agents (default).",
    )
    actions.add_argument(
        "--uninstall", nargs="?", const="all",
        choices=choices,
        help="Remove Kitty integration entries for one agent or all agents.",
    )
    args = parser.parse_args()
    uninstall = args.uninstall is not None
    target = args.uninstall or args.install or "all"
    home = Path.home()
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR", home / ".claude"))
    codex_home = Path(os.environ.get("CODEX_HOME", home / ".codex"))
    pi_home = Path(os.environ.get("PI_CODING_AGENT_DIR", home / ".pi/agent"))
    for agent, path in (
        ("claude", claude_home / "settings.json"),
        ("codex", codex_home / "hooks.json"),
    ):
        if target not in ("all", agent):
            continue
        fragment = json.loads((HERE / agent / "hooks.json").read_text())["hooks"]
        update_json(path, lambda settings: update_hooks(settings, fragment, uninstall))

    if target in ("all", "antigravity"):
        agy_hooks = json.loads((HERE / "antigravity/hooks.json").read_text())
        if uninstall:
            update_json(home / ".gemini/config/hooks.json", lambda data: {k: v for k, v in data.items() if k not in agy_hooks})
        else:
            update_json(home / ".gemini/config/hooks.json", lambda data: data | agy_hooks)
    for agent, path, key, source in (
        ("pi", pi_home / "settings.json", "extensions", "pi/extension.ts"),
        ("opencode", config_home / "opencode/cli.json", "plugins", "opencode"),
    ):
        if target in ("all", agent):
            update_json(path, lambda data: update_list(data, key, str(HERE / source), uninstall))


if __name__ == "__main__":
    main()
