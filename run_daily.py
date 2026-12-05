"""Runs the whole daily job: open the 99acres pages in the watchlist, read the listings, match them to your directory, write the report."""
import argparse, csv, json, os, sys, glob, re, datetime as dt, tempfile
BASE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BASE)
from match import Directory, match
from parse import parse_card
from store import Store
import report

DEFAULTS = {'min_score': 70, 'top_matches': 40, 'include_dealers': False, 'only_matched': True, 'max_pages': 2, 'scrolls': 6,
            'delay_seconds': [6, 14], 'max_page_loads': 120, 'headless': True, 'respect_robots': True, 'area_tolerance': 0.12}

def load_cfg():
    cfg = dict(DEFAULTS)
    p = os.path.join(BASE, 'config.json')
    if os.path.exists(p): cfg.update(json.load(open(p, encoding='utf-8')))
    return cfg

def read_watchlist():
    rows = []
    with open(os.path.join(BASE, 'watchlist.csv'), encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if (r.get('url') or '').strip().startswith('http') and (r.get('kind') or '').strip().lower() in ('sale', 'rent'):
                rows.append({'society': (r.get('society') or '').strip(), 'kind': r['kind'].strip().lower(), 'url': r['url'].strip()})
    return rows

def process(results, notes, directory, store, cfg, log, today=None):
    out, seen, scanned, unplaced, dealers = [], set(), 0, 0, 0
    for row, cards in results:
        for c in cards:
            L = parse_card(c['text'], c['href'], row['kind'])
            if L['key'] in seen: continue
            seen.add(L['key']); scanned += 1
            L['society'] = row['society'] if row['society'] in directory.by_society else directory.infer_society(c['text'] + ' ' + (L['title'] or ''))
            if not L['society']: unplaced += 1; continue
            if not cfg['include_dealers'] and L['posted_by'] in ('dealer', 'builder'): dealers += 1; continue
            m, n, ties = match(L, directory, cfg['min_score'], cfg['top_matches'], cfg['area_tolerance'])
            flags = store.upsert(L['key'], L['kind'], L['society'], L['price'], {k: L[k] for k in ('title', 'price', 'area', 'bhk', 'floor')}, today)
            if cfg['only_matched'] and not m: continue
            L.update(matches=m, n_candidates=n, ties=ties, flags=flags); L.pop('raw', None); out.append(L)
    log(f'scanned {scanned} listings | matched to your owners: {len(out)} | skipped dealers/builders: {dealers} | could not place in a society: {unplaced}')
    if unplaced: notes.append(f'{unplaced} listings could not be placed in one of your societies (add the society name to the watchlist row to fix this).')
    return out, scanned

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pages', help='folder of saved pages (sale__Name.html / rent__Name.html) instead of going online')
    ap.add_argument('--demo', action='store_true', help='build stand-in listings from your directory and run on those')
    a = ap.parse_args()
    cfg = load_cfg(); os.makedirs(os.path.join(BASE, 'logs'), exist_ok=True); os.makedirs(os.path.join(BASE, 'reports'), exist_ok=True)
    logf = open(os.path.join(BASE, 'logs', 'run.log'), 'a', encoding='utf-8')
    def log(m): s = f"{dt.datetime.now():%H:%M:%S}  {m}"; print(s); logf.write(s + '\n'); logf.flush()
    log('=== run started ===')
    dpath = next((p for p in (os.path.join(BASE, 'data', 'master_compact.json'), os.path.join(BASE, '..', 'PRIVATE_directory', 'master_compact.json')) if os.path.exists(p)), None)
    if not dpath: sys.exit('Cannot find your directory file. It should be at ..\\PRIVATE_directory\\master_compact.json (see README).')
    directory = Directory(dpath)
    dbpath = os.path.join(BASE, 'seen.db'); stem = 'inventory_' + dt.date.today().isoformat(); notes = []
    if a.demo:
        import demo; a.pages = tempfile.mkdtemp(); demo.make_pages(directory, a.pages); dbpath = os.path.join(a.pages, 'demo.db'); stem = 'demo_report'
        notes.append('DEMO: these listings are made up from flats in your directory to show how the daily report looks. They are not from 99acres.')
    store = Store(dbpath)
    if a.pages:
        from fetch import cards_from_html
        results = []
        for fp in sorted(glob.glob(os.path.join(a.pages, '*.html'))):
            kind = 'rent' if os.path.basename(fp).lower().startswith('rent') else 'sale'
            soc = os.path.basename(fp).split('__', 1)[-1][:-5]
            results.append(({'society': soc if soc in directory.by_society else '', 'kind': kind, 'url': fp}, cards_from_html(fp)))
    else:
        rows = read_watchlist()
        if not rows:
            log('watchlist.csv has no URLs yet. Open it and paste a 99acres search link next to each society, then run again.')
            report.write_report([], ['No 99acres links have been added yet. Open watchlist.csv in your GitHub repository and paste a 99acres search link next to each society, then run the daily check again.'], 0,
                                os.path.join(BASE, 'reports', stem + '.html'), os.path.join(BASE, 'reports', stem + '.csv'), os.path.join(BASE, 'reports', 'payload.json'))
            return
        from fetch import scrape_all
        results, fnotes = scrape_all(rows, cfg, log); notes += fnotes
    listings, scanned = process(results, notes, directory, store, cfg, log)
    if a.demo:
        import demo; demo.evaluate(listings, a.pages, log)
    out_html = os.path.join(BASE, 'reports', stem + '.html'); out_csv = os.path.join(BASE, 'reports', stem + '.csv')
    report.write_report(listings, notes, scanned, out_html, out_csv, os.path.join(BASE, 'reports', 'payload.json'))
    if not a.demo:
        import shutil; shutil.copyfile(out_html, os.path.join(BASE, 'reports', 'latest.html'))
    json.dump([{k: l[k] for k in ('key', 'society', 'kind', 'matches')} for l in listings], open(os.path.join(BASE, 'reports', 'last_run.json'), 'w'))
    log(f'report written: {out_html}')

if __name__ == '__main__': main()
