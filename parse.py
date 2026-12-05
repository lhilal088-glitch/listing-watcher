"""Turns the text of one 99acres listing card into clean fields (BHK, size, floor, tower, asking price, who posted it...)."""
import re

UNIT = {'cr': 1e7, 'crore': 1e7, 'crores': 1e7, 'lac': 1e5, 'lacs': 1e5, 'lakh': 1e5, 'lakhs': 1e5, 'l': 1e5, 'k': 1e3, 'thousand': 1e3}

def parse_prices(text):
    out = []
    for m in re.finditer(r'₹\s*([\d,]+(?:\.\d+)?)\s*(crores?|cr|lacs?|lakhs?|l|k|thousand)?\b(\s*/?\s*(?:sq|per sq|month|mo\b|pm\b|per month))?', text, re.I):
        try: v = float(m.group(1).replace(',', ''))
        except ValueError: continue
        v *= UNIT.get((m.group(2) or '').lower(), 1)
        tail = (m.group(3) or '').lower()
        out.append({'value': v, 'psf': 'sq' in tail, 'monthly': ('month' in tail or 'mo' in tail or 'pm' in tail)})
    return out

def parse_area(text):
    for m in re.finditer(r'([\d,]+(?:\.\d+)?)\s*(sq\.?\s*ft\.?|sqft|sq\.?\s*feet|sq\.?\s*m\b|sqm|sq\.?\s*yd\.?|sq\.?\s*yards?|gaj)', text, re.I):
        before = text[max(0, m.start() - 4):m.start()].lower()
        if '/' in before or 'per' in before or '₹' in before: continue
        v = float(m.group(1).replace(',', ''))
        u = m.group(2).lower().replace(' ', '').replace('.', '')
        if u.startswith('sqm'): v *= 10.7639
        elif u.startswith('sqy') or u == 'gaj': v *= 9
        if 150 <= v <= 20000: return round(v)
    return None

def parse_floor(text):
    def num(x):
        x = x.lower()
        return 0 if x.startswith(('ground', 'lower', 'basement')) else int(re.sub(r'\D', '', x))
    for pat in (r'(\d+|ground|lower ground|basement)\s*(?:st|nd|rd|th)?\s*(?:floor\s*)?(?:of|out of)\s*(\d+)',
                r'floor\s*[:\-]?\s*(\d+|ground)\s*(?:of|out of|/)\s*(\d+)'):
        m = re.search(pat, text, re.I)
        if m: return num(m.group(1)), int(m.group(2))
    m = re.search(r'floor\s*[:\-]?\s*(\d+|ground)\b', text, re.I)
    return (num(m.group(1)), None) if m else (None, None)

def parse_poster(text):
    t = re.sub(r'(?i)\b(contact|view|get)\s+(owner|dealer|builder|agent|phone|number)s?\b', ' ', text)
    m = re.search(r'\b(owner|dealer|agent|builder|developer)\b', t, re.I)
    if not m: return None
    w = m.group(1).lower()
    return 'owner' if w == 'owner' else 'builder' if w in ('builder', 'developer') else 'dealer'

def parse_card(text, href, kind):
    prices = parse_prices(text)
    psf = next((p['value'] for p in prices if p['psf']), None)
    main = [p for p in prices if not p['psf']]
    pick = (next((p for p in main if p['monthly']), main[0] if main else None) if kind == 'rent'
            else (max(main, key=lambda p: p['value']) if main else None))
    bhk = None
    m = re.search(r'(\d+)\s*bhk', text, re.I)
    if m: bhk = int(m.group(1))
    elif re.search(r'studio|1\s*rk', text, re.I): bhk = 1
    floor, total = parse_floor(text)
    tw = re.search(r'tower\s*[-:]?\s*([A-Za-z]{1,2}[-\s]?\d{1,2}[A-Za-z]?|\d{1,2}[A-Za-z]?|[A-Za-z])\b', text, re.I)
    furn = re.search(r'\b(unfurnished|semi[\s\-]?furnished|fully[\s\-]?furnished|furnished)\b', text, re.I)
    posted = re.search(r'(posted[^\n]{0,30}|\d+\s*(?:hours?|days?|weeks?|months?)\s*ago|today|yesterday)', text, re.I)
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = next((l for l in lines if re.search(r'bhk|for (sale|rent)', l, re.I)), lines[0] if lines else '')
    idm = re.search(r'(?:spid|npxid|npdp|pid|propid)[-_]?([A-Za-z0-9]+)', href or '', re.I)
    key = '99acres:' + (idm.group(1) if idm else re.sub(r'[?#].*$', '', href or title))
    return {'key': key, 'url': href, 'title': title[:140], 'kind': kind, 'bhk': bhk, 'area': parse_area(text),
            'floor': floor, 'total_floors': total, 'tower': tw.group(1).upper() if tw else None,
            'price': pick['value'] if pick else None, 'price_per_sqft': psf,
            'furnishing': re.sub(r'[\s\-]+', ' ', furn.group(1).lower()) if furn else None,
            'posted_by': parse_poster(text), 'posted': posted.group(1).strip() if posted else None, 'raw': text[:600]}

def money(v, kind):
    if v is None: return ''
    if kind == 'rent': return f"₹ {int(v):,} /month"
    return f"₹ {v/1e7:.2f} Cr" if v >= 1e7 else f"₹ {v/1e5:.1f} Lac"
