"""Helper for the agent: extract the JSON payload from a saved MCP tool result into data/<h>/pages/NNN.json
and print count, date range and next_token.  usage: python3 tools/save_page.py <result_file> <handle> <n> [pages|inbound]"""
import json, sys, os
src, h, n = sys.argv[1], sys.argv[2].lstrip('@').lower(), int(sys.argv[3]); sub = sys.argv[4] if len(sys.argv) > 4 else 'pages'
import re
txt = open(src).read(); m = re.search(r'Full text: (\S+?\.txt)', txt)
if m: txt = open(m.group(1)).read()
line = next(l for l in txt.split('\n') if l.startswith('{'))
d = json.loads(line, strict=False)
os.makedirs(f'data/{h}/{sub}', exist_ok=True)
json.dump(d, open(f'data/{h}/{sub}/{n:03d}.json', 'w'))
ds = [t['created_at'] for t in d.get('data', [])]
print(h, n, len(ds), min(ds) if ds else None, max(ds) if ds else None, 'next', (d.get('meta') or {}).get('next_token'))
