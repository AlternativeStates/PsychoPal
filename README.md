# PsychoPal

A weekly, phone-friendly feed that keeps you on top of:

- **Papers** in 6 topics, in order of importance (papers per week, minimum–maximum):
  1. **Psychedelic research** (7–10): every aspect of the field, including clinical, preclinical, imaging, pharmacology and chemistry,
     experience and phenomenology, safety, epidemiology, policy and ethics. Any paper with a psychedelic in its title goes here.
  2. **Neuroimaging & brain stimulation** (4–7): technical EEG/MEG, fMRI, PET and MRI methods; TMS, TMS-EEG, tDCS/tACS, ultrasound, DBS.
  3. **Neuropsychopharmacology** (3–6): ketamine, stimulants (cocaine, amphetamine, methylphenidate), cannabis, serotonin PET and
     other psychopharmacology.
  4. **Biological psychiatry** (3–6): metabolic psychiatry first (mitochondria and brain energy, insulin resistance, ketogenic
     diet, GLP-1 drugs, metabolomics), then depression, addiction and PTSD, mainly preclinical (stress, fear and drug-seeking
     models), plus key human biology (biomarkers, genetics, post-mortem, imaging).
  5. **Neural dynamics & computational neuroscience** (2–5): EEG complexity, criticality, waves, aperiodic activity, information
     theory, whole-brain and neural-mass models, DCM, computational psychiatry.
  6. **Brain–body coupling** (2–4): heart, breath and gut rhythms and the brain; interoception.

  About 25 a week: a pinned "Top 5 for you", then each topic's minimum (one paper per sub-area first, e.g. ketamine, stimulants,
  cannabis), then the best of the rest. Higher topics get a small ranking bonus, so the Top 5 also leans towards psychedelics. A variety
  rule skips near-duplicates of a paper already picked; case reports, narrative reviews in weaker journals, editorials, oncology
  papers (outside psychedelics) and acupuncture/herbal-medicine papers rank lower, and book chapters, theses, repositories and
  conference abstracts rank much lower (-6: they should not take a journal paper's slot). Full conference papers (SIGGRAPH, IEEE,
  MICCAI) get -4: on topic they can still make it in, but not ahead of an equally on-topic journal paper. Journals in the two venue
  tiers get +3 / +1.5.
- **Wider science** (low priority): 4 cards a week from broad journals (Nature, Science, Cell, PNAS, eLife…) and papers or preprints
  from any field that many people are posting about on Bluesky. Ranked by journal, attention and brain/behaviour topics, not by
  similarity to your work. Never in the Top 5.
- **Funding** for your career stage (Wellcome, MRC, UKRI, NIHR, Royal Society, Leverhulme, MSCA, ERC, EMBO, HFSP, BBRF, Imperial…)
  plus new UKRI calls (incl. MRC) and new NIHR calls (postdoctoral awards, EME, mental-health topics). A **Major funders** box
  lists the main schemes of Wellcome, MRC/UKRI, NIHR and ERC every week, each with its status (open, apply anytime, opens
  soon, closed), whether or not anything changed; mark more schemes with `major: true` in `config/funding.yaml`. A new round of
  one of these schemes in the UKRI or NIHR list (e.g. "Future Leaders Fellowships: round 12") comes as one NEW CALL card and shows
  the scheme as open in the box, linked to the call, until it closes (`call_feed` + `call_match` in `funding.yaml`).
- **Conferences** (Psychedelic Science, INSIGHT, ICPR, ASSC, OHBM, IPEG, NRM, ECNP…) and **training** (SPM, FSL, TMS-EEG, CPC Zurich…).
  A card appears when an entry is new or its web page changes. Deadline countdowns are switched off (`deadlines: false` in
  `config/settings.yaml`): deadlines live in your own calendar.
- **Tools & methods**: new releases of neuroimaging software you use (one card per tool), brand-new GitHub repositories under neuro
  topics (ranked by stars), papers presenting software (including JOSS, the Journal of Open Source Software) and papers presenting
  new analysis methods (NeuroImage, Imaging Neuroscience, J Neurosci Methods, Nature Methods, HBM…). A paper counts as a tool or
  method paper only if its title names a tool or resource (toolbox, pipeline, package, dataset…), or names a method (benchmark,
  validation, segmentation…) or the abstract links code, with no finding stated in the title ("… reveals …" is a findings paper).
  The 4 Tools cards (`tool_papers_max`) go to the best such papers from any topic that were not already picked as papers, so a
  TMS-EEG toolbox that misses the neuroimaging quota still shows up here. Human neuro only; no reviews or editorials.
  A 👍 or ☆ on a tool card with a GitHub repo adds that repo to the release watch.
- Extras: newly registered psychedelic trials, 1–2 "Catch-up" classics, and 🔥 Buzz (papers being discussed on Bluesky).

Each item is a short card, like a post. A paper card summarises its abstract in a standard structure, **Aim · Methods · Results ·
Conclusion**, one or two sentences each, plus a small "Picked for" line that says why the script chose it (keywords, modality, the
closest of your own papers). You can 👍, 👎 (hide), ☆ save and share cards. The ✳ button
sends a paper to the Claude app (through the share menu) with a ready-made prompt asking for design, sample, results and limitations.
All your marks feed back into next week's ranking. The **Saved** tab exports all saved papers as one `.ris` file for Zotero.
The app works offline for the weeks you have opened (and the latest three). A warning banner appears at the top when something
went wrong that week (e.g. the literature databases could not be reached). There is also a searchable **archive** with
filters, a graph view and a literature search page. It is adapted from Patrick's Neurodynamics Digest.

## How it works

Every Monday morning, GitHub Actions runs a set of Python scripts. Without Claude (`llm.enabled: false`) **no AI model is
used** and it's free; Claude can be switched on for better summaries and preference learning (see "Optional: Claude" below).

**What starts a build.** There are three triggers:

| Trigger | When | Builds |
|---|---|---|
| GitHub's own timer | Monday 05:17 UTC | Last week, if it's still missing. It fires hours late or not at all for this repo, so it's only a free extra. |
| Laptop nudge (step G) | Once a week: Monday 07:30, or as soon as the laptop is next on | Last week, if it's still missing. This is the dependable one. |
| **⟳ button in the app** | Whenever you press it | The period you choose (see below). It always builds. |

The two automatic triggers check the site first and stop within seconds if an edition already covers last Monday to Sunday, so
an edition is never built twice. If the laptop is offline at 07:30, the nudge tries again every 10 minutes for an hour. After
that it waits until next Monday; the ⟳ button works at any time. The **Run workflow** button on GitHub (Actions › Weekly
PsychoPal) also still works.

**⟳ Get new cards now (in the app).** The ⟳ button at the top right asks for a period:
- **This week so far:** Monday to today. It builds this week's edition, marked "(so far)". Monday's automatic run completes it.
- **Last week:** Monday to Sunday of last week. Use it if Monday's edition is missing, or to rebuild it.
- **From a date to today:** for example after a holiday, up to 4 weeks back.

The build takes about 10 minutes, and you can close the app meanwhile. A bar under the header shows the progress, and a **Show**
button appears when the new cards are ready.

How the period is handled:
- Editions stay one per week. Each is filed under the week of its period's last day.
- Cards already shown in other editions are never repeated.
- The number of cards scales with the length of the period: about 11 papers for 3 days, 75 for 3 weeks.

The button needs phone sync to be connected: the same GitHub key does both (step F). With Claude on, a refresh costs about 1 cent.
The first build of each month also runs the web sweep, about 25 cents.

1. `psychopal/papers.py` queries PubMed, Europe PMC (8 searches at a time, 7-minute budget), OpenAlex, bioRxiv/medRxiv and arXiv,
   then removes duplicates; the per-search caps (PubMed 400, Europe PMC 600) grow with the period, so a 4-week catch-up keeps the
   tail of the big searches. It scores papers
   by keyword groups (`config/queries.json`), imaging modality, named researchers, journal, and similarity to **your own papers**
   and your 👍. With Claude on, a capped re-rank and taste bonus are added before selection (see below).
2. `psychopal/extras.py` adds trials from ClinicalTrials.gov, Catch-up classics from OpenAlex (one per topic), and Buzz from Bluesky
   and Hacker News. `psychopal/wider.py` picks the Wider science cards.
3. `psychopal/opportunities.py` re-reads every watched funding, conference and training page and spots changes. It also adds new UKRI
   calls (RSS feed) and new NIHR calls (its funding-opportunities list), reads each major scheme's status from its own page
   (e.g. UKRI "Opportunity status: Closed", Wellcome "Apply anytime") and builds the Major funders box. A "page updated" card
   appears only when Claude finds new status or dates on the page, or at most once every 4 weeks.
   Pages that block automated checks are marked `no_fetch: true` in the YAML. The card text is the `notes` written in the YAML (or, with Claude on, Claude's reading of the page).
4. `psychopal/tools_watch.py` collects new GitHub releases, new neuro repositories and new JOSS papers.
5. `psychopal/abstracts.py` writes the paper summaries. Structured abstracts (labelled Background / Methods / Results /
   Conclusions…) are mapped onto the four parts directly. For unstructured ones, each sentence is scored on cue phrases ("here we",
   "we recruited", "p < 0.05", "these findings suggest") and position, and the best labelling in reading order is chosen.
   Limitation sentences are left out. Abstracts under 60 words keep their plain text.
6. `psychopal/build_site.py` and `build_archive.py` write the static site in `site/`, which is deployed to GitHub Pages.

**Cost:** nothing without Claude (GitHub hosting and Actions are free); about $3–4 a year with Claude switched on.

### Optional: Claude (about $3–4 a year)
One switch, `llm.enabled` in `config/settings.yaml`, turns all of these on or off. The scripts still fetch, rank and render;
Claude only writes text, gives a small capped ranking bonus, and proposes watchlist entries.

| Feature | What Claude does | Model | Cost per year |
|---|---|---|---|
| Card text (`summarise.py`) | Paper cards: Aim / Methods / Results / Conclusion written from the abstract, plus "Why it matters for you". Other cards: a short post. Only new items are sent, as a few direct requests (about 2 minutes), and the text is cached for good. A batch would be 50% cheaper but can take up to an hour (`llm.use_batch`). | Haiku 5.5 | ≈ $0.60 |
| Pages (`opportunities.py`) | Reads changed funding, conference and course pages (status, dates; no countdowns), hides pages that are closed, and hides UKRI / NIHR calls you can't apply for. | Haiku 5.5 (same batch) | included |
| Re-rank (`prefs.py`) | Rates the week's ~80-paper shortlist 1–5 for you, giving a bonus between −2.5 and +2.5 points. The edition cut-off is ≈ 17 points, so it reorders papers but can't pull in an off-topic one. | Haiku 5.5 | ≈ $0.10 |
| Taste digest (`prefs.py`) | Monthly, once you have marked 10 or more cards (needs phone sync): writes a short profile of what you like plus a few terms to rank higher or lower (±1.5 points at most). It's shown at the top of the feed. | Haiku 5.5 | ≈ $0.02 |
| Web sweep (`monthly_sweep.py`) | On the first run of each month, searches the web (6 searches at most) for funding, conferences and courses not on your lists. | Sonnet 5.5 | ≈ $2–4 |

Safeguards:
- **Budget:** `llm.monthly_budget_usd` (default $1) is a soft monthly cap. Once it's used up, the feed falls back to scripted text
  until the 1st and shows a banner. The hard cap is the workspace spend limit in the Anthropic Console (step C).
- **Failures:** any Claude failure (refusal, timeout, bad key) gives that week's scripted text and script-only ranking, and the
  items are retried the next week.
- **Spend log:** the Actions run summary shows each run's cost and the month to date. Every run is logged in `state/runs.jsonl`,
  sweeps in `state/sweeps.jsonl`.

**To switch on:**
1. Do steps C and D below (a new key, and the spend limit).
2. Run the workflow once. Its summary should say "Claude key: (Claude is switched off; key tested anyway) OK". Every build also
   saves this verdict (OK or FAIL plus the reason; never the key) in `state/claude_check.json`.
3. Set `llm: enabled: true` in `config/settings.yaml`.

## One-time setup (≈20 minutes)

### A. Publish the repo (GitHub Desktop)
1. GitHub Desktop › **File › Add local repository…** › *Choose…* › `C:\Users\claud\Desktop\PsychoPal` › **Add repository**.
2. Check the account: **File › Options › Accounts** must show the GitHub account you want (e.g. `AlternativeStates`).
3. Click **Publish repository** (top bar). Name `PsychoPal`, **untick "Keep this code private"**, Organization: *None*
   (your personal account) › **Publish repository**.
4. **Repository › View on GitHub** (Ctrl+Shift+G) opens the repo page in your browser.
   If the account or repo name differs from `AlternativeStates/PsychoPal`, edit `github_repo` and `site_url` in
   `config/settings.yaml`, then commit and push.

### B. Turn on GitHub Pages
On the **repo page** (not your profile settings): the **⚙ Settings** tab at the right of the tab row (*Code · Issues ·
Pull requests · Actions · …*). Hidden on a narrow window? Click **…** at the end of the row. Left sidebar › section
*Code and automation* › **Pages** › *Build and deployment* › **Source: GitHub Actions**. Do not pick a suggested workflow:
the repo already has one (`.github/workflows/weekly.yml`).

### C. (Only if you switch Claude on) Get a Claude API key (Claude Console, platform.claude.com)
- **If your lab has a Claude Team plan:** the plan includes monthly API credits ($20 per Standard seat, $100 per Premium seat,
  pooled, max $500). An Owner claims them on claude.ai › **Organization settings › Billing › API credits**, by linking a Console
  organization (you can create one during the claim). The link can't be changed later, so pick the lab's Console org.
  Enterprise plans are not eligible; buy credits on the Console **Billing** page instead (≈$10 lasts about a year).
- In the Console (as Admin): **Settings › Workspaces › Create workspace** named `PsychoPal`; select it › **Spend limits** ›
  **$3/month**. This is the hard cap; PsychoPal's own `llm.monthly_budget_usd` ($1) normally stops well before it.
- **Settings › API keys › Create key**: name `PsychoPal GitHub`, Linked account = you (or a service account), **Workspace =
  PsychoPal**, expiration **1 year** (or the longest option short of "never"). Copy the `sk-ant-api…` key (shown once) with the
  Console's copy button and paste it into the secret as it is: no quotes, no spaces. A wrong paste is the usual cause of
  "401 invalid bearer token".
  Put its expiry date in `config/settings.yaml` › `llm.key_expires`: the feed then shows a warning 3 weeks before it runs out.
  The key lives only in GitHub's encrypted Secrets, never in the public code; the workspace spend limit caps any misuse.
  A key **not** tied to a workspace needs the workspace ID too: add it as a second secret `ANTHROPIC_WORKSPACE_ID` (`wrkspc_…`).

### D. GitHub secrets and variables
Repo › **Settings** › sidebar *Security* › **Secrets and variables › Actions**. Optional: tab **Variables** › `PSYCHOPAL_MAILTO`
(contact email for PubMed/OpenAlex); secret `NCBI_API_KEY` (free, from your NCBI account). Only if Claude is switched on:
**New repository secret** › Name `PSYCHOPAL_2027`, Secret = the key › **Add secret**. (The workflow also accepts the older
name `ANTHROPIC_API_KEY`. When you replace the key, edit the existing secret rather than adding one with a new name; a new name
also has to be changed in `.github/workflows/weekly.yml`.)

### E. First run
Repo › **Actions** tab › **Weekly PsychoPal** (left list) › **Run workflow** › `week_end` = `2026-11-08` › **Run workflow**.
Wait 10–40 min, open the run. The **summary** shows:
- the cards;
- the Claude key check, which tests the key even while Claude is switched off;
- the Claude cost line;
- the preferences received from your phone.

The `deploy` job shows the site address.

### F. Phone, sync and eligibility
- Open `https://<your-user-name-in-lowercase>.github.io/PsychoPal/` › iPhone: Share › **Add to Home Screen**; Android: ⋮ ›
  **Install app**.
- **Connect sync.** Without it, your 👍 / 👎 / ★ stay on the phone and nothing is learned from them, and the ⟳ button can't
  start a refresh.
  1. Tap the "local only · connect sync" pill (or **Sync** at the bottom of the archive) › "pre-filled new-token page".
  2. On GitHub: *Only select repositories* › **PsychoPal**. Under permissions, **Contents** and **Actions** should both already
     say *Read and write*. Expiry: 366 days. Then **Generate token**.
  3. Paste the token in the app › **Test & connect**.
  4. Do this once per device. The run summary then shows "Preferences: N liked / …".

  If your key was made before the ⟳ button existed, it has Contents only. Add **Actions: Read and write** to it on GitHub
  (Settings › Developer settings › Fine-grained tokens › your key › **Edit**). The app explains this if you press ⟳.
- Fill in `config/profile.yaml` (PhD date, nationality, recent countries) so fellowships you can't apply for are hidden.

### G. Laptop nudge (already set up on Claudio's laptop; nothing to do)
A Windows scheduled task, **PsychoPal weekly nudge**, runs `python -m psychopal.nudge` **once a week**: Monday at 07:30. If the
laptop was off or asleep then, it runs as soon as the laptop is on again. If the site or GitHub can't be reached, it tries again
every 10 minutes for an hour, then stops until next Monday.

When no edition covers last Monday to Sunday yet, the script pushes one small commit to the `weekly-nudge` branch. It pushes
with the GitHub login this laptop already uses for GitHub Desktop, so there are no new accounts or tokens. That push makes
`.github/workflows/nudge.yml` start the weekly build. The commit reuses GitHub's own copy of the files, so nothing from your
laptop is uploaded.
- **Log:** `%LOCALAPPDATA%\PsychoPal\nudge.log`. It's written only when the script acts or something fails.
- **Check by hand:** `.\.venv\Scripts\python -m psychopal.nudge --check`. To start a build if one is missing, leave out `--check`.
- **On a new laptop**, or if the task was removed: `.\.venv\Scripts\python -m psychopal.nudge --install`. Remove it with
  `--uninstall`.
- **Laptop off all week:** press ⟳ in the app and choose "Last week", or just open the laptop.

Check a key locally: `$env:ANTHROPIC_API_KEY="sk-ant-..."; .\.venv\Scripts\python -m psychopal.check_claude --force`

## Tuning (edit the files on github.com or locally; no code changes needed)

| What | File |
|---|---|
| Topics, keywords, weights, journals, named researchers; Wider science journals, tiers and Bluesky queries (`wider`). Within a topic, keyword groups are listed in priority order: each topic's minimum takes one paper per sub-area in that order (e.g. ketamine, stimulants, cannabis) | `config/queries.json` |
| Papers per week, papers per topic (`stream_quota`, in order of importance), variety threshold (`max_similarity`), Wider science cards, deadlines on/off | `config/settings.yaml` |
| Claude: master switch and monthly budget (`llm.enabled`, `llm.monthly_budget_usd`), models, key expiry; re-rank bonus (`rerank.max_bonus`), taste digest (`taste.min_marks`, `taste.max_bonus`), web sweep (`sweep.max_searches`); each feature can be switched off on its own | `config/settings.yaml` |
| Topic ranking bonus (`scoring.stream_bonus`) and the "psychedelic in the title" rule (`scoring.primary_stream`) | `config/queries.json` |
| Summary parts and their length (words per part, `LIMITS`) | `psychopal/abstracts.py` |
| Who you are (what Claude uses for "Why it matters for you", the re-rank and the web sweep) | `config/profile.md` |
| Eligibility facts | `config/profile.yaml` |
| Funding / conferences / training lists | `config/funding.yaml`, `conferences.yaml`, `training.yaml` (add `disabled: true` to stop tracking an entry; `no_fetch: true` + `deadline:` for sites that block automated checks) |
| Software to watch; GitHub topics for new repositories | `config/tools.yaml` |
| Your own papers (the relevance seed) | regenerate with `python scripts/seed_profile.py` after you publish |
| Archive filter chips | `config/tag_map.json` |

## Running it on your PC

```powershell
python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m psychopal.run_weekly                     # last full week
.\.venv\Scripts\python -m psychopal.run_weekly --end 2026-11-21    # this week so far (what the ⟳ button does); add --start for longer
$env:ANTHROPIC_API_KEY="sk-ant-..."; .\.venv\Scripts\python -m psychopal.run_weekly --llm-limit 5   # (Claude on) try Claude on 5 cards
.\.venv\Scripts\python -m psychopal.papers --end 2026-11-08 --reuse --claude   # (key set) see what the re-rank changes; writes only out/
.\.venv\Scripts\python -m psychopal.monthly_sweep --force --dry-run           # (key set) test the web sweep (~$0.25; changes nothing)
.\.venv\Scripts\python -m psychopal.prefs --digest --force --dry-run          # (key set) print the taste digest from your marks
.\.venv\Scripts\python -m http.server 8000 --directory site       # then open http://localhost:8000
.\.venv\Scripts\python -m psychopal.opportunities --check         # are all watched pages reachable?
```

Other flags: `--week-end YYYY-MM-DD` (rebuild a given week; re-running a week is safe), `--reuse-papers` (re-score the cached
search after editing `queries.json`), `--skip buzz,catchup,...`.

## Robustness

- Each source and each stage fails on its own. A failure appears as a short "Run notes" line at the bottom of the week, and the
  edition still publishes.
- If a weekly run fails completely, GitHub emails you.
- Nothing is shown twice: every card ever shown is kept in `state/items.jsonl`.
- 👎 on any card hides it for good, and similar papers rank lower.
- Re-running a week rebuilds that week only; it never duplicates cards.

## Privacy

The repo and site are public, but the site is hidden from search engines (`noindex`, `robots.txt`). Your config and your
likes/saves (as item ids, on the `user-state` branch) are visible to anyone who opens the repo. Your sync token stays only in your
browser.
