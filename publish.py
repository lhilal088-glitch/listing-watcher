"""Locks today's report with your password and writes it to site/index.html, ready to put online.
Nothing readable is left in that file: owners' names and numbers are encrypted (AES-256) and only open in the browser with the password."""
import os, sys, json, argparse
BASE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BASE)
from report import render

ap = argparse.ArgumentParser(); ap.add_argument('--demo', action='store_true'); ap.add_argument('--password'); a = ap.parse_args()
pw = a.password or os.environ.get('LW_PASSWORD', '')
if a.demo and not pw: pw = 'demo-only-2026'
if len(pw) < 14 and not a.demo: sys.exit('Your password must be at least 14 characters (a short sentence works well). Set it as LW_PASSWORD.')
src = os.path.join(BASE, 'reports', 'payload.json')
if not os.path.exists(src): sys.exit('No report yet. Run run_daily.py first.')
out = os.path.join(BASE, 'site'); os.makedirs(out, exist_ok=True)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(render(json.load(open(src, encoding='utf-8')), pw))
open(os.path.join(out, '.nojekyll'), 'w').close()
print('locked report written to', os.path.join(out, 'index.html'))
