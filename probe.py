"""First-run helper. Opens ONE 99acres search page, saves what it sees, and shows what the parser makes of it.
Usage:  python probe.py "https://www.99acres.com/...your search link..." sale
Send the 'probe' folder to your developer / back to Claude if the numbers look wrong."""
import sys, os, json
from playwright.sync_api import sync_playwright
BASE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BASE)
from fetch import EXTRACT_JS, check_blocked, Blocked, robots_ok
from parse import parse_card, money

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; headless = '--headless' in sys.argv
    if not args: print(__doc__); return
    url, kind = args[0], (args[1] if len(args) > 1 else 'sale')
    out = os.path.join(BASE, 'probe'); os.makedirs(out, exist_ok=True)
    if not robots_ok(url, print): return
    with sync_playwright() as p:
        b = p.chromium.launch(headless=headless); pg = b.new_context(locale='en-IN', viewport={'width': 1366, 'height': 900}).new_page()
        resp = pg.goto(url, wait_until='domcontentloaded', timeout=45000)
        try: pg.wait_for_load_state('networkidle', timeout=15000)
        except Exception: pass
        try: check_blocked(pg, resp)
        except Blocked as e: print('BLOCKED:', e); b.close(); return
        for _ in range(4): pg.mouse.wheel(0, 2500); pg.wait_for_timeout(1500)
        cards = pg.evaluate(EXTRACT_JS)
        open(os.path.join(out, 'page.html'), 'w', encoding='utf-8').write(pg.content()); pg.screenshot(path=os.path.join(out, 'page.png'), full_page=False)
        links = pg.evaluate("() => Array.from(document.querySelectorAll('a[href]')).slice(0, 60).map(a => a.href)")
        b.close()
    print(f'\nFound {len(cards)} listing cards.')
    open(os.path.join(out, 'cards.txt'), 'w', encoding='utf-8').write('\n\n=========\n\n'.join(c['href'] + '\n' + c['text'] for c in cards[:15]))
    for c in cards[:5]:
        L = parse_card(c['text'], c['href'], kind)
        print('-', L['title'][:70], '|', L['bhk'], 'BHK |', L['area'], 'sq ft | floor', L['floor'], '| tower', L['tower'], '|', money(L['price'], kind), '| by', L['posted_by'])
    if not cards: open(os.path.join(out, 'links.txt'), 'w').write('\n'.join(links)); print('No cards found. Sample of links saved to probe/links.txt')
    print('\nSaved page.html, page.png and cards.txt in the probe folder.')

if __name__ == '__main__': main()
