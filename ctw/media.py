"""Stage 1d: download PFP, banner and the stills for posts that may appear on screen (public pbs CDN)."""
import json, os, sys, subprocess
from .common import load, hdir
def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return True
    r = subprocess.run(['curl', '-sfL', '--max-time', '30', '-o', path, url])
    ok = r.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0
    if not ok and os.path.exists(path): os.remove(path)
    return ok
def run(handle):
    pr = load(handle, 'profile.json'); S = load(handle, 'stats.json')
    P = {p['id']: p for p in load(handle, 'posts.json')}
    md = hdir(handle, 'media'); os.makedirs(md, exist_ok=True)
    res = {'pfp': None, 'banner': None, 'posts': {}}
    if pr['pfp_url']:
        for u in (pr['pfp_url'].replace('_400x400.', '.'), pr['pfp_url']):
            if get(u, os.path.join(md, 'pfp.jpg')): res['pfp'] = 'media/pfp.jpg'; break
    if pr['banner_url'] and get(pr['banner_url'], os.path.join(md, 'banner.jpg')): res['banner'] = 'media/banner.jpg'
    ids = []
    for k in ('top_original_ids', 'build_ids', 'top_quote_ids', 'top_reply_ids'):
        ids += [i for i in S[k][:6] if i not in ids]
    for i in ids:
        out = []
        for n, m in enumerate(P[i]['media'], 1):
            if m.get('type') in ('video', 'animated_gif') and m.get('variants'):
                # previews are often a loading-spinner frame: grab a real frame ~40% into the video instead
                f = os.path.join(md, f'{i}_{n}_frame.jpg')
                if not os.path.exists(f):
                    mp4s = sorted([v for v in m['variants'] if v.get('content_type') == 'video/mp4'], key=lambda v: v.get('bit_rate') or 0)
                    if mp4s:
                        tmp = os.path.join(md, f'{i}_{n}.mp4')
                        if get(mp4s[min(1, len(mp4s) - 1)]['url'], tmp):
                            dur = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', tmp], capture_output=True, text=True).stdout.strip()
                            t = max(0.0, float(dur or 0) * 0.4)
                            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', tmp, '-frames:v', '1', '-q:v', '3', f])
                            os.remove(tmp)
                if os.path.exists(f) and os.path.getsize(f) > 0:
                    out.append(dict(path=f'media/{i}_{n}_frame.jpg', type=m.get('type'), source='video_frame')); continue
            u = m.get('url') or m.get('preview_image_url')
            if not u: continue
            if 'pbs.twimg.com/media/' in u and '?' not in u: u = u + '?name=large'
            ext = '.png' if '.png' in u else '.jpg'
            f = os.path.join(md, f'{i}_{n}{ext}')
            if get(u, f): out.append(dict(path=f'media/{i}_{n}{ext}', type=m.get('type')))
        res['posts'][i] = out
    if os.path.exists(hdir(handle, 'duo.json')):
        duo = json.load(open(hdir(handle, 'duo.json')))
        for k in ('a', 'b'):
            if k in duo and duo[k].get('pfp') and get(duo[k]['pfp'], os.path.join(md, f'duo_{k}.jpg')): res[f'duo_{k}'] = f'media/duo_{k}.jpg'
    if os.path.exists(hdir(handle, 'dna.json')):
        pj = json.load(open(hdir(handle, 'dna.json'))).get('project') or {}
        if pj.get('pfp'):
            fn = f"dna_{pj['handle'].lower()}.jpg"
            if get(pj['pfp'], os.path.join(md, fn)): res['dna_project'] = f'media/{fn}'
    json.dump(res, open(hdir(handle, 'media.json'), 'w'), indent=1)
    print('media:', res['pfp'], res['banner'], {k: len(v) for k, v in res['posts'].items() if v})
if __name__ == '__main__':
    run(sys.argv[1])
