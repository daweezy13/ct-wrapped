"""Stage 7: per-arc music, synthesized in numpy (no samples, no SFX). 90 BPM grid (from config).
Bars are aligned so the ARC reveal lands on a bar downbeat. Styles:
  rnb (reply_guy)        v6 smooth R&B: Db major Rhodes, sine bass, soft kick/rim
  cinematic (main_char)  C minor pads + soft keys arps, sub bass, slow trap-lite hats
  lofi (builder)         F major dusty keys, swung boom-bap-lite drums, vinyl crackle
  neosoul (machine)      Eb warm Rhodes stabs, walking bass, steady kick/rim, 16th hats
  funk (signal_booster)  A minor light funky plucked bass + clean plucks, clap 2&4
Then mastered: FFT lowpass + 4x-oversampled true-peak limiter, loudness loop to about -16 LUFS / -3 dBTP."""
import numpy as np, wave, json, sys, subprocess, re, os
from .common import cfg, load, hdir, ROOT
SR = 48000

def synth(style, NB, bpm, arc_beat, out_path, seed=5):
    B = 60 / bpm; N = int(round(NB * B * SR)); rng = np.random.default_rng(seed)
    bus = {k: np.zeros((2, N)) for k in ['keys', 'pad', 'bass', 'drums', 'fx']}
    def tt(d): return np.arange(int(d * SR)) / SR
    def add(b, sig, t, g=1.0, pan=0.0):
        i = int(round(t * SR))
        if i >= N or i < 0: return
        s = sig[:N - i] * g
        bus[b][0, i:i + len(s)] += s * np.sqrt(0.5 * (1 - pan)); bus[b][1, i:i + len(s)] += s * np.sqrt(0.5 * (1 + pan))
    def filt(x, lo=None, hi=None, order=2):
        X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); H = np.ones_like(f)
        if hi: H = H / np.sqrt(1 + (f / hi) ** (2 * order))
        if lo: H = H / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
        return np.fft.irfft(X * H, len(x))
    F = lambda n: 440 * 2 ** ((n - 69) / 12)
    def rhodes(freqs, d, g=1.0, hi=2600, dec=1.5, idx0=0.9):
        t = tt(d); s = np.zeros(len(t))
        for i, f in enumerate(freqs):
            idx = idx0 * np.exp(-t / 0.35) + 0.15
            s += (np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t)) + 0.12 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.3)) * (1 - 0.05 * i)
        e = np.minimum(1, t / 0.012) * np.exp(-t / dec); r = min(len(t), int(0.12 * SR)); e[-r:] *= np.linspace(1, 0, r)
        return filt(s * e * (1 + 0.10 * np.sin(2 * np.pi * 4.2 * t)) / len(freqs) * g, hi=hi)
    def pluck(f, d=0.35, g=1.0, hi=3500):
        t = tt(d); s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.05) + 0.15 * np.sin(6 * np.pi * f * t) * np.exp(-t / 0.03)
        e = np.minimum(1, t / 0.003) * np.exp(-t / 0.12); r = int(0.02 * SR); e[-r:] *= np.linspace(1, 0, r)
        return filt(s * e * g, hi=hi)
    def padv(freqs, d, hi=1100, g=0.25):
        t = tt(d); s = np.zeros(len(t))
        for f in freqs:
            for det in (-0.2, 0.2): s += np.sin(2 * np.pi * f * (1 + det / 100) * t) + 0.3 * np.sin(4 * np.pi * f * (1 + det / 100) * t)
        e = np.minimum(1, t / 0.9) * np.minimum(1, np.maximum(d - t, 0) / 0.9)
        return filt(s * e / len(freqs) * g, hi=hi)
    def bass(f0, d, f_from=None, dec=0.85, h2=0.28, hi=None):
        t = tt(d); f = np.full(len(t), f0)
        if f_from: f = f0 + (f_from - f0) * np.exp(-t / 0.06)
        ph = 2 * np.pi * np.cumsum(f) / SR
        s = np.sin(ph) + h2 * np.sin(2 * ph + 0.3) + 0.10 * np.sin(3 * ph)
        e = np.minimum(1, t / 0.012) * np.exp(-t / (d * dec)); r = min(len(t), int(0.06 * SR)); e[-r:] *= np.linspace(1, 0, r)
        s = s * e * 0.9
        return filt(s, hi=hi) if hi else s
    def kick(lp=160):
        t = tt(0.45); f = 44 + 34 * np.exp(-t / 0.05)
        return filt(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.14) * np.minimum(1, t / 0.004), hi=lp) * 0.9
    def snap(hi=5500, body=520):
        t = tt(0.25); n = filt(rng.standard_normal(len(t)), lo=1200, hi=4200) * np.exp(-t / 0.05)
        wood = np.sin(2 * np.pi * body * t) * np.exp(-t / 0.025) * 0.5 + np.sin(2 * np.pi * body * 0.6 * t) * np.exp(-t / 0.04) * 0.3
        return filt((n * 0.9 + wood) * np.minimum(1, t / 0.002), hi=hi) * 0.6
    def snare_soft():
        t = tt(0.3); n = filt(rng.standard_normal(len(t)), lo=600, hi=3500) * np.exp(-t / 0.08)
        return filt((n + np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.6) * np.minimum(1, t / 0.003), hi=4000) * 0.45
    def clap():
        t = tt(0.3); n = filt(rng.standard_normal(len(t)), lo=900, hi=3800)
        e = sum(np.exp(-np.maximum(t - o, 0) / 0.012) * (t >= o) for o in (0, 0.009, 0.019)) / 3 + np.exp(-t / 0.09) * 0.5
        return filt(n * e, hi=5000) * 0.35
    def hat(g=1.0):
        t = tt(0.09); return filt(rng.standard_normal(len(t)), lo=4500, hi=8000) * np.exp(-t / 0.022) * np.minimum(1, t / 0.002) * 0.22 * g
    def reverb_ir(d=2.2):
        t = tt(d); n = rng.standard_normal((2, len(t))) * np.exp(-t / 0.55)
        for c in range(2): n[c] = filt(n[c], hi=3200, lo=120)
        n[:, :int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR)); return n * 0.02

    ST = {
        'rnb': dict(CH=[[56, 58, 61, 65, 51], [56, 58, 60, 63], [53, 56, 60, 63], [56, 60, 61, 65, 63]], R=[39, 32, 37, 34], FI=[46, 39, 44, 41], arc_chord=2, sw=0.07),
        'cinematic': dict(CH=[[55, 60, 63, 67], [56, 60, 63, 67], [55, 58, 63, 67], [58, 62, 65, 70]], R=[36, 32, 39, 34], FI=[43, 39, 46, 41], arc_chord=0, sw=0.0),
        'lofi': dict(CH=[[55, 58, 62, 65], [52, 55, 58, 62], [53, 57, 60, 64], [53, 57, 60, 62]], R=[43, 36, 41, 38], FI=[50, 43, 48, 45], arc_chord=2, sw=0.12),
        'neosoul': dict(CH=[[56, 60, 63, 67], [55, 58, 62, 65], [55, 56, 60, 63], [56, 58, 62, 67]], R=[32, 31, 29, 34], FI=[39, 38, 36, 41], arc_chord=0, sw=0.05),
        'funk': dict(CH=[[55, 60, 64, 71], [54, 57, 60, 64], [54, 59, 62, 66], [55, 59, 64, 67]], R=[33, 38, 31, 36], FI=[40, 45, 38, 43], arc_chord=0, sw=0.04),
    }[style]
    SW = ST['sw'] * B; CH = ST['CH']; R = [F(x) for x in ST['R']]; FI = [F(x) for x in ST['FI']]
    off = arc_beat % 4; karc = (arc_beat - off) // 4
    def cid(k): return (k - karc + ST['arc_chord']) % 4
    log = {'style': style, 'bars': []}
    for k in range(-1, NB // 4 + 2):
        s0 = off + 4 * k
        if s0 >= NB: continue
        h = cid(k); ch = [F(m) for m in CH[h]]; t0 = max(s0, 0); log['bars'].append([s0, h])
        prev = R[(h - 1) % 4]
        def hb(x): return s0 + x >= 0 and s0 + x < NB
        if style == 'rnb':
            add('keys', rhodes(ch, 2.8), t0 * B, 1.0, -0.15)
            if k % 2 == 0 and hb(1.5): add('keys', rhodes(ch, 1.4, 0.5), (s0 + 1.5) * B + SW, 1.0, 0.15)
            add('pad', padv([c / 2 for c in ch[:3]] + [ch[3]], (4 - (t0 - s0)) * B + 0.3), t0 * B)
            add('bass', bass(R[h], 2.1 * B, f_from=prev), t0 * B)
            if hb(2.5): add('bass', bass(FI[h], 0.9 * B, f_from=R[h]), (s0 + 2.5) * B, 0.85)
            if k % 2 == 1 and hb(3.5): add('bass', bass(R[(h + 1) % 4] * 2, 0.45 * B), (s0 + 3.5) * B, 0.55)
            if hb(0): add('drums', kick(), s0 * B, 0.95)
            if hb(2.5): add('drums', kick(), (s0 + 2.5) * B + SW * 0.5, 0.7)
            if hb(2): add('drums', snap(), (s0 + 2) * B)
            for j in range(4):
                if hb(j) and s0 + j >= 0.5: add('drums', hat(1.0 if j % 2 == 0 else 0.6), (s0 + j) * B, 1.0, 0.25)
                if hb(j + 0.5): add('drums', hat(0.55), (s0 + j) * B + B / 2 + SW, 1.0, -0.25)
        elif style == 'cinematic':
            add('pad', padv([c / 2 for c in ch] + ch[1:3], (4 - (t0 - s0)) * B + 0.6, hi=1600, g=0.32), t0 * B)
            for j in range(8):  # soft keys arpeggio, 8ths
                if hb(j / 2): add('keys', rhodes([ch[[0, 2, 1, 3, 2, 1, 3, 2][j]] * 2], 1.1, 0.42, hi=3000, dec=0.7, idx0=0.4), (s0 + j / 2) * B, 1.0, (-0.3 if j % 2 else 0.3))
            add('bass', bass(R[h] / 2 * 2, 3.8 * B, f_from=prev, dec=1.2, h2=0.12), t0 * B, 1.05)
            if hb(0): add('drums', kick(), s0 * B, 1.0)
            if k % 2 == 1 and hb(3.5): add('drums', kick(), (s0 + 3.5) * B, 0.6)
            if hb(2): add('drums', clap(), (s0 + 2) * B, 0.8)
            for j in range(8):
                if hb(j / 2): add('drums', hat(0.7 if j % 2 == 0 else 0.4), (s0 + j / 2) * B, 1.0, 0.2)
            if k % 2 == 1:  # trap-lite triplet roll into next bar
                for q in range(3):
                    if hb(3.5 + q / 6): add('drums', hat(0.45), (s0 + 3.5 + q / 6) * B, 1.0, -0.2)
        elif style == 'lofi':
            add('keys', rhodes(ch, 2.6, 0.95, hi=1800, dec=1.2), t0 * B, 1.0, -0.15)
            if hb(2.5): add('keys', rhodes(ch[1:], 1.2, 0.5, hi=1700), (s0 + 2.5) * B + SW, 1.0, 0.2)
            add('pad', padv([c / 2 for c in ch[:3]], (4 - (t0 - s0)) * B + 0.3, hi=900, g=0.18), t0 * B)
            add('bass', bass(R[h], 1.6 * B, f_from=prev), t0 * B)
            if hb(2.5): add('bass', bass(FI[h], 0.8 * B), (s0 + 2.5) * B + SW, 0.8)
            if hb(3.5): add('bass', bass(R[h], 0.45 * B), (s0 + 3.5) * B + SW, 0.6)
            for x, g in ((0, 0.95), (1.5, 0.55), (2.5, 0.75)):
                if hb(x): add('drums', kick(), (s0 + x) * B + (SW if x % 1 else 0), g)
            for x in (1, 3):
                if hb(x): add('drums', snare_soft(), (s0 + x) * B, 0.9)
            for j in range(8):
                if hb(j / 2): add('drums', hat(0.75 if j % 2 == 0 else 0.45), (s0 + j / 2) * B + (SW if j % 2 else 0), 1.0, 0.2)
        elif style == 'neosoul':
            for x, g, d in ((0, 0.9, 1.4), (1.5, 0.55, 0.6), (2.5, 0.7, 1.2), (3.5, 0.45, 0.5)):
                if hb(x): add('keys', rhodes(ch, d, g, hi=2400, dec=0.9), (s0 + x) * B + (SW if x % 1 else 0), 1.0, (-0.2 if x < 2 else 0.2))
            add('pad', padv([c / 2 for c in ch[:3]], (4 - (t0 - s0)) * B + 0.3, g=0.2), t0 * B)
            for x, f, d in ((0, R[h], 1.3), (1.5, FI[h], 0.45), (2, R[h] * 2, 0.45), (3, FI[h], 0.45), (3.5, R[(h + 1) % 4] * 1.06, 0.4)):
                if hb(x): add('bass', bass(f, d * B, dec=0.9), (s0 + x) * B + (SW if x % 1 else 0), 0.9)
            for x in (0, 2):
                if hb(x): add('drums', kick(), (s0 + x) * B, 0.9)
            for x in (1, 3):
                if hb(x): add('drums', snap(body=600), (s0 + x) * B, 0.85)
            for j in range(16):
                if hb(j / 4): add('drums', hat([0.7, 0.3, 0.5, 0.3][j % 4]), (s0 + j / 4) * B, 1.0, 0.25)
        elif style == 'funk':
            add('pad', padv([c / 2 for c in ch[:3]], (4 - (t0 - s0)) * B + 0.3, g=0.14, hi=1000), t0 * B)
            for x, mult, g in ((0, 1, 1), (0.75, 1, 0.6), (1.5, 2, 0.7), (2, 1, 0.8), (2.75, 1.5, 0.6), (3.25, 1, 0.65), (3.5, 2, 0.6)):
                if hb(x): add('bass', bass(R[h] * mult, 0.32 * B, dec=0.5, h2=0.45, hi=900), (s0 + x) * B, g)
            for x, ti in ((0.5, 3), (1.25, 2), (1.75, 1), (2.5, 3), (3.25, 2), (3.75, 0)):
                if hb(x): add('keys', pluck(ch[ti] * 2, 0.3, 0.55), (s0 + x) * B, 1.0, (-0.35 if ti % 2 else 0.35))
            for x in (0, 2.75):
                if hb(x): add('drums', kick(), (s0 + x) * B, 0.9)
            for x in (1, 3):
                if hb(x): add('drums', clap(), (s0 + x) * B, 0.8)
            for j in range(16):
                if hb(j / 4): add('drums', hat([0.65, 0.3, 0.45, 0.3][j % 4]), (s0 + j / 4) * B, 1.0, -0.2)
    IR = reverb_ir()
    def conv(x): return np.stack([np.fft.irfft(np.fft.rfft(x[c], N + IR.shape[1]) * np.fft.rfft(IR[c], N + IR.shape[1]))[:N] for c in range(2)])
    keys = bus['keys']; wet = conv(keys + bus['pad'] * 0.3)
    mix = keys * 0.5 + wet * 0.9 + bus['pad'] * 0.55 + bus['bass'] * 1.0 + bus['drums'] * 0.7
    if style == 'lofi':  # vinyl crackle, very quiet
        cr = np.zeros(N); idx = rng.integers(0, N, int(N / SR * 18)); cr[idx] = rng.uniform(-1, 1, len(idx))
        cr = filt(cr, lo=1500, hi=6000) * 0.25 + filt(rng.standard_normal(N), lo=200, hi=2500) * 0.004
        mix += np.stack([cr, cr])
    L = int(2.0 * SR); mix[:, -L:] *= np.linspace(1, 0, L) ** 1.6
    for c in range(2): mix[c] = filt(mix[c], lo=28)
    mix /= np.abs(mix).max() / 0.9
    w = wave.open(out_path, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix.T, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
    return log

def measure(path):
    r = subprocess.run(['ffmpeg', '-nostats', '-i', path, '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True).stderr
    I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1]); tp = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)[-1])
    return I, tp

def run(handle, style=None, outdir=None):
    C = cfg(); sc = load(handle, 'script.json'); style = style or sc['music']
    outdir = outdir or hdir(handle); raw = os.path.join(outdir, f'music_{style}_raw.wav'); fin = os.path.join(outdir, f'music_{style}.wav')
    log = synth(style, sc['total_beats'], sc['bpm'], sc['arc_beat'], raw)
    gain = 0.0; lp = 11000
    for it in range(4):
        subprocess.run([sys.executable, os.path.join(ROOT, 'ctw', 'master.py'), raw, fin, str(gain), '-3.0', str(lp)], check=True)
        I, tp = measure(fin); print(f'master pass {it}: gain {gain:+.2f} dB -> {I:.1f} LUFS, TP {tp:.1f} dBTP')
        if abs(I + 16) <= 0.3: break
        gain += (-16 - I)
    json.dump(dict(style=style, lufs_wav=I, tp_wav=tp, gain=gain, bars=log['bars']), open(os.path.join(outdir, 'music.json'), 'w'))
    return fin

if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
