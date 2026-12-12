"""Stage 3: arc decision tree. First match wins. Thresholds live in config/thresholds.json."""
import json, sys
from .common import cfg, load, save

ARCS = {
    'main_character': ('THE MAIN CHARACTER', 'ONE POST CARRIED THE YEAR'),
    'reply_guy': ('THE REPLY GUY', 'THE REPLIES DID THE HEAVY LIFTING'),
    'builder': ('THE BUILDER', 'SHOWED THE WORK, ALL YEAR'),
    'machine': ('THE MACHINE', 'SHOWED UP. EVERY. DAY.'),
    'signal_booster': ('THE SIGNAL BOOSTER', 'AMPLIFIED THE BEST OF CT'),
}

def decide(S, C):
    R = C['arc_rules']; rules = []
    v = S['top_post_share']; t = R['main_character']['top_post_share_min']
    tag = '[sampled] ' if S.get('mode') == 'sampled' else ''
    rules.append(dict(arc='main_character', value=round(v, 4), threshold=t, rule=f"{tag}top post share {v:.1%} >= {t:.0%}" + (f" (top {S['top_post_views']:,} views vs est. year {S['est_year_impressions']:,})" if S.get('est_year_impressions') else ''), match=v >= t))
    v = S['reply_share_impr']; t = R['reply_guy']['reply_impression_share_min']
    pc, pt, it2 = S['reply_share_posts'], R['reply_guy'].get('alt_reply_post_share_min', 0.75), R['reply_guy'].get('alt_reply_impression_share_min', 0.45)
    m1 = v >= t; m2 = pc >= pt and v >= it2
    rules.append(dict(arc='reply_guy', value=[round(v, 4), round(pc, 4)], threshold=[t, pt, it2],
        rule=f"{tag}reply impression share {v:.1%} >= {t:.0%}  OR  (replies {pc:.1%} of posts >= {pt:.0%} AND {v:.1%} of impressions >= {it2:.0%})", match=m1 or m2))
    v = S['build_share']; t = R['builder']['build_post_share_of_originals_min']; mn = R['builder']['min_build_posts']
    rules.append(dict(arc='builder', value=round(v, 4), threshold=t, rule=f"build posts {S['build_posts']}/{S['originals']} originals = {v:.1%} >= {t:.0%} (and >= {mn} posts)", match=v >= t and S['build_posts'] >= mn))
    a, b = R['machine']['streak_days_min'], R['machine']['active_days_min']
    if S.get('mode') == 'sampled':  # streak / active days are unknowable from a sample: use the posting-rate proxy
        r = S.get('posts_per_day_est') or 0; t = R['machine'].get('sampled_posts_per_day_min', 3); m = R['machine'].get('sampled_months_min', 5)
        rules.append(dict(arc='machine', value=[round(r, 1), S['sample_months']], threshold=[t, m], rule=f"[sampled] est. {r:.1f} posts/day >= {t} AND active in {S['sample_months']} sampled months >= {m}", match=r >= t and S['sample_months'] >= m))
    else:
        rules.append(dict(arc='machine', value=[S['streak_days'], S['active_days']], threshold=[a, b], rule=f"streak {S['streak_days']} >= {a} OR active days {S['active_days']} >= {b}", match=S['streak_days'] >= a or S['active_days'] >= b))
    rules.append(dict(arc='signal_booster', value=None, threshold=None, rule='fallback', match=True))
    arc = next(r['arc'] for r in rules if r['match'])
    return arc, rules

def run(handle):
    C = cfg(); S = load(handle, 'stats.json')
    arc, rules = decide(S, C)
    out = dict(arc=arc, title=ARCS[arc][0], tagline=ARCS[arc][1], rules=rules, music=C['music'][arc])
    save(handle, 'arc.json', out)
    for r in rules: print(('-> ' if r['arc'] == arc else '   ') + f"{r['arc']:15s} {'MATCH' if r['match'] else 'no   '}  {r['rule']}")
    print('ARC:', out['title'], '| music:', out['music'])
    return out

if __name__ == '__main__':
    run(sys.argv[1])
