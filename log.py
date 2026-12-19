#!/usr/bin/env python3
"""Daily study log.

Harvests what actually happened today (files touched, local commits, GitHub
events) and writes one markdown entry per run. If nothing happened, it writes
nothing and commits nothing -- the graph should reflect real work, not a wall
of empty commits.

Run manually:  log.cmd   (or)   python log.py
Scheduled:     Windows Task Scheduler, "Hermes Daily Log"
"""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
AI = HOME / "AI-Workspace" / "AI-Learning"

WATCH_DIRS = [AI / "notebooks", AI / "notes", AI / "experiments"]
LOCAL_REPOS = [
    HOME / "Desktop" / "Vina" / "vina-embroidery-project",
    AI,
    HOME / "Desktop" / "F21SF",
    HOME / "Desktop" / "BIC2",
    HOME / "Desktop" / "Coursework",
    HOME / "AI-Workspace" / "daily-log",
]
RECENT = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Recent"
DOC_EXT = {
    ".py", ".ipynb", ".md", ".txt", ".pdf", ".docx", ".doc", ".pptx", ".xlsx", ".csv",
    ".java", ".js", ".ts", ".tsx", ".sql", ".tex", ".json", ".yml", ".yaml", ".svg", ".png",
}
IGNORE_PARTS = {".git", ".venv", "__pycache__", ".ipynb_checkpoints", "node_modules", "dist", "build"}

GIT = next(
    (p for p in ("C:/Program Files/Git/cmd/git.exe", "C:/Program Files/Git/bin/git.exe")
     if Path(p).exists()),
    "git",
)
SELF_REPO = "daily-log"
GH_USER = "safwannxyz"
SKIP_WEEKDAYS: set[int] = set()  # log any day that had real activity, weekend included
MAX_FILES = 12


def run(cmd: list[str], cwd: Path | None = None) -> str:
    """Return combined stdout+stderr; stderr matters because git fails loudly there."""
    try:
        out = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=120
        )
        return (out.stdout + out.stderr).strip()
    except Exception as exc:
        return f"error: {exc}"


def files_touched_today() -> list[Path]:
    today = dt.date.today()
    hits: list[Path] = []
    for base in WATCH_DIRS:
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            if IGNORE_PARTS & set(p.parts):
                continue
            try:
                if dt.date.fromtimestamp(p.stat().st_mtime) == today:
                    hits.append(p)
            except OSError:
                continue
    return sorted(hits, key=lambda p: p.stat().st_mtime, reverse=True)


def commits_today(midnight: str) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    for repo in LOCAL_REPOS:
        if repo.name == SELF_REPO or not (repo / ".git").exists():
            continue
        log = run([GIT, "log", f"--since={midnight}", "--no-merges", "--format=%h\x1f%s"], cwd=repo)
        for line in log.splitlines():
            if "\x1f" not in line:
                continue
            sha, msg = line.split("\x1f", 1)
            rows.append((repo.name, sha, msg))
    return rows


def github_events_today() -> list[str]:
    """Today's public GitHub activity, straight from the REST API (no gh CLI dependency)."""
    import urllib.request

    url = f"https://api.github.com/users/{GH_USER}/events/public?per_page=100"
    req = urllib.request.Request(url, headers={"User-Agent": "daily-log", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            events = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []
    today = dt.datetime.now().astimezone().date().isoformat()
    out: list[str] = []
    for ev in events:
        if not str(ev.get("created_at", "")).startswith(today):
            continue
        repo = ev.get("repo", {}).get("name", "")
        if repo.endswith("/" + SELF_REPO):
            continue
        kind = str(ev.get("type", "")).replace("Event", "")
        payload = ev.get("payload", {}) or {}
        if kind == "Push":
            n = len(payload.get("commits", []) or [])
            out.append(f"pushed {n} commit(s) to `{repo}`")
        elif kind == "PullRequest":
            out.append(f"PR #{payload.get('number')} {payload.get('action')} in `{repo}`")
        elif kind == "Issues":
            out.append(f"issue {payload.get('action')} in `{repo}`")
        elif kind == "Create":
            out.append(f"created {payload.get('ref_type')} in `{repo}`")
        else:
            out.append(f"{kind.lower()} in `{repo}`")
    return out


def revision_card() -> str:
    """One line pulled from the user's own notes -- a real recall prompt."""
    notes = AI / "notes"
    if not notes.is_dir():
        return ""
    candidates: list[tuple[Path, str]] = []
    for md in notes.rglob("*.md"):
        try:
            text = md.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line in text.splitlines():
            s = line.strip()
            if 25 <= len(s) <= 200 and s[0] not in "|-=*#`>[":
                continue
            if 25 <= len(s) <= 200:
                candidates.append((md, s.lstrip("#-* ").strip()))
    if not candidates:
        return ""
    md, line = random.choice(candidates)
    return f"{line}\n\n<sub>from `{md.relative_to(AI).as_posix()}`</sub>"


def opened_today() -> list[str]:
    """Files opened today anywhere on the machine, from the Windows Recent folder."""
    if not RECENT.is_dir():
        return []
    today = dt.date.today()
    names: list[str] = []
    for p in RECENT.glob("*.lnk"):
        name = p.name[: -len(".lnk")]
        ext = Path(name).suffix.lower()
        if ext not in DOC_EXT or name.startswith("~$"):
            continue
        try:
            if dt.date.fromtimestamp(p.stat().st_mtime) != today:
                continue
        except OSError:
            continue
        names.append(name)
    return sorted(set(names))


def main() -> int:
    now = dt.datetime.now()
    if now.weekday() in SKIP_WEEKDAYS:
        print("weekend: skipped")
        return 0

    today = now.date()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()

    files = files_touched_today()
    commits = commits_today(midnight)
    events = github_events_today()
    opened = opened_today()

    if not (files or commits or events or opened):
        print("no activity today: no entry")
        return 0

    rel_files = []
    for p in files[:MAX_FILES]:
        for base in WATCH_DIRS:
            if base in p.parents:
                rel_files.append(p.relative_to(base.parent).as_posix())
                break

    parts = [f"# {today.strftime('%A, %d %B %Y')}", ""]

    if rel_files:
        parts.append("## Files worked on")
        parts += [f"- `{f}`" for f in rel_files]
        if len(files) > MAX_FILES:
            parts.append(f"- _+{len(files) - MAX_FILES} more_")
        parts.append("")

    if commits:
        parts.append("## Commits")
        parts += [f"- `{repo}` {sha} — {msg}" for repo, sha, msg in commits]
        parts.append("")

    if opened:
        parts.append("## Opened today")
        parts += [f"- `{n}`" for n in opened[:MAX_FILES]]
        if len(opened) > MAX_FILES:
            parts.append(f"- _+{len(opened) - MAX_FILES} more_")
        parts.append("")

    if events:
        parts.append("## GitHub")
        parts += [f"- {e}" for e in events]
        parts.append("")

    card = revision_card()
    if card:
        parts += ["## Recall from my notes", "", card, ""]

    entry = "\n".join(parts).rstrip() + "\n"

    out_dir = ROOT / "entries" / today.strftime("%Y")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{today.isoformat()}.md"
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    if previous == entry:
        print("entry unchanged: nothing to commit")
        return 0
    path.write_text(entry, encoding="utf-8")

    run([GIT, "add", "-A"], cwd=ROOT)
    commit = run([GIT, "commit", "-m", f"log: {today.isoformat()}"], cwd=ROOT)
    push = run([GIT, "push", "-q", "origin", "HEAD"], cwd=ROOT)
    print(f"wrote {path.relative_to(ROOT)}")
    print(f"  commit: {commit.splitlines()[0] if commit else '(nothing)'}")
    print(f"  push: {'ok' if not push else push}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
