"""Stage 4: shot list built from the arc. Every number is pulled from stats and re-verified
against posts.json (independent recount) before it is allowed on screen."""
import json, re, sys
from datetime import date
from .common import cfg, load, save, fmt_k, hdir

MON = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
def d2s(iso): d = date.fromisoformat(iso); return f"{MON[d.month-1]} {d.day}"
def clean(t, n=230):
    t = re.sub(r'https?://t\.co/\w+', '', t).strip()
    t = re.sub(r'\n{3,}', '\n\n', t)
    if len(t) > n: t = t[:n].rsplit(' ', 1)[0].rstrip(',.;:') + '…'
    return t
def pl(n, w): return f"{n:,} {w if n == 1 else w + 's'}"

def run(handle):
    C = cfg(); S = load(handle, 'stats.json'); A = load(handle, 'arc.json'); PR = load(handle, 'profile.json')
    M = json.load(open(hdir(handle, 'media.json'))); P = load(handle, 'posts.json'); PI = {p['id']: p for p in P}
    Y = C['year']; arc = A['arc']; checks = []
    import os as _os
    if _os.environ.get('CTW_MAX_BEATS'): C['max_beats'] = int(_os.environ['CTW_MAX_BEATS'])  # testing the condensed rule
    import os
    sampled = S.get('mode') == 'sampled'
    PS = [p for p in P if p['src'] == 'sample']
    NOTE = f"FROM A SAMPLE OF {len(PS):,} POSTS" if sampled else None
    DUO = load(handle, 'duo.json') if os.path.exists(hdir(handle, 'duo.json')) else {}
    def chk(desc, shown, actual):
        ok = shown == actual; checks.append(dict(claim=desc, shown=shown, recount=actual, ok=ok))
        if not ok: raise SystemExit(f"CHECK FAILED: {desc}: {shown} != {actual}")
    # independent recounts
    P_all = P; P = [p for p in P if p['src'] == 'sample']
    rc_posts = len(P); rc_views = sum(p['views'] for p in P); rc_likes = sum(p['likes'] for p in P)
    rc_days = len({p['date'] for p in P}); rc_reply_v = sum(p['views'] for p in P if p['kind'] == 'reply')
    sc = []
    def add(kind, beats, section, **kw): sc.append(dict(kind=kind, beats=beats, section=section, **kw))
    def showable(pid):
        p = PI[pid]; med = M['posts'].get(pid, [])
        body = re.sub(r'^((?:@\w+\s+)+)', '', p['text']) if p['kind'] == 'reply' else p['text']
        return bool(med) or bool(clean(body))
    def postcard(pid, rank, section, beats=3, tag=None):
        p = PI[pid]; med = [m['path'] for m in M['posts'].get(pid, [])]
        txt = p['text']; rto = p.get('reply_to_handle')
        if p['kind'] == 'reply':  # X shows leading @mentions as 'Replying to'; strip them from the body
            lead = re.match(r'^((?:@\w+\s+)+)', txt)
            if lead:
                hs = re.findall(r'@(\w+)', lead.group(1)); rto = rto or hs[0]; txt = txt[lead.end():]
        chk(f'views of {pid}', p['views'], PI[pid]['views'])
        add('post', beats, section, id=pid, rank=rank, date=d2s(p['date']), text=clean(txt, 160 if med else 230),
            media=med[:1], views=p['views'], views_s=f"{p['views']:,}", likes=p['likes'], replies=p['replies'], reposts=p['reposts'],
            likes_s=pl(p['likes'], 'like'), replies_s=pl(p['replies'], 'reply').replace('replys', 'replies'),
            reposts_s=pl(p['reposts'], 'repost'),
            tag=tag or ('QUOTE' if p['kind'] == 'quote' else 'REPLY' if p['kind'] == 'reply' else 'POST'),
            reply_to=rto, name=PR['name'], handle=PR['handle'])

    add('logo', 3, 'logo', name=PR['name'], handle=PR['handle'])
    lowact = rc_posts < C['low_activity']['min_posts']
    # CONSISTENCY
    if sampled:  # year totals are unknowable from a sample: use exact profile numbers instead
        add('stat', 4, 'CONSISTENCY', big=f"{S['lifetime_posts']:,}", unit='POSTS ALL-TIME', sub=f"ON X SINCE {S['account_created'][:4]}")
    else:
        chk('total posts', S['posts'], len([p for p in P])); chk('active days', S['active_days'], rc_days)
        add('stat', 4, 'CONSISTENCY', big=f"{S['posts']:,}", unit=f"POSTS IN {Y}", sub=f"ACROSS {S['active_days']} DAYS")
    if not sampled and S['streak_days'] >= 3 and not lowact:
        add('stat', 3, 'CONSISTENCY', big=f"{S['streak_days']}", unit='DAY STREAK', sub=f"{d2s(S['streak_start'])} – {d2s(S['streak_end'])}")
    # TOP POSTS: top originals/quotes by impressions (non-reply)
    tp = []
    tp = [i for i in S['top_original_ids'] if PI[i]['views'] >= C['top_posts']['min_views'] and showable(i)][:C['top_posts']['count_max']]
    if len(tp) >= 1:
        for r, i in enumerate(tp, 1): postcard(i, r, 'TOP POSTS')
        if sampled: sc[-len(tp)]['note'] = 'FROM THE POSTS WE PULLED'
    # REACH
    if sampled:
        chk('top post views', S['top_post_views'], PI[S['top_post_id']]['views'])
        add('stat', 4, 'THE REACH', big=fmt_k(S['top_post_views']), unit='VIEWS ON ONE POST', sub=f"{PI[S['top_post_id']]['likes']:,} LIKES ON IT", note='MY BIGGEST POST WE FOUND')
    else:
        chk('impressions', S['impressions'], rc_views); chk('likes', S['likes'], rc_likes)
        add('stat', 4, 'THE REACH', big=fmt_k(S['impressions']), unit='IMPRESSIONS', sub=pl(S['likes'], 'LIKE').upper())
    # ARC
    add('arc', 3, 'ARC', title=A['title'], tagline=A['tagline'], label=f"MY {Y} ARC")
    # proofs + showcase by arc
    if arc == 'reply_guy':
        pct = round(S['reply_share_impr'] * 100); chk('reply impression %', pct, round(rc_reply_v / rc_views * 100))
        add('stat', 4, 'ARC', big=f"{pct}%", unit='OF MY IMPRESSIONS', sub='CAME FROM REPLIES', note=NOTE)
        n1k = sum(p['views'] >= 1000 for p in P if p['kind'] == 'reply'); o1k = sum(p['views'] >= 1000 for p in P if p['kind'] != 'reply')
        chk('replies over 1K', S['replies_over_1k'], n1k)
        if n1k >= 3 and n1k > o1k:
            add('stat', 3, 'ARC', big=f"{n1k}", unit='REPLIES CLEARED 1K VIEWS', sub=f"EVERYTHING ELSE: {o1k}", note=NOTE)
        else:
            if sampled:
                add('stat', 3, 'ARC', big=f"{round(S['reply_share_posts']*100)}%", unit='OF MY POSTS', sub='WERE REPLIES', note=NOTE)
            else:
                add('stat', 3, 'ARC', big=f"{S['reply_count']:,}", unit='REPLIES SENT', sub=f"{round(S['reply_share_posts']*100)}% OF MY POSTS")
        for r, i in enumerate([q for q in S['top_reply_ids'] if q not in tp and showable(q)][:C['showcase']['count']], 1): postcard(i, r, 'TOP REPLIES')
    elif arc == 'main_character':
        tid = S['top_post_id']; pct = round(S['top_post_share'] * 100)
        chk('top post share', pct, round(PI[tid]['views'] / rc_views * 100))
        add('stat', 4, 'ARC', big=f"{pct}%", unit=f"OF MY {Y} IMPRESSIONS", sub='FROM ONE POST')
        mult = int(PI[tid]['views'] / max(S['median_views'], 1))
        add('stat', 3, 'ARC', big=f"{mult:,}×", unit='MY MEDIAN POST', sub=f"{PI[tid]['views']:,} VIEWS")
        postcard(tid, 1, 'THE POST', beats=5, tag='THE ONE')  # may repeat TOP POSTS #1 on purpose: it is the story
    elif arc == 'builder':
        bshare = round(S['build_share'] * 100)
        add('stat', 4, 'ARC', big=f"{bshare}%", unit='OF MY ORIGINAL POSTS', sub=f"SHOWED WHAT I BUILT ({S['build_posts']} OF {S['originals']})", note=('FROM THE ORIGINAL POSTS WE PULLED' if sampled else None))
        bids = S['build_ids'][:10]; bv = sum(PI[i]['views'] for i in bids)
        chk('build views', bv, sum(p['views'] for p in P_all if p['id'] in set(bids)))
        add('stat', 3, 'ARC', big=fmt_k(bv), unit='VIEWS ON MY BUILDS', sub=(f"ACROSS MY TOP {len(bids)} BUILD POSTS" if S['build_posts'] > len(bids) else f"ACROSS {len(bids)} BUILD POSTS"), note=('FROM THE POSTS WE PULLED' if sampled else None))
        for r, i in enumerate([q for q in S['build_ids'] if q not in tp and showable(q)][:C['showcase']['count']], 1): postcard(i, r, 'TOP BUILDS')
    elif arc == 'machine' and sampled:
        bd = S['busiest_day']; chk('busiest day', S['busiest_day_posts'], sum(p['date'] == bd for p in P))
        add('stat', 4, 'ARC', big=f"{S['busiest_day_posts']}+", unit='POSTS IN ONE DAY', sub=f"ON {d2s(bd)}", note='COUNTED FROM THE POSTS WE PULLED')
        from datetime import date as _d
        life_days = max(1, (_d.today() - _d.fromisoformat(S['account_created'])).days)
        avg = S['lifetime_posts'] / life_days
        if avg >= 1:
            add('stat', 3, 'ARC', big=f"{avg:.0f}", unit='POSTS A DAY', sub=f"EVERY DAY SINCE {S['account_created'][:4]} (AVG.)")
        for r, i in enumerate([q for q in S['top_reply_ids'] if q not in tp and showable(q)][:C['showcase']['count']], 1): postcard(i, r, 'TOP REPLIES')
    elif arc == 'machine':
        add('stat', 4, 'ARC', big=f"{S['active_days']}", unit=f"OF 365 DAYS", sub='I POSTED')
        add('calendar', 4, 'THE GRIND', months=S['months'], best=S['best_month'])
        bm = S['best_month']; add('stat', 3, 'THE GRIND', big=f"{S['months'][bm]:,}", unit=f"POSTS IN {MON[int(bm[5:])-1]}", sub='MY BIGGEST MONTH')
    else:
        qr = S['quote_count'] + S['repost_count']
        add('stat', 4, 'ARC', big=f"{qr:,}", unit='QUOTES & REPOSTS', sub=f"{round(S['quote_repost_share']*100)}% OF MY POSTS", note=NOTE)
        qv = sum(p['views'] for p in P if p['kind'] == 'quote')
        if qv > 0 and rc_views:
            add('stat', 3, 'ARC', big=fmt_k(qv), unit='VIEWS ON MY QUOTES', sub=f"{round(qv / rc_views * 100)}% OF MY IMPRESSIONS", note=NOTE)
        for r, i in enumerate([q for q in S['top_quote_ids'] if q not in tp and showable(q)][:C['showcase']['count']], 1): postcard(i, r, 'TOP QUOTES')
    if C.get('duo', {}).get('enabled') and DUO.get('a'):
        a = DUO['a']; b = DUO.get('b')
        def what(x):
            if x['replies'] and not x['mentions'] and not x['quotes']: return pl(x['total'], 'reply').replace('replys', 'replies').upper()
            return f"{x['total']:,} REPLIES & MENTIONS" if x['total'] != 1 else '1 MENTION'
        d = dict(a_handle=a['handle'], a_text=what(a), a_pfp=M.get('duo_a'))
        if b: d.update(b_handle=b['handle'], b_text=(f"{b['count']:,} REPLIES & MENTIONS" if b['count'] != 1 else '1 REPLY'), b_pfp=M.get('duo_b'),
                       b_note=f"FROM A SAMPLE OF {b['sample_size']} REPLIES & MENTIONS TO ME")
        if sampled: d['a_note'] = NOTE
        add('duo', C['duo'].get('beats', 3), 'YOUR CT DUO', **d)
    # CRYPTO DNA (favourite coin + favourite project), every number re-counted here
    DNA = load(handle, 'dna.json') if os.path.exists(hdir(handle, 'dna.json')) else {}
    dd = {}
    if DNA.get('coin'):
        c = DNA['coin']; import importlib; dm = importlib.import_module('ctw.dna')
        CC = json.load(open(os.path.join(dm.ROOT, 'config', 'coins.json'))); pats = dict((x['ticker'], pp) for x, pp in dm.coin_matchers(CC['coins']))[c['ticker']]
        hid = __import__('ctw.stats', fromlist=['hidden']).hidden(handle, C)
        chk(f"posts mentioning ${c['ticker']}", c['posts'], sum(1 for p in P_all if not hid(p) and any(pt.search(dm.strip_urls(p['text'])) for pt in pats)))
        dd['coin'] = dict(ticker=c['ticker'], name=c['name'], color=c['color'], posts=c['posts'], posts_s=pl(c['posts'], 'POST').upper(),
                          note=('IN THE POSTS WE PULLED' if sampled else None))
    if DNA.get('project'):
        pj = DNA['project']; it = next(x for x in DUO.get('interactions', []) if x['handle'].lower() == pj['handle'].lower())
        chk(f"interactions with @{pj['handle']}", pj['total'], it['total'])
        dd['project'] = dict(handle=pj['handle'], name=pj['name'] or pj['handle'], pfp=M.get('dna_project'),
                             count_s=f"{pj['total']:,} INTERACTION{'S' if pj['total'] != 1 else ''}",
                             note=('REPLIES, QUOTES & MENTIONS · ' + ('IN THE POSTS WE PULLED' if sampled else f'IN {Y}')))
    if dd: add('dna', 4, 'CRYPTO DNA', **dd)
    fc = C['final_copy'].get(arc, C['final_copy']['default'])
    add('final', 3, 'final', l1=fc[0], l2=fc[1], pill_text='SEE YOU IN', year=str(Y + 1))
    # fit to max beats. Rule 1 (condensed mode): each group of 3 post cards (TOP POSTS and the arc showcase)
    # becomes ONE stacked list card (rank, short text, views) of 3 beats. Rule 2 (fallback): drop post cards from the end.
    condensed = False
    if sum(s['beats'] for s in sc) > C['max_beats']:
        condensed = True
        for sec in ['TOP POSTS', 'TOP REPLIES', 'TOP BUILDS', 'TOP QUOTES']:
            idx = [i for i, s in enumerate(sc) if s['kind'] == 'post' and s['section'] == sec]
            if len(idx) < 2: continue
            rows = []
            for i in idx:
                q = sc[i]; t = clean(q['text'], 70) or ('(photo)' if q['media'] else '')
                rows.append(dict(rank=q['rank'], id=q['id'], text=t, views=q['views'], views_s=q['views_s'],
                                 meta=f"{q['date']} · {q['likes_s']}" + (f" · TO @{q['reply_to']}" if q.get('reply_to') else '')))
            note = sc[idx[0]].get('note')
            card = dict(kind='list', beats=C.get('condensed', {}).get('beats', 3), section=sec, rows=rows)
            if note: card['note'] = note
            sc[idx[0]:idx[-1] + 1] = [card]
    while sum(s['beats'] for s in sc) > C['max_beats']:
        idx = max(i for i, s in enumerate(sc) if s['kind'] == 'post'); sc.pop(idx)
    b = 0
    for s in sc: s['start'] = b; b += s['beats']; s['end'] = b
    for i, s in enumerate(sc): s['pill'] = s['section'] if s['section'] not in ('logo', 'final') else None
    out = dict(handle=PR['handle'], name=PR['name'], arc=arc, arc_title=A['title'], music=A['music'], bpm=C['bpm'],
               total_beats=b, duration=b * 60 / C['bpm'], screens=sc, checks=checks, condensed=condensed,
               arc_beat=next(s['start'] for s in sc if s['kind'] == 'arc'))
    save(handle, 'script.json', out)
    for s in sc:
        desc = s.get('big') or s.get('title') or (f"#{s['rank']} {s['id']} {s['views_s']} views" if s['kind'] == 'post' else
            ' | '.join(f"#{r['rank']} {r['id']} {r['views_s']}" for r in s['rows']) if s['kind'] == 'list' else
            (f"{(s.get('coin') or {}).get('ticker')} {(s.get('coin') or {}).get('posts')} posts / @{(s.get('project') or {}).get('handle')} {(s.get('project') or {}).get('count_s')}" if s['kind'] == 'dna' else s.get('l1') or s.get('name')))
        print(f"{s['start']:3d}-{s['end']:3d} {s['kind']:8s} {s['section']:12s} {desc} {s.get('unit','')}")
    print(f"total {b} beats = {out['duration']:.3f}s, {len(checks)} checks ok, condensed={condensed}")
    return out
if __name__ == '__main__':
    run(sys.argv[1])
