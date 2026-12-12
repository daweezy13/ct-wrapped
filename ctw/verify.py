"""Stage 8b: verify the final MP4 (duration, streams, LUFS/TP) and write data/<h>/report.json."""
import json, subprocess, sys, os
from .common import load, hdir, ROOT
from .music import measure
def run(handle, tag=''):
    sc = load(handle, 'script.json'); A = load(handle, 'arc.json')
    mp4 = os.path.join(ROOT, 'renders', f'{handle}_ct_wrapped{tag}.mp4')
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', mp4], capture_output=True, text=True).stdout)
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video'); a = next(s for s in pr['streams'] if s['codec_type'] == 'audio')
    I, tp = measure(mp4)
    rep = dict(file=mp4, duration=float(pr['format']['duration']), size=int(pr['format']['size']),
               video=f"{v['codec_name']} {v['width']}x{v['height']} {v['pix_fmt']} {v.get('color_space')} {v['r_frame_rate']} frames={v.get('nb_frames')}",
               audio=f"{a['codec_name']} {a['sample_rate']}Hz {a.get('bit_rate')}bps", lufs=I, true_peak=tp,
               arc=A['arc'], music=sc['music'], checks_ok=all(c['ok'] for c in sc['checks']), n_checks=len(sc['checks']))
    ok = rep['duration'] < 35 and I > -17 and I < -15 and tp <= -2.0 and v['width'] == 1080 and v['height'] == 1920
    rep['pass'] = ok
    json.dump(rep, open(hdir(handle, f'report{tag}.json'), 'w'), indent=1); print(json.dumps(rep, indent=1))
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '')
