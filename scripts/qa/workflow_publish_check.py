#!/usr/bin/env python3
"""Static publication-safety check for the GitHub workflows (rc4, owner directive t24u).

Fails (exit 1) if ANY workflow could deploy / publish to GitHub Pages without being started by
workflow_dispatch plus the exact typed confirmation, without checking github.actor, without the github-pages
environment, or before every mandatory gate. Also fails if a workflow that is not the publisher requests
Pages permissions, so refresh and check workflows can never deploy.

  python scripts/qa/workflow_publish_check.py             check .github/workflows/*.yml
  python scripts/qa/workflow_publish_check.py --selftest  check, then plant 10 violations in memory and
                                                          require each to be caught

No third-party dependency: the workflow text is analysed directly.
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
DEPLOY_MARKERS = ("deploy-pages", "pages: write", "id-token: write", "gh-pages", "actions-gh-pages", "peaceiris", "JamesIves", "upload-pages-artifact", "configure-pages")
GATES = ["scripts/validate.py", "scripts/repo_guard.py", "scripts/public_allowlist.py --check", "gitleaks",
         "scripts/approved_images_check.py", "scripts/branding_lock.py --check", "scripts/build_site.py",
         "scripts/check_links.py", "scripts/repo_guard.py --site"]


def code(text):
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def triggers(text):
    lines = code(text).splitlines()
    for i, l in enumerate(lines):
        m = re.match(r"^on:\s*(.*)$", l)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest:
            return set(re.findall(r"[a-z_]+", rest))
        out = set()
        for l2 in lines[i + 1:]:
            if l2.strip() and not l2.startswith(" "):
                break
            mm = re.match(r"^  ([a-z_]+):", l2)
            if mm:
                out.add(mm.group(1))
        return out
    return set()


def job_block(text, job):
    lines = code(text).splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^  %s:\s*$" % re.escape(job), l)), None)
    if start is None:
        return ""
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[j]):
            end = j
            break
    return "\n".join(lines[start:end])


def check_texts(files):
    problems = []
    publishers = []
    for name, text in files.items():
        c = code(text)
        marks = [m for m in DEPLOY_MARKERS if m in c]
        if re.search(r"environment:\s*(\n\s+name:\s*)?\s*github-pages", c):
            marks.append("environment github-pages")
        if not marks:
            continue
        if "deploy-pages" not in c:
            problems.append(f"{name}: requests Pages/deploy capability ({', '.join(marks)}) but is not the publishing workflow")
            continue
        publishers.append(name)
        trig = triggers(text)
        if trig != {"workflow_dispatch"}:
            problems.append(f"{name}: can deploy but triggers are {sorted(trig)}; must be exactly ['workflow_dispatch']")
        if not re.search(r"inputs:\s*\n\s+confirm:\s*\n(?:\s+[a-z]+:.*\n)*?\s+required:\s*true", c):
            problems.append(f"{name}: no required workflow_dispatch input named 'confirm'")
        if not re.search(r"""!=\s*"PUBLISH"|==\s*'PUBLISH'""", c):
            problems.append(f"{name}: the exact confirmation word PUBLISH is never compared")
        if "github.actor" not in c:
            problems.append(f"{name}: github.actor is never checked against the repository owner")
        if "github.repository_owner" not in c:
            problems.append(f"{name}: the repository owner is never referenced")
        deploy_job = next((j for j in re.findall(r"^  ([A-Za-z0-9_-]+):\s*$", c, re.M) if "deploy-pages" in job_block(text, j)), None)
        if not deploy_job:
            problems.append(f"{name}: cannot find the job that runs deploy-pages")
            continue
        blk = job_block(text, deploy_job)
        if not re.search(r"environment:\s*\n\s+name:\s*github-pages|environment:\s*github-pages", blk):
            problems.append(f"{name}: deploy job does not use the github-pages environment")
        needs = re.search(r"needs:\s*(\[[^\]]*\]|\S+)", blk)
        if not needs or "build" not in needs.group(1) or "authorize" not in needs.group(1):
            problems.append(f"{name}: deploy job must need both the authorize and build jobs")
        if "PUBLISH" not in blk or "workflow_dispatch" not in blk:
            problems.append(f"{name}: deploy job has no 'workflow_dispatch' + PUBLISH condition of its own")
        pos = c.find("deploy-pages")
        last = -1
        for g in GATES:
            i = c.find(g)
            if i < 0 or i > pos:
                problems.append(f"{name}: mandatory gate '{g}' is missing or comes after the deploy step")
        if "needs:" not in job_block(text, "build") or "authorize" not in job_block(text, "build"):
            problems.append(f"{name}: the build job must need the authorize job (confirmation before anything runs)")
    if not publishers:
        problems.append("no workflow publishes the site (expected exactly one manual publisher)")
    return problems


def selftest(files):
    base = files["deploy.yml"]
    cases = {
        "push trigger added": lambda t: t.replace("on:\n  workflow_dispatch:", "on:\n  push:\n    branches: [main]\n  workflow_dispatch:", 1),
        "confirmation not required": lambda t: t.replace("required: true", "required: false", 1),
        "confirmation word never checked": lambda t: t.replace('!= "PUBLISH"', '!= "yes"').replace("'PUBLISH'", "'yes'"),
        "actor never checked": lambda t: t.replace("github.actor", "github.run_id"),
        "deploy job without the github-pages environment": lambda t: t.replace("name: github-pages", "name: staging"),
        "build job without authorize": lambda t: t.replace("    needs: authorize\n", "", 1),
        "gate removed before deploy": lambda t: t.replace("scripts/approved_images_check.py", "scripts/true.py"),
        "branding lock gate removed": lambda t: t.replace("scripts/branding_lock.py --check", "scripts/true.py"),
        "schedule trigger added": lambda t: t.replace("on:\n  workflow_dispatch:", "on:\n  schedule:\n    - cron: '0 1 * * *'\n  workflow_dispatch:", 1),
    }
    bad = 0
    for label, fn in cases.items():
        f = dict(files); f["deploy.yml"] = fn(base)
        assert f["deploy.yml"] != base, label
        caught = bool(check_texts(f))
        print(("OK    " if caught else "MISSED ") + "planted: " + label + (" -> caught" if caught else " -> NOT caught"))
        bad += 0 if caught else 1
    other = dict(files)
    other["sleeper-refresh.yml"] = files["sleeper-refresh.yml"].replace("permissions:", "permissions:\n  pages: write", 1)
    caught = bool(check_texts(other))
    print(("OK    " if caught else "MISSED ") + "planted: refresh workflow given pages: write -> " + ("caught" if caught else "NOT caught"))
    bad += 0 if caught else 1
    other = dict(files)
    other["pr-check.yml"] = files["pr-check.yml"] + "\n      - uses: actions/deploy-pages@v4\n"
    caught = bool(check_texts(other))
    print(("OK    " if caught else "MISSED ") + "planted: check workflow given a deploy step -> " + ("caught" if caught else "NOT caught"))
    bad += 0 if caught else 1
    return bad


def main():
    files = {p.name: p.read_text() for p in sorted(WF.glob("*.yml"))}
    problems = check_texts(files)
    for p in problems:
        print("FAIL  " + p)
    if problems:
        print(f"WORKFLOW PUBLISH CHECK: FAIL ({len(problems)} problem(s))")
        return 1
    print(f"PASS  {len(files)} workflows: exactly one publisher ({', '.join(n for n in files if 'deploy-pages' in files[n])}); "
          "workflow_dispatch only + typed PUBLISH + owner check + github-pages environment + all gates before deploy; "
          "no other workflow requests Pages permissions")
    if "--selftest" in sys.argv:
        bad = selftest(files)
        if bad:
            print(f"WORKFLOW PUBLISH CHECK: FAIL (selftest missed {bad})")
            return 1
        print("WORKFLOW PUBLISH CHECK: PASS (selftest: every planted violation caught)")
        return 0
    print("WORKFLOW PUBLISH CHECK: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
