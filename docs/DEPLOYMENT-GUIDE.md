# LOEF website — deployment guide for Windows (v1.0.0-rc5)

Written for a non-developer on **Windows** using **GitHub Desktop**. **You (Chad Simpson, owner of RostradamusHQ) do every step yourself.** Nobody — including the LOEF Lorekeeper bot — needs your password, a personal access token or any other credential. Nothing in this release has been pushed or published.

**End result:** the site live at **https://rostradamushq.github.io/leof/** (free GitHub Pages, no custom domain), published **only when you start it yourself**: nothing is ever published automatically (not on the first upload, not on a push, not on a merge, not by a refresh). Publishing needs the **Publish site to GitHub Pages** workflow, run by hand, with the word `PUBLISH` typed exactly, and it runs all the safety gates first.

> **Why "LOEF" but "leof"?** The league is the **League of Extraordinary Footballers — LOEF** (L-O-E-F, in word order), and the website now says LOEF everywhere. The GitHub repository (`RostradamusHQ/leof`) and the web address (`…github.io/leof/`) keep the old spelling for now: they are technical addresses, and renaming them would change the site's URL and break links. A rename can be done later, only with your separate approval. Details: `docs/ACRONYM-INVENTORY.md`.

**Rules that never change**
- Only you approve, merge and publish. No bot merges into `main` or publishes. Branding (logos, colours, crest, motto) is yours alone to change: see `docs/BRANDING-ADMIN.md` (Where everything lives, how to replace a logo, accept or reject a Sleeper avatar change, roll back).
- Never share the RostradamusHQ password or a token.
- **Never upload rc1.** rc2 and rc4 are recoverable backups only. Upload **rc5**.

---

## Part 0 — Check the download

| File | What it is |
|---|---|
| `loef-v1.0.0-rc5-source.zip` | The complete source (templates, scripts, workflows, docs, allowlisted data). **This is what you upload.** |
| `loef-v1.0.0-rc5-site.zip` | Prebuilt website for previewing on your computer. GitHub builds its own copy. |
| `loef-historical-datasets-v1.0.0-rc5.zip` | The public datasets with `DATASETS-README.md`. |
| `VALIDATION-REPORT.md`, `CHANGELOG-rc5.md`, `CORRECTION-REGISTER.md` (+ `.csv`), `UNRESOLVED.md`, `PUBLIC-DATA-INVENTORY.md`, `APPROVED-IMAGE-INVENTORY.md`, `DATASETS-README.md` | Test results, changes, the status of every Sentinel finding, open items, what data/images are public. |
| `GITHUB-SETTINGS.md` | **The authoritative repository-protection settings.** Part A is the checklist to finish before the first publication. |
| `docs/BRANDING-ADMIN.md` (inside the source zip), `docs/IMAGE-RIGHTS.md`, `THIRD-PARTY.md` | How you replace logos or colours and accept or reject a Sleeper avatar change; the per-asset rights table. |
| `LOEF-v1.0.0-rc5-COMPLETE.zip` (or its `.partNN` pieces in `split/` plus `REASSEMBLE-COMPLETE.txt`) | Everything above in one file. |
| `SHA256SUMS.txt`, `release-audit.txt`, `screenshots/` | Checksums, automated package audit, screenshots. |

Optional checksum check: open the release folder in File Explorer, click the address bar, type `powershell`, press Enter, then run:
`Get-FileHash .\loef-v1.0.0-rc5-source.zip -Algorithm SHA256` and compare the value with the line in `SHA256SUMS.txt` (case does not matter).

## Part 1 — Upload the source with GitHub Desktop

1. Install **GitHub Desktop** from desktop.github.com and sign in as **RostradamusHQ** (you sign in inside GitHub Desktop; nothing is shared with anyone).
2. **File → Clone repository → GitHub.com → RostradamusHQ/leof** → choose a folder such as `Documents\GitHub\leof` → **Clone**.
3. In File Explorer turn on **View → Show → Hidden items** (so you can see `.github` and `.gitignore`).
4. Right-click `loef-v1.0.0-rc5-source.zip` → **Extract All…**. Open the extracted folder until you see `.github`, `assets`, `data`, `docs`, `scripts`, `templates`, `README.md`.
5. Select **everything inside** that folder (Ctrl+A) and copy it into the cloned `leof` folder. If Windows asks, choose **Replace the files in the destination**. Do not copy the outer folder itself.
6. Back in GitHub Desktop the left panel lists the new files. Summary: `LOEF v1.0.0-rc5` → **Commit to main** → **Push origin**.
7. On github.com check that the repository's top level shows `.github`, `assets`, `content`, `data`, `docs`, `scripts`, `templates`, `README.md`.

(Alternative without software: on the repository page **Add file → Upload files**, drag in everything from inside the extracted folder, **Commit directly to main**. GitHub's web upload can be unreliable for very many files, which is why GitHub Desktop is recommended.)

## Part 2 — Protect the repository (settings that affect ownership, permissions, workflows and publication)

**`docs/GITHUB-SETTINGS.md` is the authoritative configuration** (part A is the checklist to finish before the first publication; part D is the full table). The steps below follow it; if anything here seems to differ, GITHUB-SETTINGS.md wins. Do these now:

1. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
2. **Settings → Actions → General:**
   - Actions permissions: **Allow RostradamusHQ, and select non-RostradamusHQ, actions** with **Allow actions created by GitHub** ticked.
   - Fork pull request workflows: **Require approval for all outside collaborators**.
   - Workflow permissions: **Read repository contents and packages permissions**.
   - **Allow GitHub Actions to create and approve pull requests: leave OFF** until Part 4.
3. **Settings → Environments → New environment**, name it exactly `github-pages`, and configure it **now, before the first publication** (GITHUB-SETTINGS.md A4). If it does not exist when the publish workflow first runs, GitHub creates it without protection rules and that first publication would not wait for you:
   - **Deployment branches and tags → Selected branches → add `main`.**
   - **Required reviewers → tick it, add yourself (RostradamusHQ), Save protection rules.** Then every publication waits for your second, deliberate click. Leave **Prevent self-review** unticked, otherwise you could not approve your own run. **Free plan:** GitHub's documentation ("Managing environments for deployment") says required reviewers can be set on environments of **public repositories on GitHub Free**; on a private repository they need a paid plan (GitHub Free users can only configure environments for public repositories; if a repository is made private the rules are ignored). This repository is public, so the setting is available. Up to 6 reviewers; one approval is enough.
   - If the repository ever belongs to an **organisation** instead of the personal account RostradamusHQ, GitHub's `github.actor` is the person who clicked, not the organisation name: add a repository variable `PUBLISH_ACTOR` (**Settings → Secrets and variables → Actions → Variables**) containing your own GitHub login.
4. **Settings → Collaborators and teams:** only you have Write/Admin. Whoever can merge into `main` can publish. No bot, app or other account gets write access or any bypass.
5. The ruleset on `main` is created in Part 3 step 4, after the check exists.

## Part 3 — Run validation (before anything is published)

1. **Actions** tab → if asked, **I understand my workflows, go ahead and enable them**.
2. Left list: **Validate and build** → **Run workflow** → `main` → **Run workflow**. Wait for the green tick (about 2–4 minutes). It runs the seven gates — validate data, repository guard, public-data allowlist, secret scan (gitleaks), approved images, build, internal links — plus the built-site check and unit tests. A red cross means stop: open the run, click the red step, and send the message to the Lorekeeper bot.
3. Pushing to `main` in Part 1 publishes **nothing**: the publish workflow starts only by hand (Part 5). The site stays private until you decide.
4. Create the ruleset: **Settings → Rules → Rulesets → New ruleset → New branch ruleset**: name `Protect main`; Enforcement **Active**; Target **Include default branch**; tick **Restrict deletions**, **Block force pushes**, **Require a pull request before merging** (Required approvals **0**, Code Owner review **off**), **Require status checks to pass → Add checks → Validate and build**; Bypass list **only Repository admin** (you), **For pull requests only**, and no bots or apps. **Create.** Exact values: GITHUB-SETTINGS.md A5. GitHub never lets you approve your own pull request, so the protection is the required check plus your own review.

## Part 4 — Test the manual Sleeper refresh (recommended before the first public deploy)

The refresh reads the public Sleeper API (no login) and opens a pull request; it never changes `main` by itself.

1. **Settings → Actions → General → Workflow permissions → tick "Allow GitHub Actions to create and approve pull requests" → Save.** (The workflow only creates PRs; it cannot approve or merge because of your ruleset.)
2. **Actions → Refresh Sleeper data → Run workflow → main.**
3. When green: **Pull requests** tab. If Sleeper had new results there is a PR "Sleeper data refresh 2026W.." on a branch like `data/sleeper-refresh-2026-12-16-2026W51-r123456789-a1` (every run gets its own name, so repeating the test the same day is safe). If nothing changed, the log says "No data changes; not opening a PR."
4. Open the PR → **Files changed**: only `data/…` (and maybe `assets/franchises/…`) should change. If the PR text mentions a **franchise logo change**, nothing was replaced automatically — rosters 2, 3, 5, 6 and 8 are locked to their temporary original emblems.
5. **Validate and build does not start by itself** on a refresh PR (it is opened with the built-in `GITHUB_TOKEN`). GitHub's documentation says such a PR shows **Approve workflows to run** in the merge box. If you see it, click it. If you do not, run **Actions → Validate and build → Run workflow** on the refresh branch. This is not yet tested on this repository. Before merging, do the independent review in **GITHUB-SETTINGS.md part C**: read the diff, check the refresh run's own gate steps, get a green Validate and build run on the branch. Use the admin bypass only if the merge box is still blocked solely because the required check has not reported.
6. Merge if it looks right; close it if not. Merging never publishes; a refresh pull request can never deploy. Publishing is always the separate manual step in Part 5. Any avatar or team-name change Sleeper reported is only listed in `pending-logo-changes.json`; see `docs/BRANDING-ADMIN.md` part C.

## Part 5 — Publish (manual, deliberate, owner only)

Publishing never happens by itself. The workflow **Publish site to GitHub Pages** (`.github/workflows/deploy.yml`) has no push, pull-request, merge or schedule trigger; the Sleeper refresh cannot start it. To publish:

1. Make sure the version you want is on `main` and **Validate and build** is green.
2. **Actions → Publish site to GitHub Pages → Run workflow.** Branch: `main`. In the box **Type PUBLISH (exactly, capital letters) …** type `PUBLISH` and click **Run workflow**. Anything else (for example `publish` or a blank) makes the first job fail with "Not published" and nothing else runs.
3. The first job also checks that the person who started the run is the repository owner (`github.actor`; the `PUBLISH_ACTOR` variable if you set one) and that the run is on `main`.
4. The **Gates and build** job runs every gate in order: validate, repository guard, public-data allowlist, secret scan, approved images, **branding lock**, build, internal links, built-site guard. Any red step stops everything.
5. The **Deploy** job then waits for you if you added yourself as Required reviewer (Part 2 step 3): open the run, **Review deployments → tick github-pages → Approve and deploy**. Only then does GitHub publish.
6. Open **https://rostradamushq.github.io/leof/** and check: the homepage crest and motto "Championships Are Won. Legacies Are Built.", the header "L.O.E.F.", a matchup, a franchise page (e.g. Dike Dynasty shows its emblem), a player page, a bracket.

To take the site down or go back: **Settings → Pages**, or revert and publish again (`docs/BRANDING-ADMIN.md` part E).

## Part 6 — Enabling the Wednesday schedule later (only with your approval)

The schedule is **off**. Enable it only after Part 4 worked on GitHub and you decide to automate. In `.github/workflows/sleeper-refresh.yml` remove the `#` from the three lines `schedule:`, `- cron: "0 14 * * 3"`, `- cron: "0 15 * * 3"` (via a pull request: on github.com open the file → pencil icon → edit → **Create a new branch … and start a pull request** → merge). GitHub cron is UTC; the two lines cover summer and winter time. A guard lets only a run between **Wednesday 10:00 and 13:59 Toronto time** continue (GitHub can start scheduled runs late), and only once per week. To stop it again, put the `#` back or **Actions → Refresh Sleeper data → ⋯ → Disable workflow**.

## Part 7 — Later maintenance, rollback and new seasons

- Changes from the Lorekeeper bot arrive as change packages you upload on a new branch and merge yourself (`docs/MAINTAINER-ACCESS.md`). A GitHub App is deferred until after launch and needs your separate approval.
- Undo a merge: open the merged PR → **Revert** → merge the revert PR.
- New Sleeper season: `docs/SEASON-ROLLOVER.md`.
- Do not buy a custom domain (decision: free `github.io` hosting).
