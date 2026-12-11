# Branding administration (v1.0.0-rc4)

For the **repository owner, Chad Simpson (GitHub account RostradamusHQ)**. Written for a non-developer on **Windows** using **GitHub Desktop** or the **GitHub web editor**. No programming is needed for the steps below, and nobody needs your password or a token.

## Who controls the branding

- **Chad Simpson, the repository owner, holds sole administrative control over the branding:** all 12 franchise logos, the franchise colours and the league branding (crest, wordmark, VS shield, motto, colour palette). Chad Simpson and Orien Brady are the league's co-commissioners; the repository and its settings belong to the owner.
- **Bots cannot merge or publish.** The Lorekeeper bot and the refresh workflow have no GitHub credentials, cannot push to `main`, cannot approve or merge a pull request (the ruleset in `docs/GITHUB-SETTINGS.md`, the authoritative protection settings, allows only you and gives no bot or app any bypass), and cannot start a publication: the only publishing workflow starts only when you run it by hand, type `PUBLISH`, and (if you set it up) approve the deployment yourself.
- **A Sleeper refresh can never change the branding.** If a manager changes their Sleeper avatar or team name, the refresh only **records** it in `data/branding/pending-logo-changes.json` (you see it in the refresh pull request). Nothing is applied. Every refresh and every pull request also runs the **branding lock** check, which fails if any approved logo, colour or branding file differs from what you approved.
- A dedicated administration dashboard may be considered for a future version; this release has none.

## Where everything lives

| What | Where (in the repository) |
|---|---|
| Franchise logo for roster N (N = 1 to 12) | `assets/franchises/N/logo.png` (512 px), `logo.webp`, `logo-128.png` (128 px). Rosters 2, 3, 5, 6, 8 also have `emblem.svg`, `emblem-small.svg`, `logo-small.png` (the simple version used at 32 px or less) |
| Franchise colours, colour name, monogram, logo settings | `data/branding/franchises.json`, one block per roster: `primary`, `accent`, `on_primary`, `color_name`, `monogram`, `logo`, `logo_source`, `logo_approved` |
| League crest, favicon, share image, VS shield | `assets/brand/` (`leof-crest*.png/.webp`, `favicon.ico`, `apple-touch-icon.png`, `og-share.*`, `leof-vs-shield.svg`) |
| Wordmark "L.O.E.F. League Archive" | `templates/base.html` (line with `brand-name`) |
| Motto | `data/branding/franchises.json` (top, `motto`) |
| Colour palette and fonts | `assets/css/leof.css` (the `:root { ... }` blocks at the top), `assets/fonts/` |
| The lock (what you approved) | `data/branding/branding-lock.json` |
| Approved-images list | `scripts/approved-images.txt` (one image path per line) |
| Blocked photos | `data/branding/logo-blocklist.json` |
| Sleeper changes waiting for you | `data/branding/pending-logo-changes.json` (exists only when there is something to review) |

Rosters 7 (Joe Buck Yourself) and 10 (Amused2death) keep their Sleeper-uploaded logos; you approved both. Rosters 2, 3, 5, 6 and 8 use the temporary original emblems. Retired photographs of those five can never return (the blocklist).

## The rule that makes changes safe

Everything under "Where everything lives" is **locked** by `branding-lock.json`. To change any of it you change the file **and** the lock in the same pull request, and you merge that pull request yourself. If you change a locked item but not the lock, the check **Validate and build** fails with a message like `locked file changed: assets/franchises/7/logo.png`. That is the system doing its job.

**Updating the lock.** The lock records a checksum of every locked file, so it has to be regenerated after a deliberate change. Either:
1. **Ask the Lorekeeper bot** ("prepare the branding lock update for my branch"). It returns the updated `data/branding/branding-lock.json` and checks; you upload it to your branch with GitHub Desktop (step 5 below). The bot only prepares files; you review and merge. **Or**
2. If Python 3.12 is installed on your PC, open the repository folder in a terminal and run `python scripts/branding_lock.py --write`, then commit the changed `branding-lock.json` (and `franchises.json`, whose `logo_sha256` it refreshes).

## A. Replace a franchise logo (any roster)

1. **Prepare the image.** A square PNG (at least 512 x 512), plus a 128 x 128 copy and a WebP copy. If you only have one picture, ask the bot to produce the three files. Use only artwork you have the right to use (see `docs/IMAGE-RIGHTS.md`): no NFL logos or players, no photographs of real people unless you hold the rights.
2. **GitHub Desktop:** *Current Branch* then *New Branch*, name it `branding-roster-7`, *Create Branch*.
3. **Replace the files.** *Repository then Show in Explorer*, open `assets\franchises\7\` and replace `logo.png`, `logo.webp`, `logo-128.png` with your files (same names). For rosters 2, 3, 5, 6, 8 keep the `logo-blocklist.json` entry as it is and also replace `logo-small.png` if the picture changed.
4. **If you used a new file name**, add the path to `scripts/approved-images.txt` (one path per line; on github.com open the file, pencil icon, add a line). Do **not** remove entries from `data/branding/logo-blocklist.json`. To retire a photo permanently, ask the bot to add it (it needs the image's checksum).
5. **Update the lock** (see "Updating the lock" above), then in GitHub Desktop write a summary such as "Replace logo for roster 7", **Commit**, **Publish branch**, **Create Pull Request**.
6. **Wait for the checks** (below). If they are green, open the pull request on github.com and **Merge**. Nothing goes public until you run the publish workflow (DEPLOYMENT-GUIDE Part 5).

## B. Change franchise colours

1. Create a branch as in A step 2.
2. On github.com open `data/branding/franchises.json` on your branch, pencil icon. Find the roster's block and edit `primary` (main colour), `accent`, `on_primary` (text colour on the main colour) and `color_name`. Use six-digit codes like `#16383A`. Keep text readable: ivory text on the main colour should have strong contrast; ask the bot to check contrast if unsure (the site's standard is WCAG AA).
3. Update the lock (above), commit, open the pull request, wait for green, merge.
(League palette and fonts are in `assets/css/leof.css`; change them only with the bot's help, then update the lock.)

## C. A Sleeper refresh reports a changed avatar or team name

You will see it in the refresh pull request text and in `data/branding/pending-logo-changes.json` (entries of type `avatar_change` or `name_change`). **Nothing has been applied.**
- **Reject** a new avatar: do nothing about the logo. Merge or close the pull request as you wish; the approved logo stays. (If only the avatar entry bothers you, close the pull request.)
- **Accept** a new avatar: treat it as procedure A: you must have the rights to the image and it must not be a photograph of a real person or an NFL mark. The entry deliberately contains **no link** (rc5): it names the roster, team and change type and stores only a fingerprint (SHA-256) of the new avatar, so no image location is published. `matches_retired_photo: true` means a retired photograph came back, and it is never used. To see the new picture, open the league in the Sleeper app and look at that team. Save the picture from there yourself, prepare the three files, and follow A.
- **Team or manager name changes** are official Sleeper data and appear in standings and history as Sleeper reports them; the entry is only there so you notice. They never change a logo or colour.

## D. Which checks run, and what to do if one fails

| Check (in Actions) | Fails when | What to do |
|---|---|---|
| Gate 1 validate | data inconsistent | send the run's red message to the bot |
| Gate 2 repository guard | a file or image that is not allowed (unapproved image, retired photo, player image, the old spelling of the league acronym) | remove or undo that file, or add the image to `approved-images.txt` if you approve it |
| Gate 3 public-data allowlist | a personal or non-public field in the data | send to the bot; do not publish |
| Gate 4 gitleaks | a secret in the history | do not merge; send to the bot |
| Gate 5 approved images | an image not in `approved-images.txt` | add the path (A step 4) or remove the image |
| **Gate 5b branding lock** | a locked logo, colour or branding file differs from `branding-lock.json` | If you meant it: update the lock. If not: undo the change (GitHub Desktop: right-click the file, *Discard changes*, or revert the commit) |
| Gate 6 build / Gate 7 links | site does not build or has a broken link | send the red message to the bot |

The checks run on every pull request (workflow **Validate and build**) and again as the first steps of the publish workflow. A red cross always means: do not merge, do not publish.

## E. Roll back

- **Before merging:** close the pull request (the branch changes nothing live).
- **After merging, before publishing:** nothing public changed; open the merged pull request and click **Revert**, then merge the revert pull request.
- **After publishing:** revert the pull request as above, merge it, then run the publish workflow again (DEPLOYMENT-GUIDE Part 5). The earlier site stays online until the new run succeeds.
- **One file:** in GitHub Desktop, *History*, right-click the commit, **Revert changes in commit**.
- The Lorekeeper bot keeps every release package; an earlier release can be re-uploaded on a new branch the same way.

## F. Who may do what

| Action | Owner (Chad) | Lorekeeper bot | Sleeper refresh workflow |
|---|---|---|---|
| Change a logo, colour, crest, motto, palette | Yes, by pull request he merges | May prepare files; cannot upload, merge or publish | Never (records pending only) |
| Merge into main | Yes | No | No (opens a pull request only) |
| Publish to the public | Yes: run workflow, type PUBLISH, approve the deployment | No | No |
