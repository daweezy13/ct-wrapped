import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def cfg():
    return json.load(open(os.path.join(ROOT, 'config', 'thresholds.json')))
def hdir(handle, *p):
    d = os.path.join(ROOT, 'data', handle.lstrip('@').lower(), *p)
    return d
def load(handle, name):
    return json.load(open(hdir(handle, name)))
def save(handle, name, obj):
    os.makedirs(hdir(handle), exist_ok=True)
    with open(hdir(handle, name), 'w') as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
def fmt_k(n):
    """Compact number: 298446 -> 298K, 18313 -> 18.3K, 3413 -> 3,413"""
    if n >= 1_000_000:
        v = n / 1e6; return (f"{v:.1f}".rstrip('0').rstrip('.')) + 'M'
    if n >= 100_000: return f"{int(n//1000)}K"
    if n >= 10_000:
        v = int(n / 100) / 10; return (f"{v:.1f}".rstrip('0').rstrip('.')) + 'K'
    return f"{n:,}"
