# Maintenance and access model (rc2)

**The owner (RostradamusHQ) keeps exclusive authority to approve, merge and publish.** The Lorekeeper bot is never given the owner's password or a personal access token (PAT). rc1 proposed a fine-grained PAT handed to the bot; that proposal is withdrawn.

## Default: change packages prepared locally

1. The Lorekeeper bot makes the change in its local copy of the repository and runs the validation suite and repository guard.
2. It delivers a **change package**: a patch (`git format-patch` / `git diff` file) or a zip containing only the changed files, plus a short summary of what changed and why, and the QA results.
3. The owner reviews the summary and uploads the changed files on GitHub: **Add file → Upload files** on a **new branch** (or with GitHub Desktop), which opens a pull request.
4. **Validate and build** runs on the pull request (for a pull request the owner opens himself it starts normally). The owner reviews **Files changed** and merges, or closes it. Settings: `docs/GITHUB-SETTINGS.md`.

No credential ever changes hands.

## Optional: a separate GitHub App identity — **proposed, not set up, requires owner approval**

A GitHub App is a separate machine identity (it is not your account). Installed only on one repository and given narrow permissions, it can push a branch and open a pull request under its own name (`<app-name>[bot]`), so its pull requests are clearly separate from yours and you can review and approve them.

### Proposed permissions (repository permissions only)

| Permission | Level | Why |
|---|---|---|
| Contents | Read & write | Create a branch and commit changed files to that branch |
| Pull requests | Read & write | Open pull requests |
| Metadata | Read-only | Mandatory default for GitHub Apps |

**Not granted:** Administration, Workflows, Pages, Secrets, Environments, Actions, Variables, Deployments, and all organization/account permissions. Without the Workflows permission the App cannot change files in `.github/workflows/`. The ruleset on `main` (below) means it cannot merge or publish even on a branch it created.

### How the owner would set it up (only if approved)

1. Profile picture → **Settings → Developer settings → GitHub Apps → New GitHub App**.
2. **GitHub App name:** e.g. `LOEF Lorekeeper`. **Homepage URL:** `https://github.com/RostradamusHQ/leof`.
3. **Webhook:** untick **Active** (no server receives events).
4. **Repository permissions:** Contents = Read & write; Pull requests = Read & write; Metadata = Read-only (automatic). Leave everything else **No access**.
5. **Where can this GitHub App be installed?** → **Only on this account**.
6. **Create GitHub App**.
7. Install it: on the App's settings page → **Install App** → choose RostradamusHQ → **Only select repositories** → `leof` → **Install**.

### How the owner verifies its permissions

- **Settings → Applications → Installed GitHub Apps → LOEF Lorekeeper → Configure**: check that **Repository access** lists only `leof`, and that the permissions shown are Contents (read & write), Pull requests (read & write), Metadata (read-only) and nothing else.
- In the repository: **Settings → Rules → Rulesets → Protect main** must match `docs/GITHUB-SETTINGS.md` part A5, and the App must **not** be in the bypass list.
- A test: the App opens a pull request; confirm on the PR page that the merge button is blocked until you approve.

### Private key handling

- The App authenticates with a private key: App settings → **Credentials → Key pairs → New key** downloads a `.pem` file. GitHub keeps only the public half.
- The owner generates the key and stores it in a secret store (for example the Grok Bot Vault through its secure form). It is never pasted in chat, email or a file in the repository. `.gitignore` excludes `*.pem`, `*.key` and `*.p12`, and the secret scan (gitleaks) runs in the pull-request check.
- The key is used only to mint **short-lived installation tokens** (about one hour) limited to the installed repository and permissions.
- Rotate by creating a new key and deleting the old one in **Key pairs**.

### Revocation

- **Suspend** or **Uninstall**: **Settings → Applications → Installed GitHub Apps → Configure → Suspend / Uninstall**. Uninstalling invalidates its installation tokens immediately.
- Delete leaked keys in **Key pairs**.
- To remove the App completely: App settings → **Advanced → Delete GitHub App**.

Even with the App, every change still needs the owner's review and merge.

## Ruleset on `main` (both options)

The ruleset is defined only in **`docs/GITHUB-SETTINGS.md` (part A5)**, the authoritative configuration (rc5, SEN-LOEF-010). In short:
- restrict deletions, block force pushes;
- require a pull request (0 approvals, because GitHub never lets the sole owner approve his own pull request);
- require the status check **Validate and build**;
- bypass: Repository admin only, for pull requests only, never a bot or app.

If a GitHub App is ever added, the owner decides then whether to raise approvals. The App must never be on the bypass list.

## Scheduled refresh

The refresh workflow uses only the built-in `GITHUB_TOKEN` of the workflow run and only opens pull requests. Its schedule is disabled in rc2 until a manual refresh on GitHub has succeeded and the owner approves automation (see `docs/DEPLOYMENT-GUIDE.md`, steps 6 and 8).
