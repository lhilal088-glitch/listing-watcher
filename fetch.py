"""Opens 99acres public search pages in a normal headless browser (no login, no tricks) and pulls out the listing cards.
Gentle by design: one page at a time, slow, capped per day, checks robots.txt, and STOPS the moment it is blocked."""
import random, re, time, urllib.robotparser, urllib.parse
from playwright.sync_api import sync_playwright

BLOCK_WORDS = re.compile(r'access denied|captcha|unusual traffic|verify (that )?you are (a )?human|pardon the interruption|request blocked', re.I)

EXTRACT_JS = r"""() => {
  const out = [], seen = new Set();
  const isDetail = h => /(spid|npxid|npdp|propid|propertydetail|for-(sale|rent)-in)/i.test(h);
  document.querySelectorAll('a[href]').forEach(a => {
    const href = a.href;
    if (!isDetail(href) || seen.has(href.split('?')[0])) return;
    let el = a, best = null;
    for (let i = 0; i < 8 && el; i++, el = el.parentElement) {
      const t = el.innerText || '';
      if (t.includes('₹') && t.length > 60 && t.length < 1800) { best = t; if (/sq\.?\s?ft|sqft|sq\.?\s?m|sq\.?\s?yd/i.test(t)) break; }
    }
    if (best) { seen.add(href.split('?')[0]); out.push({href, text: best}); }
  });
  return out;
}"""

class Blocked(Exception): pass

def robots_ok(url, log):
    try:
        rp = urllib.robotparser.RobotFileParser(); rp.set_url('https://www.99acres.com/robots.txt'); rp.read()
        ok = rp.can_fetch('*', url)
        if not ok: log(f'  robots.txt does not allow this page, skipping: {url}')
        return ok
    except Exception as e:
        log(f'  could not read robots.txt ({e}); continuing carefully'); return True

def with_page(url, n):
    if n <= 1: return url
    u = urllib.parse.urlparse(url); q = urllib.parse.parse_qs(u.query); q['page'] = [str(n)]
    return urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(q, doseq=True)))

def check_blocked(page, resp):
    if resp is not None and resp.status in (403, 429): raise Blocked(f'HTTP {resp.status}')
    body = (page.inner_text('body') or '')[:3000]
    if BLOCK_WORDS.search(body) and '₹' not in body: raise Blocked('block / captcha page shown')

def scrape_url(page, url, cfg, log, budget):
    cards = {}
    for n in range(1, cfg['max_pages'] + 1):
        if budget['left'] <= 0: log('  daily page limit reached'); break
        budget['left'] -= 1
        u = with_page(url, n)
        resp = page.goto(u, wait_until='domcontentloaded', timeout=45000)
        try: page.wait_for_load_state('networkidle', timeout=15000)
        except Exception: pass
        check_blocked(page, resp)
        before = len(cards)
        for _ in range(cfg['scrolls']):
            for c in page.evaluate(EXTRACT_JS): cards.setdefault(c['href'].split('?')[0], c)
            page.mouse.wheel(0, 2500); time.sleep(random.uniform(1.2, 2.5))
        for c in page.evaluate(EXTRACT_JS): cards.setdefault(c['href'].split('?')[0], c)
        log(f'  page {n}: {len(cards) - before} new cards')
        if len(cards) == before: break
        time.sleep(random.uniform(*cfg['delay_seconds']))
    return list(cards.values())

def cards_from_html(html_path):
    """Offline mode: read a page you saved earlier instead of going online (used for testing and calibration)."""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content(open(html_path, encoding='utf-8').read()); cards = pg.evaluate(EXTRACT_JS); b.close()
    return cards

def scrape_all(rows, cfg, log):
    """rows: list of dicts with kind, url, society. Returns (results, notes). results: list of (row, cards)."""
    results, notes = [], []
    budget = {'left': cfg['max_page_loads']}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=cfg['headless'])
        ctx = browser.new_context(locale='en-IN', viewport={'width': 1366, 'height': 900})
        page = ctx.new_page()
        for row in rows:
            log(f"{row['kind'].upper():5} {row.get('society') or '(any society)'}")
            if cfg['respect_robots'] and not robots_ok(row['url'], log): notes.append(f"skipped (robots.txt): {row['url']}"); continue
            try:
                results.append((row, scrape_url(page, row['url'], cfg, log, budget)))
            except Blocked as e:
                msg = f"99acres blocked access ({e}). Stopped for today instead of retrying; results are incomplete."
                log('  ' + msg); notes.append(msg); break
            except Exception as e:
                log(f'  error: {e}'); notes.append(f"error on {row['url']}: {e}")
            time.sleep(random.uniform(*cfg['delay_seconds']))
        browser.close()
    return results, notes
