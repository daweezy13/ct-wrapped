"""CRYPTO DNA: (1) favourite coin = most-mentioned coin from config/coins.json (one count per post);
(2) favourite project = the project account (not a person, not the user) the user interacted with most
(replies + quotes + @mentions, one per post per account, from duo.json 'interactions'), classified from
public profiles saved in data/<h>/accounts/*.json (get_users_by_usernames, user.fields description,
verified_type, url, entities, profile_image_url, name; expansions affiliation). Every decision is logged."""
import json, glob, os, re, sys
from collections import Counter
from .common import cfg, load, save, hdir
from .stats import hidden

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def coin_matchers(coins):
    out = []
    for c in coins:
        pats = [re.compile(r'(?<![\w$])\$' + re.escape(c['ticker']) + r'(?![\w])', re.I)]
        for a in c.get('aliases', []):
            pats.append(re.compile(r'(?<![@\w/.#-])' + re.escape(a).replace(r'\ ', r'\s+') + r'(?![\w])', re.I))
        if c.get('bare_upper'):
            pats.append(re.compile(r'(?<![@\w/.#$-])' + re.escape(c['ticker']) + r'(?![\w])'))  # case-sensitive ALL CAPS only
        out.append((c, pats))
    return out

def strip_urls(t): return re.sub(r'https?://\S+', ' ', t)

PROJ_BIO = r'\b(protocol|network|blockchain|layer ?[123]|labs?|dao|exchange|dex|stablecoins?|marketplace|platform|super-?app|app for|built on|powered by|backed by|official|we are|we\'re|our|collection|perpetuals?|markets?|onchain finance|infra(structure)?|ecosystem|wallet|bridge|l2|mainnet|testnet|token|airdrop|trade|trading)\b'
PERSON_BIO = r'(\b(dad|husband|father|mom|mother|wife|he/him|she/her|they/them|founder|co-?founder|ceo|cto|engineer|artist|creator|collector|curator|teacher|ambassador|intern|views are my own|my own|degen|photographer|investor|advisor|enthusiast|imagineer|wordsmith|nerd|gamer|lover|girl|guy|bd|growth|lead|prev|ex\.?)\b|\bi\b|\bi\'m\b|\bmy\b| at @|\bbuilding @)'
NAME_PAT = r'(\.xyz|xyz$|_xyz|\blabs?\b|protocol|finance|\bdao\b|network|\bai$|\.ai|dotai|\bapp$|app$|_io$|_so$|\bfi$|\.fun|\.social)'

def classify(u):
    why = []; s = 0
    vt = u.get('verified_type') or 'none'; aff = u.get('affiliation') or {}
    bio = (u.get('description') or '').lower(); nm = (u.get('name') or ''); hn = u['username']
    if vt in ('business', 'government'): s += 3; why.append(f'verified_type={vt} (+3)')
    if aff:
        if (aff.get('description') or '').lower() == 'automated': s += 1; why.append('automated-account label (+1)')
        elif vt not in ('business', 'government'): s -= 2; why.append(f"affiliation badge '{aff.get('description')}' on a {vt} account = someone who works there (-2)")
    pb = sorted(set(m.group(0) for m in re.finditer(PROJ_BIO, bio)))
    if pb: s += min(2, len(pb)); why.append(f"project words in bio {pb} (+{min(2, len(pb))})")
    pe = sorted(set(m.group(0).strip() for m in re.finditer(PERSON_BIO, bio)))
    if pe: s -= 2; why.append(f"person words in bio {pe} (-2)")
    if re.search(NAME_PAT, hn.lower()) or re.search(NAME_PAT, nm.lower()): s += 1; why.append('project-style name/handle (+1)')
    if re.search(r'\.eth\b', nm.lower()): s -= 1; why.append('.eth personal name (-1)')
    is_proj = s >= 2
    return is_proj, s, why

def run(handle):
    C = cfg(); CC = json.load(open(os.path.join(ROOT, 'config', 'coins.json')))
    P = load(handle, 'posts.json'); PR = load(handle, 'profile.json'); COV = load(handle, 'coverage.json')
    hid = hidden(handle, C); sampled = COV.get('mode') == 'sampled'
    out = dict(mode=COV.get('mode'))
    # ---- coin
    M = coin_matchers(CC['coins']); cnt = Counter(); ex = {}
    posts = [p for p in P if not hid(p)]
    for p in posts:
        t = strip_urls(p['text'])
        for c, pats in M:
            if any(pt.search(t) for pt in pats):
                cnt[c['ticker']] += 1; ex.setdefault(c['ticker'], []).append(p['id'])
    total = sum(cnt.values())
    out['coin_counts'] = cnt.most_common(10); out['coin_posts_scanned'] = len(posts)
    top2 = cnt.most_common(2)
    if cnt and total >= CC.get('min_mentions', 3) and len(top2) == 2 and top2[0][1] == top2[1][1]:
        out['coin_hidden_reason'] = f'tie at the top {top2} - no clear favourite'
    elif cnt and total >= CC.get('min_mentions', 3):
        tk, n = cnt.most_common(1)[0]; c = next(x for x in CC['coins'] if x['ticker'] == tk)
        out['coin'] = dict(ticker=tk, name=c['name'], color=c['color'], posts=n, example_ids=ex[tk][:5],
                           runner_up=cnt.most_common(3)[1:])
    else:
        out['coin_hidden_reason'] = f'only {total} coin mentions (< {CC.get("min_mentions", 3)})'
    # ---- project
    D = load(handle, 'duo.json') if os.path.exists(hdir(handle, 'duo.json')) else {}
    inter = D.get('interactions', [])[:15]
    prof = {}
    for f in sorted(glob.glob(hdir(handle, 'accounts', '*.json'))):
        d = json.load(open(f))
        for u in d.get('data') or []: prof[u['username'].lower()] = u
    log = []; projects = []
    for it in inter:
        h = it['handle']; u = prof.get(h.lower())
        if h.lower() == PR['handle'].lower(): continue
        if not u: log.append(dict(handle=h, total=it['total'], project=None, why=['no profile fetched'])); continue
        isp, s, why = classify(u)
        log.append(dict(handle=u['username'], name=u.get('name'), total=it['total'], score=s, project=isp, why=why))
        if isp: projects.append((u, it))
    out['project_log'] = log
    duo_a = (D.get('a') or {}).get('handle', '').lower()
    pick = None
    for u, it in projects:
        if u['username'].lower() == duo_a and any(o['username'].lower() != duo_a and i['total'] >= 3 for o, i in projects):
            out['project_skip'] = f"@{u['username']} is already the CT DUO pick; using the next project with >= 3 interactions"; continue
        if it['total'] >= 3: pick = (u, it); break
    if pick:
        u, it = pick
        out['project'] = dict(handle=u['username'], name=u.get('name'), total=it['total'], replies=it['replies'], quotes=it['quotes'],
                              mentions=it['mentions'], pfp=(u.get('profile_image_url') or '').replace('_normal.', '_400x400.') or None)
    else:
        out['project_hidden_reason'] = 'no project account with >= 3 interactions'
    out['sampled'] = sampled; out['n_own'] = D.get('n_own')
    save(handle, 'dna.json', out)
    print(f"DNA {handle}: coin={out.get('coin', {}).get('ticker')} {out.get('coin', {}).get('posts')} posts {out['coin_counts'][:5]} | project="
          f"{out.get('project', {}).get('handle')} {out.get('project', {}).get('total')}")
    return out
if __name__ == '__main__':
    run(sys.argv[1])
