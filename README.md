# CT Wrapped

Turn any X @handle into a **1080×1920, 60 fps vertical "year on Crypto Twitter" video** (under 35 s, 90 BPM, generated music): your 2026 numbers, top posts, your **arc** (Main Character · Reply Guy · Builder · Machine · Signal Booster), your **CT DUO**, and your **CRYPTO DNA** (favourite coin + favourite project).

It is built to be run by an AI agent: a user sends their `@handle`, the agent reads their *public* posts through the X MCP tools (no login, no X connection), runs this pipeline, and sends the MP4 back.

## Use it (click and go)
1. Open the CT Wrapped bot, send your **@handle**.
2. ~10 minutes later you get your MP4. Attach it to your own post; the bot never posts for you.

## Install the skill in your own agent
Copy `skill/SKILL.md` (the skill) and `skill/GREETING.md` (first message) into your agent's skills. The skill clones this repo and bootstraps itself on first use (`scripts/setup.sh`).

## Run it by hand
```bash
git clone https://github.com/daweezy13/ct-wrapped && cd ct-wrapped
scripts/setup.sh                                  # python deps, npm install, Chrome (downloads one if missing), ffmpeg check, smoke test
python3 tools/make_fixture.py builder             # synthetic account, no X access needed
./ctwrap _fixture_builder all                     # -> renders/_fixture_builder_ct_wrapped.mp4
```
For a real handle, put its public posts in `data/<handle>/` (`profile_raw.json` + search pages). `tools/pull.py` automates the bookkeeping while an agent makes the X tool calls (see `skill/SKILL.md`). Then `./ctwrap <handle> all`.

Hide a post: `CTW_HIDE="<post id>,<keyword>" ./ctwrap <handle> all`.

## Requirements
Python 3.9+ (numpy, Pillow), Node 18+, ffmpeg, Chrome/Chromium (setup downloads Chrome for Testing if none is found). Linux or macOS. About 1 GB disk, 2 GB RAM.

## Layout
`ctwrap` entry · `ctw/` pipeline stages (ingest → stats → arc → duo → dna → media → palette → script → music → verify) · `render/` HTML template + puppeteer renderer + bundled fonts · `config/` thresholds and coin list · `tools/` data-pull and fixture helpers · `scripts/setup.sh` · `skill/` agent skill and greeting.

## How it decides
Every number on screen is recounted from the saved posts and checked before rendering (`CHECK FAILED` stops the render). When an account posts too much for the daily read budget, it falls back to a sample and says so on screen. Rules are in `config/thresholds.json`.

## Troubleshooting
- `NOT READY` from setup: read the `FAILED:` line (usually missing Node/ffmpeg or Chrome shared libraries).
- Chrome won't start: set `CHROME_PATH=/path/to/chrome`.
- Rate limited (429): wait for the reset time and re-run `tools/pull.py next`.

## Privacy
Only public posts are read. Data stays in `data/` on the machine running the bot (git-ignored). Nothing is posted anywhere.

MIT licensed. Made by [@0xdgw](https://x.com/0xdgw).
