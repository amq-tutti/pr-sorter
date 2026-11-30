---
name: new-sorter
description: Create and push a new pr-sorter/* branch (songList.ts from a party-rank sheet, favicon, config.ts with deadline), or sync an existing sorter branch with its sheet song by song. Use when the user wants to make/create/set up a new sorter, update/sync/fix an existing sorter from its sheet, or pastes a party-rank bot message ("Here's your **<Title>** sheet link ... Deadline: <t:...:F>").
argument-hint: "<pasted PR bot message | sheet URL | xlsx path> [image URL/path] [extra notes]"
---

# Create a new sorter branch

Every sorter is a `pr-sorter/<slug>` branch off `main` that changes only `customize/`
(`config.ts`, `songList.ts`, `favicon.ico`). Pushing the branch deploys it (see
`.github/workflows/deploy.yml`, which builds `main`'s app code with the branch's `customize/`).

Helper: `.claude/skills/new-sorter/sorter_tool.py` — always run it with `/usr/bin/python3`
(that interpreter has pandas + openpyxl). Define it as a shell function in each Bash call
(a plain `$TOOL` variable breaks under zsh):

```bash
T() { /usr/bin/python3 .claude/skills/new-sorter/sorter_tool.py "$@"; }
```

Put downloads and previews in a fresh work dir under the scratchpad (`$WORK`), never in the repo.

## 1. Gather inputs

The usual input is a pasted PR bot message like:

> Here's your **Fall 2026 EDs** sheet link, please be done by the deadline …: https://docs.google.com/spreadsheets/d/1Lw7…
> Deadline: **<t:1798344000:F>**

Extract from it:
- **Title**: the bold text before "sheet link" (`Fall 2026 EDs`). Normalize seasonal titles to
  the repo's style: `2026 Fall EDs` (year first).
- **Sheet URL**: the `docs.google.com/spreadsheets/d/…` link (the user's personal copy).
- **Deadline**: the Discord timestamp `<t:EPOCH:F>` — exact, no timezone conversion needed.

Derive the rest and ask only for what's missing or ambiguous, **in one AskUserQuestion round**:

| Input | Default / how to infer |
|---|---|
| Slug | kebab-case of the title (`2026-fall-eds`); also the `localStoragePrefix`. See "Existing branch?" below |
| Tags | Season/year titles → `Seasonal`; one artist → `Artist`; one series → `Franchise`; nominations → `Nominations` |
| Description | Seasonal: `Party rank sorter for all <Season> <Year> anime openings`/`endings`; Artist: `Party rank sorter for <Artist> anime songs`; Franchise: `Party rank sorter for <Franchise> anime songs` |
| Deadline (no timestamp) | Local time the user gives, in Europe/Riga unless they name another zone |
| Favicon | Image URL or local path. **Ask** for this unless given. If the user wants you to find one, WebSearch for candidates, show 2–4 image URLs, and download only the one they pick |

### Existing branch?

Before asking anything, run `git fetch -q origin` and check for the slug among
`git branch -a --list '*pr-sorter/*'`. Also look for near-matches (same season/artist with a different
slug spelling, e.g. `2026-fall-eds` vs `fall-2026-eds`), and compare the title against each
branch's `config.ts` title if unsure. If a sorter for this sheet already exists, **don't create a
new one — switch to [Update mode](#update-mode-existing-sorter)** and tell the user you did.

## 2. Song list

```bash
mkdir -p "$WORK/sheet"
T fetch "<sheet url>" --out "$WORK/sheet/source.xlsx"
T columns "$WORK/sheet/source.xlsx"      # song data columns
T columns "$WORK/sheet/personal.xlsx"    # Rank / Score headers for config.ts
```

`fetch` downloads the personal sheet to `personal.xlsx`. If its cells come from
`IMPORTRANGE` (links don't survive that), it follows the reference and downloads the
**mastersheet** into `source.xlsx`; otherwise `source.xlsx` is a copy of the personal sheet.
Its JSON output names `mastersheet_url` — mention it to the user. If a download fails (sheet
not link-shared), ask the user to download it via File → Download → Microsoft Excel and give the
path; copy it into `$WORK/sheet/source.xlsx`.

Map columns from the `source.xlsx` columns, using the **exact** header strings. Typical:
`ID`, `Anime Name`, `Song Type`, `Song Info`, `mp3 Links EU` (prefer EU; AMQ hosts are rewritten
by the app's region setting anyway), optional `Video Link` (otherwise the video comes from the
Song Info cell's hyperlink). No anime column → ask for a fixed `--anime` name.

```bash
git switch -c pr-sorter/<slug> main
T songlist "$WORK/sheet/source.xlsx" --out customize/songList.ts \
  --col-id "ID" --col-anime "Anime Name" --col-type "Song Type" --col-info "Song Info" \
  --col-mp3 "mp3 Links EU" [--col-video "Video Link"] [--anime "Fixed Name"] [--quote-names]
```

Check the `first` entries in the report: if names look like `Song by Artist` without quotes,
re-run with `--quote-names` (already-quoted names are left alone). Report the song count and
any of these from the report:
- `warnings` — names with several ` by ` (split on the last one) or none; show them to the user
- `missing_media` — rows with no video/mp3/full link
- `duplicate_ids`

## 3. Favicon

```bash
mkdir -p "$WORK/img"
curl -fsSL -o "$WORK/img/source" "<image url>"   # or use a local path directly
T favicon "$WORK/img/source" --out customize/favicon.ico --preview "$WORK/img/preview.png" [--gravity north]
```

**Read `$WORK/img/preview.png` to check the crop.** If a face or logo is cut off, rerun with
`--gravity north` (or another anchor) and say which you used.

## 4. config.ts

```bash
T deadline "<t:1798344000:F>"     # or "2026-12-26 23:59" (Europe/Riga default; --tz to override)
```

Write `customize/config.ts` using `config_line` from that output:

```ts
import type { AppConfig } from "../src/app/types";

export const config = {
  localStoragePrefix: "<slug>",
  title: "<Title>",
  description: "<Description>",
  tags: ["<Tag>"],
  deadline: new Date("<utc iso>"),
  googleSheets: {
    clientId: "601853881036-d54ok384qlquqv7h6arh4j5h4e2d1vm5.apps.googleusercontent.com",
    appId: "601853881036",
    rankColumnHeader: "Rank",
    scoreColumnHeader: "<Score header>",
  },
} satisfies AppConfig;
```

`rankColumnHeader` and `scoreColumnHeader` must match the **personal** sheet's headers exactly
(usually `Rank` and `Score` / `Score (optional)`). No score column → omit `scoreColumnHeader`.

## 5. Validate, commit, push

```bash
npx tsc --noEmit
git add customize && git commit -m "Create <Title> sorter"
```

Show the user a short summary — branch, title, description, tags, deadline (UTC and
Europe/Riga), song count, mastersheet URL, issues found, favicon preview path — and **ask for a
go-ahead before pushing**:

```bash
git push -u origin pr-sorter/<slug>
git switch main
```

The deploy workflow publishes it at `https://<owner>.github.io/pr-sorter/<slug>/` (owner from
`git remote get-url origin`). Mention the Actions run: `gh run list --branch pr-sorter/<slug> -L 1`.

## Update mode (existing sorter)

Used when the branch already exists, or when the user asks to sync/refresh/fix a sorter from its
sheet. Never regenerate `songList.ts` wholesale here — branches carry manual fixes (extra mp3
links, added songs) that the sheet may not have.

1. `git switch pr-sorter/<slug>` (track `origin/` if only remote; make sure it's not behind
   origin).
2. `fetch` + `columns` as in step 2, then generate the sheet's list **into the work dir**, not the
   repo: `T songlist "$WORK/sheet/source.xlsx" --out "$WORK/sheet/songList.ts" …`. Match the
   branch's naming: if the branch's names are `"Song" by Artist`, pass `--quote-names`.
3. Compare:
   ```bash
   T compare customize/songList.ts "$WORK/sheet/songList.ts"
   ```
   The report has:
   - `changed` — per song + field, branch value vs sheet value. AMQ links compare by file
     name only (`eudist`/`naedist` host differences are ignored); proposed links already use the
     branch's host (`branch_host`).
   - `added` — songs in the sheet but not on the branch.
   - `removed` — songs on the branch but not in the sheet (often songs added by hand — be careful).
   - `kept_branch_only_links` — links on the branch that the sheet lacks. These are never removed;
     just mention them.
4. Also compare the bot message's title/deadline (via `T deadline`) with `customize/config.ts`,
   and list any difference.
5. Show the user a compact table of all differences (ID, song, field, branch → sheet). If there
   are none, say the sorter is already in sync and stop. Otherwise ask which to apply (all,
   specific IDs, removals).
6. Apply only what was approved, editing the file in place (other songs' formatting untouched):
   ```bash
   T compare customize/songList.ts "$WORK/sheet/songList.ts" --apply all            # or --apply 21,45
   T compare customize/songList.ts "$WORK/sheet/songList.ts" --apply 21 --remove 13 # removals are explicit
   ```
   Edit `config.ts` by hand for approved deadline/title changes.
7. `npx tsc --noEmit`, `git diff` sanity check, commit with a message naming what changed (e.g.
   `Update Fool Night ED1 video link from mastersheet`, `Sync 3 songs from mastersheet`), then
   confirm and push as in step 5, and `git switch main`.

The favicon helper (step 3) can also swap an existing sorter's icon.
