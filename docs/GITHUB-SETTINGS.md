# GitHub settings — the authoritative repository-protection configuration (rc5)

**This file is the single source of truth** for how the repository RostradamusHQ/leof is protected: who can change it, which checks must pass, and how publication is authorised. Every other guide links here: DEPLOYMENT-GUIDE.md, WORKFLOWS.md, BRANDING-ADMIN.md, MAINTAINER-ACCESS.md and SEASON-ROLLOVER.md. If one of them seems to say something different, this file wins (Sentinel finding SEN-LOEF-010).

- **Repository:** RostradamusHQ/leof (public).
- **Pages URL:** https://rostradamushq.github.io/leof/ (free GitHub Pages, no custom domain).
- **Ownership:** Chad Simpson (GitHub account **RostradamusHQ**) is the sole repository owner and administrator. Chad Simpson and Orien Brady are the league's co-commissioners.
- **No bot credentials:** no GitHub App or bot account is set up (deferred), and no bot has any credentials or bypass rights.
- Nothing in this package changes GitHub settings; the owner sets them on the GitHub website.

## A. Before the first publication — do all of these, in this order

Do this checklist completely **before** you run **Publish site to GitHub Pages** for the first time. If the `github-pages` environment does not exist when the publish workflow first runs, GitHub creates it with **no** protection rules, and that first publication would not wait for your approval.

1. **Settings → Collaborators and teams:** only RostradamusHQ has **Write** or **Admin**. Anyone else gets **Read** or **Triage** at most. Whoever can write to `main` can change the site.
2. **Settings → Actions → General:**
   - **Actions permissions:** select **Allow RostradamusHQ, and select non-RostradamusHQ, actions and reusable workflows**, and tick **Allow actions created by GitHub**.
   - **Fork pull request workflows:** **Require approval for all outside collaborators**.
   - **Workflow permissions:** **Read repository contents and packages permissions**.
   - **Allow GitHub Actions to create and approve pull requests:** **off** until you want refresh pull requests (DEPLOYMENT-GUIDE Part 4). Even when on, the refresh workflow only opens pull requests; the ruleset stops it from merging.
3. **Settings → Pages → Build and deployment → Source:** **GitHub Actions**.
4. **Settings → Environments → New environment**, named exactly `github-pages` → **Configure environment**:
   - **Required reviewers:** tick it, add **RostradamusHQ**, and leave **Prevent self-review unticked**. You are the only owner, so you both start and approve a publication; with that box ticked you could never approve your own run.
   - **Deployment branches and tags:** **Selected branches and tags → Add deployment branch or tag rule → `main`**. Main branch only.
   - Leave **Wait timer** off, and add no environment secrets.
   - Click **Save protection rules**.
   - Availability: GitHub's documentation ("Managing environments for deployment") says required reviewers and branch rules are available on environments of **public repositories on GitHub Free**. With up to 6 reviewers one approval is enough. If the repository were made private on a free plan, these rules would be ignored, so keep it public.
5. **Settings → Rules → Rulesets → New ruleset → New branch ruleset:**
   - Name: `Protect main`.
   - **Enforcement status:** **Active**.
   - **Target branches:** **Include default branch** (`main`).
   - **Bypass list:** **Repository admin** only, set to **For pull requests only**. Do **not** add GitHub Actions, any GitHub App, deploy keys or any other account. **Bots and apps get no bypass.**
   - **Restrict deletions:** on. **Block force pushes:** on.
   - **Require a pull request before merging:** on, with **Required approvals: 0** and **Require review from Code Owners: off**. GitHub never lets an author approve their own pull request, so with one owner an approval rule could only ever be met by bypass. The protection comes from the required check plus your own review in part C.
   - **Require status checks to pass:** on, with **Validate and build** added (from `pr-check.yml`). The check appears in the list only after it has run once (DEPLOYMENT-GUIDE Part 3).
   - Click **Create**.
6. **Organisation only:** if the repository ever belongs to an organisation instead of the personal account, add a repository variable `PUBLISH_ACTOR` (Settings → Secrets and variables → Actions → Variables) with your own login. The publish workflow requires `github.actor` to be the repository owner, or this variable.
7. **Secrets:** none are needed. The workflows use only the built-in `GITHUB_TOKEN`, and the Sleeper API is public.
8. **Custom domain:** none. Hosting stays on free `github.io`.

## B. How publication is authorised (summary)

`deploy.yml` ("Publish site to GitHub Pages") starts **only by hand** (`workflow_dispatch`). There is no push, pull-request, merge or schedule trigger. It refuses to deploy unless all of these hold:
1. the confirmation box contains exactly `PUBLISH`;
2. the person who started it is the repository owner;
3. it runs on `main`;
4. every gate passes.

The deploy job targets the `github-pages` environment, so it then waits for your **Review deployments → Approve and deploy** click (step A4). The static check `scripts/qa/workflow_publish_check.py` fails the QA suite if any workflow could deploy without `workflow_dispatch` plus the confirmation.

## C. Refresh pull requests opened with GITHUB_TOKEN — what GitHub actually does

The Sleeper refresh workflow pushes a new branch and opens its pull request with the run's built-in `GITHUB_TOKEN`. GitHub's documentation, checked Dec 10, 2026 ("GITHUB_TOKEN → When GITHUB_TOKEN triggers workflow runs" and "Triggering a workflow from a workflow"), says:

- Events caused by `GITHUB_TOKEN` **do not create new workflow runs**, so pushing the refresh branch starts nothing.
- Exceptions: `workflow_dispatch` and `repository_dispatch` events always create runs. A pull request **opened, synchronized or reopened** by `GITHUB_TOKEN` creates `pull_request` runs in an **approval-required state**. The pull request shows a banner in the merge box, and a user with write access can start the runs with **Approve workflows to run**.
- Other pull-request activity (labelled, edited, closed) creates no runs.

In practice:
- **Validate and build does not start by itself** on a refresh pull request. Until it runs, the required check does not report and the merge box stays blocked.
- **If the banner appears**, click **Approve workflows to run** and wait for the green tick. The behaviour is documented, but it has **not yet been tested on this repository**: no workflow has run on GitHub so far.
- **If there is no banner**, GitHub's behaviour may differ from the documentation. Start the check yourself: **Actions → Validate and build → Run workflow → Use workflow from: the refresh branch** (`data/sleeper-refresh-…`) → **Run workflow**. This is a `workflow_dispatch` run, which the documentation says always runs. Whether a manually started run satisfies the pull request's required check is not verified. If the merge box still says the check is expected, use the review below and then the admin bypass.

**Your independent review before any merge, and always before using the admin bypass:**
1. **Read the diff.** Open the pull request → **Files changed**. A refresh should change only `data/…` files, and possibly `data/branding/pending-logo-changes.json`. **Approved logos, colours and brand files must not appear**; if one does, close the pull request.
2. **Read the refresh run's own evidence.** Open the pull request text, which links the run, or go to **Actions → Refresh Sleeper data → that run**. Every gate step must be green: validate, repository guard, public-data allowlist, secret scan, approved images, branding lock, build, internal links, built-site guard. The job runs all of them **before** it opens the pull request.
3. **Get a validation run on the branch:** the approved **Validate and build** run, or your manual run from the steps above. It must be green.
4. **Look at pending changes.** If there is a `pending-logo-changes.json`, see BRANDING-ADMIN.md part C. Nothing in it is applied automatically.
5. **Only then merge.** If the merge box is still blocked solely because the required check has not reported on the pull request, merge with **Merge without waiting for requirements to be met (bypass rules)**; only the repository admin has that option.

Merging never publishes. Publication is always the separate manual step in part B.

## D. Table of every setting (for checking later)

| Setting | Where | Value | Why |
|---|---|---|---|
| Default branch | Settings → General | `main` | The publish workflow refuses any other branch. |
| Write/Admin access | Settings → Collaborators and teams | Owner only | Whoever can write to `main` can change the site. |
| Ruleset `Protect main` | Settings → Rules → Rulesets | Active; default branch; restrict deletions; block force pushes; require pull request (0 approvals, no Code Owner review); require status check **Validate and build**; bypass: Repository admin, for pull requests only | Every change passes the gates; nobody can delete or rewrite `main`; bots cannot merge. |
| Bypass for bots or apps | Ruleset bypass list | **None** | Only the owner can override. |
| Actions permissions | Settings → Actions → General | Allow RostradamusHQ and select actions; allow actions created by GitHub | The workflows use only `actions/*`. |
| Workflow permissions | same page | Read repository contents and packages | Least privilege; each workflow requests only what it needs. |
| Allow Actions to create and approve PRs | same page | Off until refresh testing; on lets the refresh open PRs (never approve or merge) | Off means the refresh cannot open PRs. |
| Fork PR workflows | same page | Require approval for all outside collaborators | Strangers cannot run workflows. |
| Pages source | Settings → Pages | GitHub Actions | `deploy.yml` publishes the built artefact. |
| `github-pages` environment | Settings → Environments | **Created by hand before first publication**; required reviewer RostradamusHQ; prevent self-review **off**; deployment branches: `main` only | Every publication waits for the owner's approval click. |
| `PUBLISH_ACTOR` | Actions variables | Only for an organisation-owned repository | Owner check in `deploy.yml`. |
| Schedule | `sleeper-refresh.yml` | **Disabled** (commented out) | Refreshes run only by hand until the owner decides otherwise (DEPLOYMENT-GUIDE Part 6). |
| Secrets | Actions secrets | None | Built-in token only. |
| Custom domain | Settings → Pages | None | Free hosting. |

## E. Not yet verified on GitHub

No workflow of this repository has run on GitHub yet. The following are configured according to GitHub's documentation and checked statically, but are not tested here:
- the required-reviewer pause;
- the Approve workflows to run banner on refresh pull requests;
- whether a manual `workflow_dispatch` run satisfies the pull request's required check.

Record what you see on the first real runs, and tell the Lorekeeper bot if anything differs.
