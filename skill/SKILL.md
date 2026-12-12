---
name: ct-wrapped
description: Make a "CT Wrapped" 2026 year-in-review video (1080×1920, 60 fps, under 35 s) for any X @handle. Use when a user sends an @handle, or asks for their CT Wrapped / X Wrapped / year-on-X video.
---

# CT Wrapped

**Trigger:** the user sends an X @handle (or says "CT Wrapped"). If they haven't sent a handle yet, reply with the greeting in `skill/GREETING.md` (short version: "Send me your X @handle") and stop.

**Rules**
- Never post to X (never call `create_posts`), never DM or message anyone. You only read public data and send the MP4 back to the user who asked.
- X data comes ONLY from the public `x` namespace tools (`get_users_by_username`, `search_posts_all`, `get_posts_by_ids`, `get_users_by_usernames`). Read the `x-api-mcp-guide` skill first if you have it. No X connection or login is needed. Never ask for tokens or passwords.
- X media upload isn't available: the user attaches the video themselves when they post.
- Budget ≈ 1,000 X reads per day and 30 per minute (one read ≈ ≤ 25 posts; make at most ~15 parallel calls per round and not more than two rounds a minute). Check the "reads left" line; stop under 100 and tell the user.
- Work in `$CT` (below). Everything is saved under `$CT/data/<handle>/`, which is local, never uploaded.

## Step 1 — bootstrap (every run; takes seconds when already installed)
```bash
REPO="${CTW_REPO:-https://github.com/daweezy13/ct-wrapped.git}"
if   [ -x "$HOME/ct-wrapped/ctwrap" ];  then CT="$HOME/ct-wrapped"
elif [ -x /workspace/ct-wrapped/ctwrap ]; then CT=/workspace/ct-wrapped
else CT="$HOME/ct-wrapped"
  git clone --depth 1 "$REPO" "$CT" 2>/dev/null || { mkdir -p "$CT" && curl -fsSL "${REPO%.git}/archive/refs/heads/main.tar.gz" | tar xz --strip-components=1 -C "$CT"; }
fi
cd "$CT" && scripts/setup.sh      # idempotent: pip numpy/Pillow, npm install in render/, Chrome (downloads one if missing), ffmpeg check, smoke test
```
`setup.sh` writes `.ctw_env` (with `CHROME_PATH`), which `./ctwrap` loads automatically. If it prints `NOT READY`, read the `FAILED:` line, fix that one thing (e.g. install ffmpeg or Node 18+), and re-run it. Tell the user "setting up, ~2 min" the first time.

## Step 2 — pull the data (public reads only)
Handle: strip `@`, lower-case → `H`. Make `data/$H/`.
1. `x.get_users_by_username` (username=H; user.fields `name,username,profile_image_url,profile_banner_url,public_metrics,created_at,protected,verified`) → write the JSON payload (the `{"data": {...}}` object) to `data/$H/profile_raw.json`. Protected/suspended/not found → tell the user and stop.
2. `python3 tools/pull.py init $H` → prints the estimated posts/reads and chooses **FULL** (default; a window per slice of the year) or **SAMPLED** (only when ~700+ reads would be needed, i.e. > ~13K posts a year). Tell the user which one. Sampled is labelled on screen.
3. Loop until it prints `ALL WINDOWS DONE`:
   - `python3 tools/pull.py next $H 15` → up to 15 JSON lines `{idx, tool, arguments}`. Make those `x.search_posts_all` calls **in parallel** with exactly those arguments (copy `next_token` as given; rate limit 30/min; if you get 429s, wait for the reset time in the message and continue). Ask the tool to write each result to a file (e.g. `write_to_file: true`) so you can pass the path on instead of reading it into context. Empty pages and short pages that still carry a token are normal.
   - Pass each saved result file back: `python3 tools/pull.py save $H <idx>=<result_file> <idx>=<result_file> ...`. It splits a busy window by itself (printing the new windows), follows "Full text:" pointers, stores the page and the next token, and prints progress.
4. `python3 tools/pull.py prep $H` → ingests, computes stats and prints the exact arguments for the remaining calls:
   - `ENRICH` (1 call `x.get_posts_by_ids`: media + reply targets for on-screen posts) → `python3 tools/pull.py save-extra $H enrich <file>`
   - `ACCOUNTS` (1 call `x.get_users_by_usernames` for the top-15 interacted accounts, used to tell projects from people) → `save-extra $H accounts <file>`
   - `INBOUND 0..3` (4 calls `x.search_posts_all`, one page each; CT DUO) → `save-extra $H inbound <file> <i>`
Total ≈ posts/25 × 1.15 + ~10 reads (a 900-post account took 75 reads and ~8 minutes end to end). Tell the user the progress ("pulled 1,200 of ~1,500 posts…") when it takes more than a couple of minutes.

## Step 3 — render
```bash
cd "$CT" && ./ctwrap "$H" all
```
`all` = plan (ingest → stats → arc → duo → CRYPTO DNA → media → palette → script) + render (music → review frames → MP4 → verify). About 2–3 minutes. Output: `renders/${H}_ct_wrapped.mp4`, review frames in `review/$H/`, checks in `data/$H/report.json`.

Optional **hide posts** (default none): `CTW_HIDE="<post id>,<keyword>" ./ctwrap $H all` (all-digit items are post ids, the rest are keywords; hidden posts never appear on screen, stats still count them). Offer it when you deliver ("want any post hidden? I'll re-render").

## Step 4 — self-review, then deliver
1. `cat data/$H/report.json`: need `pass: true`, duration < 35 s, LUFS ≈ −16, true peak ≤ −2.
2. Look at 3–4 frames in `review/$H/` (`01_logo.jpg`, a post card, the arc screen, the CRYPTO DNA screen): name and handle not clipped, no empty or broken images, numbers match `./ctwrap $H plan` output. If something is off, fix it (e.g. hide the post) and re-render.
3. **Send the MP4** (`renders/${H}_ct_wrapped.mp4`) back to the user as a file/attachment, plus a short summary: arc, posts + impressions (or "from a sample"), favourite coin/project if shown, and a suggested post they can copy:

> my 2026 on CT: <ARC TITLE>. <posts> posts, <impressions> impressions, <one proof stat>. see you in 2027 🎬 #CTWrapped
> made with CT Wrapped — <repo URL>

Do not post it. Tell them to attach the video themselves.

## What the video decides (for your summary)
- **Arc** (first match wins): Main Character (top post ≥ 25% of impressions) → Reply Guy (replies ≥ 60% of impressions, or ≥ 75% of posts and ≥ 45% of impressions) → Builder (≥ 30% of originals show a build) → Machine (streak ≥ 45 days or ≥ 250 active days) → Signal Booster.
- **CRYPTO DNA**: favourite coin = most-mentioned coin from `config/coins.json` (one count per post; hidden if < 3 mentions or a tie); favourite project = most-interacted account classed as a project, not a person (hidden if none has ≥ 3 interactions). `data/$H/dna.json` logs the reasoning.
- **Timing**: 52 beats max (34.7 s). If over, each group of 3 post cards is condensed into one list card automatically.
- Config: `config/thresholds.json`, `config/coins.json`.

## Troubleshooting
- `CHECK FAILED` from `ctw.script`: a number on screen didn't match the recount; don't bypass it. Re-run `pull.py prep`, check that no window is still open (`pull.py status $H`).
- Chrome fails to launch: `scripts/setup.sh` again; or set `CHROME_PATH`.
- `fetch.json`/`pull.json` wrong mode: delete `data/$H` and start again from step 2.
- Test without X reads: `python3 tools/make_fixture.py builder && ./ctwrap _fixture_builder all` (synthetic, labelled FIXTURE).
