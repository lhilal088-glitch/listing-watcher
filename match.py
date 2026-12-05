"""Matches a 99acres listing to the owners in the master directory and gives a 0-100 score with the reasons."""
import json, re

class Directory:
    def __init__(self, path):
        d = json.load(open(path, encoding='utf-8'))
        self.societies = d['s']
        self.by_society = {s: [] for s in self.societies}
        for r in d['r']:
            name, phone, si, tower, unit, floor, bhk, est, status, size = r[:10]
            sus = r[10] if len(r) > 10 else 0
            self.by_society[self.societies[si]].append({
                'owner': name, 'phone': phone, 'tower': tower, 'unit': unit, 'floor': floor, 'bhk': bhk,
                'bhk_est': bool(est), 'status': status, 'size': float(size) if str(size).replace('.', '', 1).isdigit() else None,
                'phone_suspect': bool(sus)})
        self.tower_max = {}
        for soc, fl in self.by_society.items():
            for f in fl:
                if f['tower'] and f['floor'] is not None:
                    k = (soc, norm_tower(f['tower'])); self.tower_max[k] = max(self.tower_max.get(k, 0), f['floor'])
        self._core = {s: re.sub(r'[^a-z0-9]', '', re.sub(r'\(.*?\)', '', s.lower())) for s in self.societies}

    def infer_society(self, text):
        """Find which directory society a listing belongs to by looking for its name in the listing text."""
        t = re.sub(r'[^a-z0-9]', '', text.lower()); best = None
        for s, core in self._core.items():
            if len(core) >= 5 and core in t and (best is None or len(core) > best[1]): best = (s, len(core))
        return best[0] if best else None

def norm_tower(t):
    if not t: return ''
    t = re.sub(r'(?i)tower|block|bldg|building|\bt-', '', str(t))
    t = re.sub(r'[^A-Za-z0-9]', '', t).upper()
    return re.sub(r'^T(?=\d)', '', t).lstrip('0') or t

W = {'area': 35, 'floor': 30, 'bhk': 20, 'tower': 15, 'height': 10}

def score(listing, flat, area_tol=0.12, tower_max=None):
    """Returns (score, reasons), or None when the flat clearly cannot be the one."""
    got = 0.0; avail = 0; reasons = []
    la, fa = listing.get('area'), flat['size']
    if la and fa:
        d = abs(la - fa) / fa
        if d > area_tol: return None
        v = 1.0 if d <= .01 else .85 if d <= .03 else .55 if d <= .06 else .25
        got += W['area'] * v; avail += W['area']
        reasons.append(f"size {int(fa)} vs {int(la)} sq ft" + (" (exact)" if d <= .01 else f" ({d*100:.1f}% apart)"))
    lb, fb = listing.get('bhk'), flat['bhk']
    fbn = int(fb[0]) if fb and fb[0].isdigit() else None
    if lb and fbn:
        if lb == fbn:
            got += W['bhk'] * (0.7 if flat['bhk_est'] else 1.0); avail += W['bhk']
            reasons.append(f"{lb} BHK" + (" (estimated in directory)" if flat['bhk_est'] else ""))
        elif not flat['bhk_est']: return None
        else: avail += W['bhk']; reasons.append(f"BHK differs ({fb} est. vs {lb})")
    lf, ff = listing.get('floor'), flat['floor']
    if lf is not None and ff is not None:
        avail += W['floor']
        if lf == ff: got += W['floor']; reasons.append(f"floor {ff}")
        else: reasons.append(f"floor differs ({ff} vs {lf})")
    lt, ft = norm_tower(listing.get('tower')), norm_tower(flat['tower'])
    if lt and ft:
        if lt == ft: got += W['tower']; avail += W['tower']; reasons.append(f"tower {flat['tower']}")
        elif ft.startswith(lt) or lt.startswith(ft):          # e.g. listing says 'A', directory says 'A-02'
            got += W['tower'] * 0.5; avail += W['tower']; reasons.append(f"tower {flat['tower']} (partly matches '{listing['tower']}')")
        else: return None
    tot = listing.get('total_floors')
    tm = (tower_max or {}).get((listing.get('society'), norm_tower(flat['tower']))) if flat['tower'] else None
    if tot and tm and not lt:          # listing says "floor 12 of 22": towers of that height fit better
        d = abs(tot - tm); v = 1.0 if d <= 1 else .6 if d <= 3 else 0.0
        if tot < tm: v = 0.0
        got += W['height'] * v; avail += W['height']
        reasons.append(f"building height {tot} floors vs tallest floor {tm} in this tower")
    if avail == 0: return None
    s = 100.0 * got / avail
    if avail < 50: s = min(s, 55)       # too little to go on
    elif avail < 70: s = min(s, 80)
    return round(s), reasons

def match(listing, directory, min_score=70, top=25, area_tol=0.12):
    out = []
    for f in directory.by_society.get(listing.get('society'), []):
        r = score(listing, f, area_tol, directory.tower_max)
        if r and r[0] >= min_score: out.append({'score': r[0], 'reasons': r[1], **f})
    cold = re.compile(r'sold|no plan|wrong|invalid|not interested|self use|does not exist|do not have|no flat', re.I)
    # same score? put owners with a usable number first, and those who told us they sold / are not selling last
    out.sort(key=lambda x: (-x['score'], 0 if x['phone'] and not x['phone_suspect'] else 1, 1 if cold.search(x['status'] or '') else 0, x['unit']))
    ties = sum(1 for x in out if out and x['score'] == out[0]['score'])
    return out[:top], len(out), ties
