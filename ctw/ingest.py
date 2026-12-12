"""Stage 1b: normalize raw X API pages (saved by the agent from get_users_posts /
search_posts_all / get_posts_by_ids) into posts.json + profile.json. Generic for any handle."""
import json, glob, os, re, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .common import cfg, hdir, save

def kind_of(t):
    refs = {r.get('type') for r in (t.get('referenced_tweets') or t.get('referenced_posts') or [])}
    if 'retweeted' in refs or 'reposted' in refs: return 'repost'
    if 'replied_to' in refs or t.get('in_reply_to_user_id'): return 'reply'
    if 'quoted' in refs: return 'quote'
    return 'original'

def run(handle):
    C = cfg(); tz = ZoneInfo(C['timezone']); year = C['year']
    posts = {}; media = {}; users = {}; src = {}; windows = []
    files = sorted(glob.glob(hdir(handle, 'pages', '*.json')))
    for f in files:
        try: d = json.load(open(f))
        except Exception: continue
        # page naming convention: NNN < 200 = timeline / time-window pages (activity sample);
        # 2NN = highlight searches (e.g. originals only) -> used for top lists, NOT for ratio stats; zz_* = enrich
        base = os.path.basename(f); hl = base[:1] == '2' and base[:3].isdigit() and int(base[:3]) >= 200
        dd = d.get('data') or []
        if isinstance(dd, dict): dd = [dd]
        if not base.startswith('zz') and not hl and len(dd) >= 10:
            ts = sorted(t['created_at'] for t in dd)
            windows.append(dict(page=base, n=len(dd), start=ts[0], end=ts[-1]))
        for t in dd:
            if base.startswith('zz'): continue
            src[t['id']] = 'sample' if (not hl or src.get(t['id']) == 'sample') else 'highlight'
        inc = d.get('includes') or {}
        for m in inc.get('media', []) or []: media[m['media_key']] = m
        for u in inc.get('users', []) or []: users[u['id']] = u
        data = d.get('data') or []
        if isinstance(data, dict): data = [data]
        for t in data: posts[t['id']] = {**posts.get(t['id'], {}), **t}
    prof = json.load(open(hdir(handle, 'profile_raw.json')))['data']
    uid = prof['id']
    out = []
    for t in posts.values():
        if t.get('author_id') and t['author_id'] != uid: continue
        dt = datetime.strptime(t['created_at'][:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc).astimezone(tz)
        if dt.year != year: continue
        pm = t.get('public_metrics', {})
        text = (t.get('note_tweet') or {}).get('text') or t.get('text', '')
        k = kind_of(t)
        mkeys = (t.get('attachments') or {}).get('media_keys', [])
        out.append(dict(
            id=t['id'], created_at=t['created_at'], date=dt.strftime('%Y-%m-%d'),
            text=text, kind=k,
            at_start=bool(re.match(r'^\s*@\w', text)) and k == 'original',
            reply_to=t.get('in_reply_to_user_id'),
            reply_to_handle=(users.get(t.get('in_reply_to_user_id')) or {}).get('username'),
            refs=t.get('referenced_tweets') or [],
            views=pm.get('impression_count', 0) or 0, likes=pm.get('like_count', 0) or 0,
            replies=pm.get('reply_count', 0) or 0, reposts=pm.get('retweet_count', pm.get('repost_count', 0)) or 0,
            quotes=pm.get('quote_count', 0) or 0, bookmarks=pm.get('bookmark_count', 0) or 0,
            media_keys=mkeys, src=src.get(t['id'], 'sample'),
            media=[{k2: media[mk].get(k2) for k2 in ('type', 'url', 'preview_image_url', 'width', 'height', 'variants')} for mk in mkeys if mk in media],
            has_link=bool(re.search(r'https?://t\.co/\w+', text)) and not mkeys,
        ))
    out.sort(key=lambda p: p['created_at'])
    save(handle, 'posts.json', out)
    pfp = (prof.get('profile_image_url') or '').replace('_normal.', '_400x400.')
    profile = dict(id=uid, handle=prof['username'], name=prof.get('name') or prof['username'],
                   pfp_url=pfp, banner_url=(prof.get('profile_banner_url') or '') + ('/1500x500' if prof.get('profile_banner_url') else ''),
                   followers=prof.get('public_metrics', {}).get('followers_count'))
    save(handle, 'profile.json', profile)
    # coverage: full year unless the agent marked the pull as sampled, or the data starts late in the year
    fetch = {}
    if os.path.exists(hdir(handle, 'fetch.json')): fetch = json.load(open(hdir(handle, 'fetch.json')))
    first = min((p['date'] for p in out), default=None)
    created = prof.get('created_at', '')[:10]
    late = first and first > f'{year}-01-15' and created < f'{year}-01-01'
    mode = fetch.get('mode') or ('sampled' if late or any(p['src'] == 'highlight' for p in out) else 'full')
    save(handle, 'coverage.json', dict(mode=mode, first=first, last=max((p['date'] for p in out), default=None),
         windows=windows, n_sample=sum(p['src'] == 'sample' for p in out), n_highlight=sum(p['src'] == 'highlight' for p in out),
         lifetime_posts=prof.get('public_metrics', {}).get('tweet_count'), account_created=created, notes=fetch.get('notes', '')))
    print(f"ingest [{mode}]: {len(files)} pages, {len(posts)} unique posts, {len(out)} in {year}, media objects {len(media)}")
    return out, profile

if __name__ == '__main__':
    run(sys.argv[1])
