"""CT DUO: (a) who the user interacted with most (own replies + quotes + @mentions, self excluded);
(b) who interacted with the user most (replies/mentions TO the user from data/<h>/inbound/*.json,
fetched with search_posts_all '(to:<h> OR @<h>) -from:<h>' in a capped number of time windows)."""
import json, glob, os, sys
from collections import Counter, defaultdict
from .common import cfg, load, save, hdir

def run(handle):
    C = cfg(); P = load(handle, 'posts.json'); PR = load(handle, 'profile.json'); COV = load(handle, 'coverage.json')
    me = PR['id']; meh = PR['handle'].lower()
    # id -> username from every page we have (includes.users + mention entities)
    names = {}; pfps = {}
    for f in glob.glob(hdir(handle, 'pages', '*.json')) + glob.glob(hdir(handle, 'inbound', '*.json')):
        d = json.load(open(f))
        for u in (d.get('includes') or {}).get('users', []) or []:
            names[u['id']] = u['username']
            if u.get('profile_image_url'): pfps[u['username'].lower()] = u['profile_image_url'].replace('_normal.', '_400x400.')
        dd = d.get('data') or []
        for t in (dd if isinstance(dd, list) else [dd]):
            for m in ((t.get('entities') or {}).get('mentions') or []):
                if m.get('id'): names[m['id']] = m['username']
    # quoted post authors: includes.tweets
    qa = {}
    for f in glob.glob(hdir(handle, 'pages', '*.json')):
        d = json.load(open(f))
        for t in (d.get('includes') or {}).get('tweets', []) or (d.get('includes') or {}).get('posts', []) or []:
            if t.get('author_id'): qa[t['id']] = t['author_id']
    rep = Counter(); quo = Counter(); men = Counter(); tot = Counter()
    sample = [p for p in P if p['src'] == 'sample']
    for p in sample:
        touched = set()
        if p['kind'] == 'reply' and p.get('reply_to') and p['reply_to'] != me:
            h = names.get(p['reply_to']) or p.get('reply_to_handle')
            if h: rep[h.lower()] += 1; touched.add(h.lower())
        if p['kind'] == 'quote':
            for r in p['refs']:
                if r.get('type') == 'quoted' and qa.get(r['id']) and qa[r['id']] != me:
                    h = names.get(qa[r['id']])
                    if h: quo[h.lower()] += 1; touched.add(h.lower())
        if True:
            import re
            for h in re.findall(r'@(\w{1,15})', p['text']):
                if h.lower() != meh and h.lower() not in touched: men[h.lower()] += 1; touched.add(h.lower())
        for h in touched: tot[h] += 1
    canon = {v.lower(): v for v in names.values()}
    out = dict(mode=COV['mode'], n_own=len(sample),
               interactions=[dict(handle=canon.get(h, h), total=n, replies=rep[h], quotes=quo[h], mentions=men[h]) for h, n in tot.most_common(30)])
    if tot:
        h, n = tot.most_common(1)[0]
        canon = next((v for v in names.values() if v.lower() == h), h)
        out['a'] = dict(handle=canon, total=n, replies=rep[h], quotes=quo[h], mentions=men[h], runner_up=tot.most_common(3)[1:],
                        pfp=pfps.get(h))
    # (b) inbound
    ib = sorted(glob.glob(hdir(handle, 'inbound', '*.json')))
    cnt = Counter(); seen = set(); n_in = 0
    for f in ib:
        d = json.load(open(f))
        for t in d.get('data') or []:
            if t['id'] in seen or t.get('author_id') == me: continue
            seen.add(t['id']); n_in += 1; cnt[t.get('author_id')] += 1
    if cnt:
        uid, n = cnt.most_common(1)[0]; h = names.get(uid)
        if h and n >= 2:
            out['b'] = dict(handle=h, count=n, sample_size=n_in, pages=len(ib), runner_up=[(names.get(u), c) for u, c in cnt.most_common(3)[1:]],
                            pfp=pfps.get(h.lower()), sampled=True)
    save(handle, 'duo.json', out); print(json.dumps(out, default=str))
    return out
if __name__ == '__main__':
    run(sys.argv[1])
