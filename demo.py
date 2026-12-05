"""Builds stand-in listing pages from real flats in your directory (with small errors added) to test and show the daily report."""
import os, json, random, re, html

def make_pages(directory, outdir, seed=7):
    rnd = random.Random(seed); truth = {}; n = 0
    socs = [s for s, fl in directory.by_society.items() if sum(1 for f in fl if f['size'] and f['floor'] is not None and f['bhk']) >= 30]
    for soc in rnd.sample(socs, min(14, len(socs))):
        pool = [f for f in directory.by_society[soc] if f['size'] and f['floor'] is not None and f['bhk'] and f['phone']]
        for kind in ('sale', 'rent'):
            cards = []
            for f in rnd.sample(pool, min(6 if kind == 'sale' else 3, len(pool))):
                n += 1; bhk = int(re.match(r'\d', f['bhk']).group()); area = round(f['size'] * rnd.uniform(.985, 1.015))
                slug = re.sub(r'[^a-z0-9]+', '-', soc.lower()).strip('-')
                href = f"https://www.99acres.com/{bhk}-bhk-bedroom-apartment-flat-for-{kind}-in-{slug}-greater-noida-west-{area}-sq-ft-spid-DEMO{n}"
                if kind == 'sale':
                    psf = rnd.randint(4800, 9500); price = round(area * psf / 5e4) * 5e4
                    ptxt = f"₹ {price/1e7:.2f} Cr" if price >= 1e7 else f"₹ {price/1e5:.0f} Lac"; psftxt = f"₹ {psf:,}/sq.ft"
                else:
                    ptxt = f"₹ {rnd.randint(12, 45) * 1000:,} /month"; psftxt = ''
                dealer = rnd.random() < .22
                tm = directory.tower_max.get((soc, __import__('match').norm_tower(f['tower']))) if f['tower'] else None
                tmax = (tm or max(g['floor'] for g in pool)) + rnd.choice([0, 0, 1, 2])
                lines = [f"{bhk} BHK Flat for {kind} in {soc}", f"{ptxt}", psftxt, f"Super Built-up Area {area:,} sq.ft.",
                         rnd.choice([f"{f['floor']}th of {tmax} floors", f"Floor: {f['floor']} of {tmax}"]) if rnd.random() > .15 else '',
                         f"Tower {f['tower']}" if f['tower'] and len(f['tower']) <= 4 and rnd.random() < .6 else '',
                         rnd.choice(['Unfurnished', 'Semi-Furnished', 'Furnished']),
                         'Dealer: Shree Realty' if dealer else 'Owner', f"Posted {rnd.randint(1, 20)} days ago", 'Contact Owner']
                body = ''.join(f'<div>{html.escape(l)}</div>' for l in lines if l)
                cards.append(f'<div class="card"><a href="{href}"><h2>{html.escape(lines[0])}</h2></a>{body}<button>Contact Owner</button></div>')
                if not dealer: truth[href.split('?')[0]] = [soc, f['unit'], f['owner']]
            open(os.path.join(outdir, f'{kind}__{soc}.html'), 'w', encoding='utf-8').write('<html><body>' + ''.join(cards) + '</body></html>')
    json.dump(truth, open(os.path.join(outdir, 'truth.json'), 'w'))
    return truth

def evaluate(listings, outdir, log):
    truth = json.load(open(os.path.join(outdir, 'truth.json'))); hit1 = hit3 = hit6 = tot = 0
    got = {l['url'].split('?')[0]: l for l in listings}
    for href, (soc, unit, owner) in truth.items():
        tot += 1; l = got.get(href)
        if not l: continue
        ranks = [i for i, m in enumerate(l['matches']) if m['unit'] == unit and m['owner'] == owner]
        if ranks: hit6 += 1; hit1 += ranks[0] == 0; hit3 += ranks[0] < 3
    import statistics
    sizes = [l['n_candidates'] for l in listings if l['url'].split('?')[0] in truth]
    uniq = sum(1 for l in listings if l['url'].split('?')[0] in truth and l['ties'] == 1)
    log(f'DEMO CHECK on {tot} stand-in owner listings: true owner is among the candidates for {hit6} ({100*hit6//tot}%); ranked #1 for {hit1}, in top 3 for {hit3}; '
        f'median {statistics.median(sizes):.0f} candidates per listing; {uniq} listings had one clear best match')
