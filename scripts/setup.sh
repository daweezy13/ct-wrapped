#!/usr/bin/env bash
# One-time setup for a fresh box. Idempotent. Usage: scripts/setup.sh   (run from anywhere)
# Installs: python deps (numpy, Pillow), node deps (puppeteer-core), Chrome (if missing), checks ffmpeg.
# Writes .ctw_env (CHROME_PATH) which ./ctwrap sources automatically.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"; ENVF="$ROOT/.ctw_env"; ok=1
say() { echo "[setup] $*"; }

# 1. python deps
if python3 -c "import numpy, PIL" 2>/dev/null; then say "python deps ok"; else
  say "installing numpy + Pillow"
  pip3 install --quiet numpy Pillow 2>/dev/null || pip3 install --quiet --user numpy Pillow 2>/dev/null \
    || pip3 install --quiet --break-system-packages numpy Pillow || { say "FAILED: pip install numpy Pillow"; ok=0; }
fi

# 2. node deps
command -v node >/dev/null && command -v npm >/dev/null || { say "FAILED: node/npm missing (install Node 18+)"; exit 1; }
if [ ! -d render/node_modules/puppeteer-core ]; then say "npm install (render/)"; (cd render && npm install --silent --no-audit --no-fund) || { say "FAILED: npm install"; ok=0; }; else say "node deps ok"; fi

# 3. ffmpeg
if command -v ffmpeg >/dev/null; then say "ffmpeg ok"; else
  say "ffmpeg missing, trying to install"
  ( (command -v sudo >/dev/null && sudo -n true 2>/dev/null && SUDO=sudo || SUDO=""); \
    $SUDO apt-get install -y -qq ffmpeg >/dev/null 2>&1 || brew install ffmpeg >/dev/null 2>&1 ) || true
  command -v ffmpeg >/dev/null && say "ffmpeg installed" || { say "FAILED: install ffmpeg (needs libx264 + aac)"; ok=0; }
fi

# 4. Chrome: honour CHROME_PATH, then well-known paths, then download a pinned-stable Chrome for Testing (no root needed)
find_chrome() {
  for c in "${CHROME_PATH:-}" /usr/bin/google-chrome /usr/bin/google-chrome-stable /usr/bin/chromium /usr/bin/chromium-browser \
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$(command -v google-chrome 2>/dev/null)" "$(command -v chromium 2>/dev/null)"; do
    [ -n "${CTW_FORCE_DOWNLOAD:-}" ] && break   # test hook: ignore system Chrome
    [ -n "$c" ] && [ -x "$c" ] && { echo "$c"; return; }
  done
  # previously downloaded by this script
  ls -d "$ROOT"/.chrome/chrome/*/chrome-linux64/chrome 2>/dev/null | head -1
}
CH="$(find_chrome)"
if [ -z "$CH" ]; then
  say "Chrome missing, downloading Chrome for Testing into .chrome/"
  (cd render && npx --yes @puppeteer/browsers install chrome@stable --path "$ROOT/.chrome" >/dev/null 2>&1) || say "download failed"
  CH="$(find_chrome)"
fi
if [ -n "$CH" ]; then
  # missing shared libs? (common on minimal images)
  if command -v ldd >/dev/null && ldd "$CH" 2>/dev/null | grep -q "not found"; then
    say "Chrome needs system libs: $(ldd "$CH" | grep 'not found' | awk '{print $1}' | tr '\n' ' ')"
    (command -v sudo >/dev/null && sudo -n true 2>/dev/null && SUDO=sudo || SUDO=""
     $SUDO apt-get install -y -qq libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libpango-1.0-0 libcairo2 >/dev/null 2>&1) || true
  fi
  echo "export CHROME_PATH=\"$CH\"" > "$ENVF"; say "Chrome: $CH"
else say "FAILED: no Chrome. Install google-chrome or set CHROME_PATH"; ok=0; fi

# 5. smoke test: render one still of a synthetic fixture (no X reads)
if [ "$ok" = 1 ]; then
  python3 tools/make_fixture.py builder >/dev/null 2>&1 && ./ctwrap _fixture_builder plan >/dev/null 2>&1 \
    && (cd render && source "$ENVF" && node render.js _fixture_builder stills /tmp/ctw_smoke >/dev/null 2>&1) \
    && [ -f /tmp/ctw_smoke/01_logo.jpg ] && say "smoke test ok" || { say "smoke test FAILED (see README troubleshooting)"; ok=0; }
  rm -rf data/_fixture_builder /tmp/ctw_smoke
fi
[ "$ok" = 1 ] && say "READY" || { say "NOT READY"; exit 1; }
