#!/usr/bin/env python3
"""Mechanical helper for the data pull (the agent only makes the X MCP calls and passes result files back).
  pull.py init <h>                     reads data/<h>/profile_raw.json, estimates reads, writes windows + fetch.json (full or sampled)
  pull.py next <h> [n=15]              prints the next <n> x.search_posts_all argument objects (JSON lines, with "idx")
  pull.py save <h> <idx>=<file> ...    saves each result file as a page and records the next token (a window is done when it has none)
  pull.py status <h>                   posts so far, windows open, reads used
  pull.py prep <h>                     ingest + stats + duo, then prints the enrich / accounts / inbound call arguments
  pull.py save-extra <h> <kind> <file> [n]   kind = enrich | accounts | inbound
"""
import json, os, re, sys, math
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
CFG = json.load(open('config/thresholds.json')); YEAR = CFG['year']
POST_FIELDS = ["created_at", "public_metrics", "attachments", "note_post", "text", "conversation_id", "entities"]
COMMON = {"post.fields": POST_FIELDS, "expansions": ["referenced_posts", "in_reply_to_user_id", "attachments.media_keys"],
          "media.fields": ["type", "url", "preview_image_url", "variants"], "max_results": 25, "sort_order": "recency"}
BUDGET_READS = 700          # reads we are willing to spend on one video (daily budget is ~1,000)
MAX_PAGES_SAMPLED = 1

def p(h, *a): return os.path.join('data', h, *a)
def load(h, f): return json.load(open(p(h, f)))
def save(h, f, d): json.dump(d, open(p(h, f), 'w'))
iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')

def read_result(path):
    """MCP result file -> parsed JSON payload (follows the 'Full text:' pointer, tolerates U+2028 etc.)"""
    txt = open(path).read(); m = re.search(r'Full text: (\S+?\.txt)', txt)
    if m: txt = open(m.group(1)).read()
    line = next((l for l in txt.split('\n') if l.startswith('{')), None)
    if line is None: raise SystemExit(f'no JSON payload in {path}: {txt[:300]}')
    return json.loads(line, strict=False), txt

def init(h):
    prof = load(h, 'profile_raw.json')['data']; pm = prof['public_metrics']
    if prof.get('protected'): raise SystemExit('PROTECTED account: stop and tell the user')
    now = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=1)
    y0 = datetime(YEAR, 1, 1, tzinfo=timezone.utc)
    created = datetime.fromisoformat(prof['created_at'].replace('Z', '+00:00'))
    start = max(y0, created); days_year = max(1, (now - start).days)
    age = max(1, (now - created).days)
    est = int(pm['tweet_count'] * min(1.0, days_year / age) * 1.25)   # +25%: accounts usually post more recently than their lifetime average
    est = min(est, pm['tweet_count'])
    reads = int(est / 25 * 1.15) + 60
    mode = 'full' if reads <= BUDGET_READS else 'sampled'
    if mode == 'full':
        n = max(1, min(60, math.ceil(est / 75)))      # about 3 pages per window, so rounds stay short
        step = (now - start) / n
        wins = [[iso(start + step * i), iso(start + step * (i + 1)) if i < n - 1 else None] for i in range(n)]
        maxp = 999
    else:
        n = 6; step = (now - start) / n; maxp = MAX_PAGES_SAMPLED
        wins = [[iso(start + step * i), iso(start + step * (i + 1)) if i < n - 1 else None] for i in range(n)]
    save(h, 'pull.json', dict(handle=prof['username'], windows=[dict(idx=i, start=w[0], end=w[1], page=0, token=None, done=False, n=0, maxp=maxp) for i, w in enumerate(wins)],
                              reads=0, est_posts=est, mode=mode))
    save(h, 'fetch.json', dict(mode=mode, notes=('estimated reads %d > budget %d: sampled' % (reads, BUDGET_READS)) if mode == 'sampled' else 'full year, search windows'))
    print(f"@{prof['username']}: lifetime posts {pm['tweet_count']:,}, est. 2026 posts ~{est:,}, est. reads ~{reads} -> mode {mode.upper()}, {len(wins)} windows")
    if mode == 'sampled': print('SAMPLED mode: say so in the plan you show the user (the video labels every ratio as a sample).')

def nxt(h, n=15):
    st = load(h, 'pull.json'); out = 0
    for w in st['windows']:
        if w['done'] or out >= n: continue
        a = dict(COMMON, query=f"from:{st['handle']}", start_time=w['start'])
        if w['end']: a['end_time'] = w['end']
        if w['token']: a['next_token'] = w['token']
        print(json.dumps(dict(idx=w['idx'], tool='x.search_posts_all', arguments=a))); out += 1
    if out == 0: print('ALL WINDOWS DONE')

def save_pages(h, items):
    st = load(h, 'pull.json'); os.makedirs(p(h, 'pages'), exist_ok=True)
    for it in items:
        i, f = it.split('=', 1); w = st['windows'][int(i)]
        d, txt = read_result(f); data = d.get('data') or []
        json.dump(d, open(p(h, 'pages', f"w{int(i):02d}_{w['page']:03d}.json"), 'w'))
        w['n'] += len(data); w['page'] += 1; st['reads'] += 1
        tok = (d.get('meta') or {}).get('next_token')
        w['token'] = tok; w['done'] = (not tok) or len(data) == 0 or w['page'] >= w['maxp']
        if 'rate limit' in txt.lower() and not data: print(f'WARNING window {i}: rate limited? re-run it later'); w['done'] = False
        ts = [t['created_at'] for t in data if t.get('created_at')]
        if ts: w['oldest'] = min(ts + ([w['oldest']] if w.get('oldest') else []))
        # straggler: a busy window still open after 3 pages -> split the not-yet-read remainder [start, oldest seen) into 3 fresh windows (no extra reads)
        if not w['done'] and w['page'] >= 3 and w.get('oldest') and w['oldest'][:19] > w['start'][:19].replace('Z', ''):
            a = datetime.fromisoformat(w['start'].replace('Z', '+00:00')); b = datetime.fromisoformat(w['oldest'].replace('Z', '+00:00'))
            if (b - a).total_seconds() > 3 * 3600:
                k = 3; step = (b - a) / k; w['done'] = True; w['split'] = True
                for j in range(k):
                    st['windows'].append(dict(idx=len(st['windows']), start=iso(a + step * j), end=iso(a + step * (j + 1)), page=0, token=None, done=False, n=0, maxp=w['maxp']))
                print(f'window {i} is busy: split its unread part into windows {len(st["windows"]) - k}..{len(st["windows"]) - 1}')
    save(h, 'pull.json', st); status(h)

def status(h):
    st = load(h, 'pull.json'); op = [w['idx'] for w in st['windows'] if not w['done']]
    print(f"posts so far {sum(w['n'] for w in st['windows']):,} (est. {st['est_posts']:,}); search reads used {st['reads']}; windows open {len(op)}/{len(st['windows'])} {op[:20]}")

def prep(h):
    import subprocess
    for m in ('ingest', 'stats', 'enrich', 'duo'):
        subprocess.run([sys.executable, '-m', f'ctw.{m}', h], check=True, stdout=subprocess.DEVNULL if m != 'ingest' else None)
    req = load(h, 'enrich_request.json') if os.path.exists(p(h, 'enrich_request.json')) else None
    if req: print('ENRICH ->', json.dumps(dict(tool='x.get_posts_by_ids', arguments=req['arguments'] if 'arguments' in req else req)), '\n   save with: tools/pull.py save-extra', h, 'enrich <result_file>')
    duo = load(h, 'duo.json'); top = [x['handle'] for x in duo.get('interactions', [])[:15]]
    if top: print('ACCOUNTS ->', json.dumps(dict(tool='x.get_users_by_usernames', arguments=dict(usernames=top, **{'user.fields': ["description", "name", "username", "verified", "verified_type", "profile_image_url", "url", "public_metrics", "entities", "created_at"], 'expansions': ["affiliation"]}))), '\n   save with: tools/pull.py save-extra', h, 'accounts <result_file>')
    prof = load(h, 'profile_raw.json')['data']; y0 = datetime(YEAR, 1, 1, tzinfo=timezone.utc); now = datetime.now(timezone.utc) - timedelta(minutes=1)
    k = 4; step = (now - y0) / k
    for i in range(k):
        a = dict(COMMON, query=f"(to:{prof['username']} OR @{prof['username']}) -from:{prof['username']}", start_time=iso(y0 + step * i), end_time=iso(y0 + step * (i + 1)) if i < k - 1 else None,
                 max_results=25, **{'user.fields': ["username", "profile_image_url"]}); a['expansions'] = ["author_id"]; a.pop('media.fields', None); a['post.fields'] = ["created_at", "author_id"]
        if a['end_time'] is None: del a['end_time']
        print(f'INBOUND {i} ->', json.dumps(dict(tool='x.search_posts_all', arguments=a)), f'\n   save with: tools/pull.py save-extra {h} inbound <result_file> {i}')
    print('ONE page per inbound window is enough (4 reads). The CT DUO screen labels it a sample.')

def save_extra(h, kind, f, n=1):
    d, _ = read_result(f)
    if kind == 'enrich': os.makedirs(p(h, 'pages'), exist_ok=True); json.dump(d, open(p(h, 'pages', 'zz_enrich.json'), 'w'))
    elif kind == 'accounts': os.makedirs(p(h, 'accounts'), exist_ok=True); json.dump(d, open(p(h, 'accounts', '001.json'), 'w'))
    elif kind == 'inbound': os.makedirs(p(h, 'inbound'), exist_ok=True); json.dump(d, open(p(h, 'inbound', f'{int(n):03d}.json'), 'w'))
    else: raise SystemExit('kind = enrich | accounts | inbound')
    print('saved', kind, len(d.get('data') or []), 'items')

if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    {'init': lambda: init(a[0]), 'next': lambda: nxt(a[0], int(a[1]) if len(a) > 1 else 15), 'save': lambda: save_pages(a[0], a[1:]),
     'status': lambda: status(a[0]), 'prep': lambda: prep(a[0]), 'save-extra': lambda: save_extra(*a)}[c]()
