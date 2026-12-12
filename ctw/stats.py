"""Stage 2: stats from posts.json (strict reply definition = API reply metadata)."""
import json, re, sys, statistics
from datetime import date, timedelta
from collections import Counter
from .common import cfg, load, save, hdir

def is_top_candidate(p):
    # "original" for TOP POSTS = authored, non-reply, non-repost; posts that start with @handle
    # but carry no reply metadata are excluded (they read like replies on a card).
    return p['kind'] in ('original', 'quote') and not p['at_start']

def is_build(p, kw):
    if p['kind'] != 'original' or p['at_start']: return False
    if not (p['media_keys'] or p['has_link']): return False
    t = p['text'].lower()
    return any(re.search(r'\b' + re.escape(k) + r'\b', t) for k in kw)

def streak(days):
    ds = sorted(date.fromisoformat(d) for d in days)
    best = (0, None, None); cur = 0; start = None; prev = None
    for d in ds:
        if prev and d - prev == timedelta(days=1): cur += 1
        else: cur = 1; start = d
        if cur > best[0]: best = (cur, start, d)
        prev = d
    return best

def hidden(handle, C):
    """hide option: config 'hide' + data/<h>/hide.json, each {"ids": [...], "keywords": [...]}"""
    import os
    ids, kws = set(C.get('hide', {}).get('ids', [])), list(C.get('hide', {}).get('keywords', []))
    f = hdir(handle, 'hide.json')
    if os.path.exists(f):
        h = json.load(open(f)); ids |= set(map(str, h.get('ids', []))); kws += h.get('keywords', [])
    kws = [k.lower() for k in kws if k]
    return lambda p: p['id'] in ids or any(k in p['text'].lower() for k in kws)

def rate_per_day(windows, lifetime_posts=None, created=None):
    """Pooled rate over all sample windows (sum of gaps / sum of spans), capped at the lifetime average
    (one-page windows over-sample posting bursts)."""
    from datetime import datetime, date
    n = 0; span = 0.0
    for w in windows:
        a = datetime.fromisoformat(w['start'].replace('Z', '+00:00')); b = datetime.fromisoformat(w['end'].replace('Z', '+00:00'))
        sp = (b - a).total_seconds() / 86400
        if w['n'] >= 10 and sp > 0: n += w['n'] - 1; span += sp
    pooled = n / span if span else None
    life = None
    if lifetime_posts and created:
        days = max(1, (date.today() - date.fromisoformat(created)).days)
        life = lifetime_posts / days
    if pooled is None: return life
    return min(pooled, life) if life else pooled

def run(handle):
    C = cfg(); ALL = load(handle, 'posts.json'); COV = load(handle, 'coverage.json')
    sampled = COV['mode'] == 'sampled'
    hide = hidden(handle, C)
    # ratio stats use the activity sample only; highlight posts only feed the top lists
    P = [p for p in ALL if p['src'] == 'sample']
    tot = len(P); views = sum(p['views'] for p in P); likes = sum(p['likes'] for p in P)
    kinds = Counter(p['kind'] for p in P)
    R = [p for p in P if p['kind'] == 'reply']
    rv = sum(p['views'] for p in R)
    days = sorted({p['date'] for p in P})
    sl, s0, s1 = streak(days)
    top = max(P, key=lambda p: p['views']) if P else None
    POOL = [p for p in ALL if not hide(p)]
    cands = sorted([p for p in POOL if is_top_candidate(p)], key=lambda p: (-p['views'], p['id']))
    origs = [p for p in P if p['kind'] == 'original' and not p['at_start']]
    if sampled:  # builder share over sampled originals + original-only search results
        origs = [p for p in ALL if p['kind'] == 'original' and not p['at_start']]
    builds_s = [p for p in origs if is_build(p, C['builder_keywords'])]
    builds = sorted([p for p in POOL if is_build(p, C['builder_keywords'])], key=lambda p: -p['views'])
    quotes = sorted([p for p in POOL if p['kind'] == 'quote'], key=lambda p: -p['views'])
    R_pool = [p for p in POOL if p['kind'] == 'reply']
    top_pool = max(POOL, key=lambda p: p['views']) if POOL else None
    months = Counter(p['date'][:7] for p in P)
    S = dict(
        handle=handle, year=C['year'], posts=tot, impressions=views, likes=likes,
        kinds=dict(kinds), at_start_no_meta=sum(p['at_start'] for p in P),
        active_days=len(days), streak_days=sl,
        streak_start=s0.isoformat() if s0 else None, streak_end=s1.isoformat() if s1 else None,
        reply_count=len(R), reply_impressions=rv,
        reply_share_posts=len(R) / tot if tot else 0, reply_share_impr=rv / views if views else 0,
        reply_likes=sum(p['likes'] for p in R),
        replies_over_1k=sum(p['views'] >= 1000 for p in R),
        others_over_1k=sum(p['views'] >= 1000 for p in P if p['kind'] != 'reply'),
        top_post_id=top['id'] if top else None, top_post_views=top['views'] if top else 0,
        top_post_kind=top['kind'] if top else None,
        top_post_share=(top['views'] / views) if views else 0,
        median_views=statistics.median([p['views'] for p in P]) if P else 0,
        originals=len(origs), build_posts=len(builds_s),
        build_share=len(builds_s) / len(origs) if origs else 0,
        mode=COV['mode'], n_sample=len(P), n_highlight=len(ALL) - len(P),
        sample_months=len({p['date'][:7] for p in P}), posts_per_day_est=rate_per_day(COV.get('windows', []), COV.get('lifetime_posts'), COV.get('account_created')) if sampled else (tot / max(len(days), 1)),
        pool_top_id=top_pool['id'] if top_pool else None, pool_top_views=top_pool['views'] if top_pool else 0,
        hidden_count=sum(hide(p) for p in ALL),
        est_year_impressions=None,
        quote_repost_share=(kinds.get('quote', 0) + kinds.get('repost', 0)) / tot if tot else 0,
        quote_count=kinds.get('quote', 0), repost_count=kinds.get('repost', 0),
        media_posts=sum(bool(p['media_keys']) for p in P),
        months=dict(sorted(months.items())),
        best_month=max(months.items(), key=lambda kv: kv[1])[0] if months else None,
        top_original_ids=[p['id'] for p in cands[:10]],
        top_reply_ids=[p['id'] for p in sorted(R_pool, key=lambda p: (-p['views'], p['id']))[:10]],
        build_ids=[p['id'] for p in builds[:10]], top_quote_ids=[p['id'] for p in quotes[:10]],
    )
    if sampled and P:
        # year impressions estimate = mean views per sampled post (top post excluded) x est. posts/day x days covered
        from datetime import date as _d
        vs = sorted(p['views'] for p in P)[:-1] or [0]
        days_cov = (_d.fromisoformat(COV['last']) - max(_d.fromisoformat(f"{C['year']}-01-01"), _d.fromisoformat(COV['account_created'] or f"{C['year']}-01-01"))).days + 1
        est = statistics.mean(vs) * (S['posts_per_day_est'] or 0) * days_cov
        S['est_year_impressions'] = int(est)
        S['top_post_id'] = S['pool_top_id']; S['top_post_views'] = S['pool_top_views']
        S['top_post_share'] = S['pool_top_views'] / (est + S['pool_top_views']) if est else 0
    dc = Counter(p['date'] for p in P); bd = max(dc.items(), key=lambda kv: kv[1]) if dc else (None, 0)
    S['busiest_day'], S['busiest_day_posts'] = bd
    S['lifetime_posts'] = COV.get('lifetime_posts'); S['account_created'] = COV.get('account_created')
    save(handle, 'stats.json', S)
    print(json.dumps({k: v for k, v in S.items() if not isinstance(v, (list, dict))}, indent=1))
    return S

if __name__ == '__main__':
    run(sys.argv[1])
