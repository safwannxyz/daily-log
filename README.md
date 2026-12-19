# daily-log

One entry per day, generated from what actually happened: files I touched, commits I made, GitHub
activity. If a day produced nothing and it's not a weekend, nothing is written and nothing is
committed — the point is an honest record, not a wall of green squares.

## How it runs

- Windows Task Scheduler, task `Hermes Daily Log`, every day at 21:30.
- Manual run: double-click `log.cmd`.
- Every day is checked, weekends included; an entry is written only when something real happened, so a quiet day stays blank.

## Files

| file | what it does |
|---|---|
| `log.py` | harvests activity, writes `entries/YYYY/YYYY-MM-DD.md`, commits and pushes if the entry changed |
| `log.cmd` | manual runner |
| `run.log` | last run output (ignored by git) |
| `entries/` | the entries themselves |

## What it harvests

1. Files modified today under `AI-Learning/{notebooks,notes,experiments}`.
2. Commits made today in local git repos (coursework, coursework clones).
3. Today's GitHub activity from the events API, excluding this repo.
4. One line pulled from my own notes as a recall prompt — a spaced-repetition nudge, not filler.
