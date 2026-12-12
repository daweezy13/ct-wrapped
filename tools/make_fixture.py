"""Synthetic FIXTURE accounts for exercising every arc end to end. Fake handles, placeholder art,
clearly labelled 'FIXTURE' — never real people. usage: python3 tools/make_fixture.py <maincharacter|builder|machine|signalbooster>"""
import json, os, sys, random
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont
kind = sys.argv[1]; H = f'_fixture_{kind}'; D = f'data/{H}'
rnd = random.Random(42 + len(kind))
os.makedirs(f'{D}/pages', exist_ok=True); os.makedirs(f'{D}/media', exist_ok=True); os.makedirs(f'{D}/inbound', exist_ok=True)
FONT = '/usr/share/fonts/truetype/sand-box/google/Anton/Anton-Regular.ttf'
def card(path, w, h, title, col):
    im = Image.new('RGB', (w, h), col); d = ImageDraw.Draw(im)
    for x in range(0, w, 40): d.line([(x, 0), (x, h)], fill=tuple(min(255, c + 18) for c in col))
    f = ImageFont.truetype(FONT, int(h * 0.12)); d.text((w // 2, h // 2), title, font=f, fill='white', anchor='mm')
    d.text((w // 2, int(h * 0.68)), 'FIXTURE · PLACEHOLDER', font=ImageFont.truetype(FONT, int(h * 0.05)), fill=(230, 230, 230), anchor='mm')
    im.save(path, quality=90)
COL = {'maincharacter': (200, 60, 70), 'builder': (40, 140, 110), 'machine': (60, 90, 200), 'signalbooster': (220, 140, 30)}[kind]
im = Image.new('RGB', (400, 400), COL); d = ImageDraw.Draw(im)
d.ellipse([90, 90, 310, 310], fill=(250, 245, 230)); d.text((200, 205), 'FX', font=ImageFont.truetype(FONT, 110), fill=COL, anchor='mm')
im.save(f'{D}/media/pfp.jpg', quality=92)
uid = '9000000000000000' + str(len(kind))
names = {'maincharacter': 'FIXTURE Main Character', 'builder': 'FIXTURE Builder 🛠️', 'machine': 'FIXTURE Machine', 'signalbooster': 'FIXTURE Signal Booster'}
json.dump({'data': {'id': uid, 'username': H, 'name': names[kind], 'created_at': '2022-03-01T00:00:00.000Z',
                    'profile_image_url': f'https://example.invalid/{H}_normal.jpg', 'profile_banner_url': '',
                    'public_metrics': {'followers_count': 4200, 'tweet_count': 9000}}}, open(f'{D}/profile_raw.json', 'w'))
json.dump({'mode': 'full', 'notes': 'synthetic fixture'}, open(f'{D}/fetch.json', 'w'))
friends = [('7000001', 'fixture_friend_a'), ('7000002', 'fixture_friend_b'), ('7000003', 'fixture_friend_c')]
posts = []; media = []; pid = 2005000000000000000
t0 = datetime(2026, 1, 2, 17, tzinfo=timezone.utc)
mix = {'maincharacter': (0.45, 0.10, 0.05), 'builder': (0.25, 0.10, 0.02), 'machine': (0.40, 0.10, 0.05), 'signalbooster': (0.20, 0.45, 0.15)}[kind]
n_days = 340; per_day = {'machine': 5, 'maincharacter': 1.2, 'builder': 1.0, 'signalbooster': 1.5}[kind]
BUILD = ['Shipped v{v} of my onchain dashboard today, live now', 'Launched a tiny agent tool: demo below', 'Built a Polymarket odds tracker this weekend, beta is live',
         'New release of my terminal app, demo inside', 'Prototype of a wallet game is live, try the beta']
TALK = ['gm builders, what are we shipping this week?', 'the market is quiet but builders keep building', 'hot take: most dashboards are too busy',
        'reading threads all morning, CT is cooking', 'weekend plans: touch grass, then ship']
for day in range(n_days):
    if kind != 'machine' and rnd.random() < (0.45 if kind == 'signalbooster' else 0.25): continue
    k = max(1, int(rnd.gauss(per_day, per_day * 0.4)))
    for j in range(k):
        pid += rnd.randint(10**9, 10**10); ts = t0 + timedelta(days=day, minutes=rnd.randint(0, 900))
        r = rnd.random(); refs = []; extra = {}
        if r < mix[0]:
            f = rnd.choice(friends); text = f'@{f[1]} ' + rnd.choice(['agreed, this is the way', 'love this', 'shipping soon?', 'ha, true']); refs = [{'type': 'replied_to', 'id': str(pid - 5)}]; extra['in_reply_to_user_id'] = f[0]
        elif r < mix[0] + mix[1]:
            text = rnd.choice(['this is a must read', 'signal right here', 'great thread on agents']) ; refs = [{'type': 'quoted', 'id': str(pid - 7)}]
        elif r < mix[0] + mix[1] + mix[2]:
            text = 'RT'; refs = [{'type': 'retweeted', 'id': str(pid - 9)}]
        else:
            is_build = kind == 'builder' and rnd.random() < 0.6
            text = rnd.choice(BUILD).format(v=rnd.randint(1, 9)) if is_build else rnd.choice(TALK)
            if is_build:
                mk = f'3_{pid}'; extra['attachments'] = {'media_keys': [mk]}
                media.append({'media_key': mk, 'type': 'photo', 'url': f'https://example.invalid/{pid}.jpg'})
                card(f'{D}/media/{pid}_1.jpg', 1200, 675, 'DEMO SCREENSHOT', COL)
        base = {'reply': 40, 'orig': 300}['reply' if refs and refs[0]['type'] == 'replied_to' else 'orig']
        v = int(rnd.lognormvariate(5.2 if kind != 'signalbooster' else 5.0, 0.9)) + (base if text != 'RT' else 0)
        if kind == 'builder' and 'attachments' in extra: v = int(v * 2.2)
        posts.append(dict(id=str(pid), created_at=ts.strftime('%Y-%m-%dT%H:%M:%S.000Z'), text=text, referenced_tweets=refs,
                          public_metrics=dict(impression_count=v, like_count=max(0, v // 60), reply_count=rnd.randint(0, 3), retweet_count=rnd.randint(0, 2), quote_count=0, bookmark_count=0), **extra))
if kind == 'maincharacter':  # the one post: >25% of the year's impressions
    tot = sum(p['public_metrics']['impression_count'] for p in posts)
    big = rnd.choice([p for p in posts if not p['referenced_tweets'] and p['created_at'] > '2026-05'])
    big['text'] = 'I asked an AI agent to run my portfolio for a week. Here is everything that happened (fixture post)'
    big['public_metrics'].update(impression_count=int(tot * 0.6), like_count=4200, reply_count=310, retweet_count=520)
for i in range(0, len(posts), 100):
    json.dump({'data': posts[i:i + 100][::-1], 'includes': {'media': media, 'users': [{'id': a, 'username': b} for a, b in friends]}},
              open(f'{D}/pages/{i // 100 + 1:03d}.json', 'w'))
if kind in ('builder', 'machine'):  # inbound sample for the duo screen (fake users, no PFP -> letter fallback)
    ib = [{'id': str(8000 + i), 'author_id': friends[i % 2 if i < 14 else 2][0], 'text': f'@{H} nice', 'created_at': '2026-11-01T00:00:00.000Z'} for i in range(20)]
    json.dump({'data': ib, 'includes': {'users': [{'id': a, 'username': b} for a, b in friends]}}, open(f'{D}/inbound/001.json', 'w'))
print(H, len(posts), 'posts')
