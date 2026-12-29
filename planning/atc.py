#!/usr/bin/env python3
"""Air traffic control for the backlog: what's in the air, what landed, what can
take off next without two PRs touching the same files.

  python3 planning/atc.py [--inflight RF-040,RF-043] [--cap 5]

Read-only. Run from the repo root on an up-to-date `main`. `--inflight` names
tasks being built that have no PR yet (pushed `rf-*` branches are found on their own).
"""
import argparse
import json
import re
import subprocess

SHARED = {"planning/backlog.json"}  # every task PR flips its own status here


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def task_id(text):
    m = re.search(r"rf-(\d{3})", text or "", re.I)
    return f"RF-{m.group(1)}" if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inflight", nargs="?", const="", default="")
    ap.add_argument("--cap", type=int, default=5)
    a = ap.parse_args()

    backlog = json.load(open("planning/backlog.json"))
    tasks = {t["id"]: t for t in backlog["tasks"]}
    prs = json.loads(sh("gh", "pr", "list", "--state", "open", "--json", "number,title,headRefName"))

    busy_files, in_air = set(), {}
    for p in prs:
        files = set(sh("gh", "pr", "diff", str(p["number"]), "--name-only").split())
        busy_files |= files - SHARED
        in_air[p["headRefName"]] = (f"PR #{p['number']}", task_id(p["title"]) or task_id(p["headRefName"]))
    pr_branches = {p["headRefName"] for p in prs}

    # pushed task branches with no PR yet, plus tasks the main session says are
    # building. Merged branches linger on GitHub; skip any whose task is done.
    # ponytail: a merged PR that forgot to mark its task done still takes a slot
    for line in sh("git", "ls-remote", "--heads", "origin", "rf-*").splitlines():
        ref = line.split("refs/heads/")[-1]
        tid = task_id(ref)
        if ref not in pr_branches and tasks.get(tid, {}).get("status") != "done":
            in_air[ref] = ("pushed, no PR", tid)
    for t in filter(None, a.inflight.split(",")):
        if t not in {tid for _, tid in in_air.values()}:  # already counted by its PR or branch
            in_air[t] = ("building", t)
    busy = {tid for _, tid in in_air.values() if tid}
    for tid in busy:
        busy_files |= set(tasks.get(tid, {}).get("files", [])) - SHARED

    slots = max(0, a.cap - len(in_air))
    done = {i for i, t in tasks.items() if t["status"] == "done"}
    ready = [t for t in backlog["tasks"]
             if t["status"] == "todo" and t["id"] not in busy and set(t["depends_on"]) <= done]

    cleared, taken = [], set(busy_files)
    for t in ready:
        files = set(t["files"]) - SHARED
        if len(cleared) < slots and not files & taken:
            cleared.append(t)
            taken |= files

    print(f"In the air: {len(in_air)}/{a.cap}")
    for ref, (state, tid) in sorted(in_air.items()):
        print(f"  {tid or '-':7} {state:15} {ref}")
    print(f"Cleared for takeoff ({len(cleared)} of {slots} free slots):")
    for t in cleared:
        print(f"  {t['id']} [{t['owner']}, {t['size']}/{t['risk']}] {t['title']}")
    held = [t for t in ready if t not in cleared]
    if held:
        print("Holding (file overlap or no slot): " + ", ".join(t["id"] for t in held))


if __name__ == "__main__":
    main()
