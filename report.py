"""Builds the daily page: ONE ROW PER OWNER MATCH, each with its own price, name, phone, BHK, size, floor and link.
The same page can be locked with a password (AES-256) so it can be hosted online without exposing phone numbers."""
import json, csv, base64, gzip, os, hashlib, datetime as dt
from parse import money

ITER = 600000

def flatten(listings):
    rows = []
    for l in listings:
        for i, m in enumerate(l['matches'], 1):
            rows.append({
                'id': l['key'], 'kind': l['kind'], 'society': l['society'], 'title': l.get('title') or '', 'url': l.get('url') or '',
                'price': l['price'], 'price_text': l.get('price_text', ''), 'psf': l.get('psf_text', ''), 'bhk': l['bhk'], 'area': l['area'],
                'floor': l['floor'], 'total': l.get('total_floors'), 'ltower': l['tower'], 'furn': l['furnishing'], 'by': l['posted_by'], 'posted': l['posted'],
                'new': 1 if l['flags']['is_new'] else 0, 'pc': l['flags']['price_change'], 'prev': l.get('prev_price_text', ''), 'days': l['flags']['days_listed'],
                'n': l['n_candidates'], 'rank': i, 'score': m['score'], 'why': '; '.join(m['reasons']),
                'owner': m['owner'], 'phone': m['phone'], 'sus': 1 if m['phone_suspect'] else 0, 'unit': m['unit'], 'otower': m['tower'], 'note': m['status']})
    return rows

def build_payload(listings, notes, scanned, date=None):
    for l in listings:
        l['price_text'] = money(l['price'], l['kind']) or 'Price not shown'
        l['psf_text'] = f"₹ {int(l['price_per_sqft']):,} per sq ft" if l.get('price_per_sqft') else ''
        l['prev_price_text'] = money(l['flags'].get('prev_price'), l['kind']) if l['flags'].get('prev_price') else ''
    return {'date': date or dt.date.today().strftime('%d %b %Y'), 'notes': notes, 'rows': flatten(listings),
            'stats': {'sale': sum(1 for l in listings if l['kind'] == 'sale'), 'rent': sum(1 for l in listings if l['kind'] == 'rent'),
                      'new': sum(1 for l in listings if l['flags']['is_new']), 'scanned': scanned}}

def encrypt_bytes(raw, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITER, 32)
    return salt + iv + AESGCM(key).encrypt(iv, gzip.compress(raw, 9), None)

def decrypt_bytes(blob, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv, ct = blob[:16], blob[16:28], blob[28:]
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITER, 32)
    return gzip.decompress(AESGCM(key).decrypt(iv, ct, None))

PAGE = r'''<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Daily inventory</title><style>
:root{--y:#FFC800;--yt:#FFFAE3;--ys:#FFF0B3;--k:#000;--m:#595959;--l:#e5e5e5}*{box-sizing:border-box}
body{margin:0;font:15px/1.45 "Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,Arial,sans-serif;font-variant-numeric:tabular-nums;color:#000;background:#fff}
button,input,select{font:inherit;color:inherit}button{cursor:pointer}[hidden]{display:none!important}
.hero{background:#000;color:#fff;padding:24px clamp(16px,4vw,48px) 50px;border-bottom:6px solid var(--y)}
.hero h1{margin:0 0 4px;font-size:clamp(22px,3vw,30px);font-weight:800;letter-spacing:-.025em}.hero h1 span{color:var(--y)}.hero p{margin:0;color:#c4c4c4;font-size:13.5px}
.stats{display:flex;gap:30px;margin-top:14px;flex-wrap:wrap}.stat{color:#d4d4d4;font-size:12.5px}.stat strong{display:block;color:var(--y);font-size:21px;font-weight:800}
.wrap{max-width:1500px;margin:-26px auto 70px;padding:0 clamp(12px,3vw,32px)}
.card{background:#fff;border:2px solid #000;border-radius:14px;box-shadow:5px 5px 0 var(--y)}
.bar{display:flex;gap:12px;flex-wrap:wrap;align-items:end;padding:16px;margin-bottom:18px}
.bar label{display:block;font-size:12.5px;font-weight:700;color:var(--m);margin:0 0 4px 2px}
.bar input[type=search],.bar select{height:42px;border:1.5px solid #bdbdbd;border-radius:10px;padding:0 12px;background:#fff;max-width:230px}.bar input[type=search]{width:220px;border:2px solid #000}
.tabs{display:flex;gap:6px}.tab{height:42px;padding:0 18px;border:2px solid #000;border-radius:999px;background:#fff;font-weight:700}.tab.on{background:var(--y)}
.chk{display:flex;align-items:center;gap:8px;height:42px;font-weight:650}
.note{margin-bottom:16px;padding:12px 16px;border:2px solid #000;border-radius:10px;background:var(--ys);font-size:14px}
.top{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin:2px 2px 10px}.count{font-size:22px;font-weight:800}.count small{font-size:14px;font-weight:500;color:var(--m)}
.btn{height:42px;padding:0 18px;border-radius:999px;border:2px solid #000;background:var(--y);font-weight:700}.btn:hover{background:#000;color:var(--y)}
.res{border:2px solid #000;border-radius:14px;overflow-x:auto;background:#fff}
table{width:100%;border-collapse:collapse;min-width:1180px}
th{position:sticky;top:0;text-align:left;padding:11px 12px;background:#000;color:#fff;font-size:13px;white-space:nowrap}
td{padding:11px 12px;border-bottom:1px solid var(--l);vertical-align:top;font-size:14px}tr:hover td{background:var(--yt)}tr:last-child td{border-bottom:0}
.sc{display:inline-block;min-width:42px;text-align:center;padding:3px 9px;border-radius:999px;background:#000;color:var(--y);font-weight:800}
.nm{font-weight:700;font-size:15px}.sub{color:var(--m);font-size:12.5px;margin-top:2px}
.call{display:inline-flex;align-items:center;gap:7px;height:34px;padding:0 13px;border-radius:999px;background:var(--y);border:2px solid #000;text-decoration:none;color:#000;font-weight:750;white-space:nowrap}
.call:hover{background:#000;color:var(--y)}.call.s{background:#fff;border-style:dashed;color:var(--m)}
.cp{height:30px;margin-left:6px;padding:0 10px;border-radius:999px;border:1.5px solid #bdbdbd;background:#fff;font-size:12.5px;font-weight:650}.cp:hover{border-color:#000;background:var(--yt)}
.chip{display:inline-block;padding:2px 9px;border-radius:999px;background:#f2f2f2;font-size:12.5px;font-weight:650;white-space:nowrap;margin:0 4px 4px 0}.chip.y{background:var(--y)}.chip.k{background:#000;color:#fff}.chip.d{background:var(--ys);border:1.5px dashed #000}
.price{font-weight:800;font-size:16px}a.open{font-weight:700;color:#000;text-decoration:underline;text-decoration-color:var(--y);text-decoration-thickness:3px;text-underline-offset:3px;white-space:nowrap}
.fit{font-size:12.5px;color:var(--m)}details summary{cursor:pointer;color:#000;font-weight:650;font-size:12.5px}
.empty{text-align:center;padding:50px 20px;color:var(--m)}
#lock{max-width:440px;margin:12vh auto;padding:28px}#lock h2{margin:0 0 6px;font-size:22px}#lock p{margin:0 0 16px;color:var(--m)}
#lock input{width:100%;height:46px;border:2px solid #000;border-radius:10px;padding:0 14px;margin-bottom:12px;font-size:16px}#lock .btn{width:100%;height:46px}#err{color:#b00020;font-weight:650;margin-bottom:10px}
@media(max-width:820px){table{min-width:0}thead{display:none}table,tbody{display:block}tr{display:grid;grid-template-columns:1fr 1fr;gap:5px 12px;padding:14px;margin:0 0 12px;border:2px solid #000;border-radius:14px;background:#fff;box-shadow:3px 3px 0 var(--y)}
 td{display:block;padding:0;border:0}td.w{grid-column:1/-1}td[data-l]::before{content:attr(data-l);display:block;font-size:11.5px;font-weight:700;color:var(--m)}.res{border:0;overflow:visible;background:none}tr:hover td{background:none}
 .bar input[type=search],.bar select{max-width:none;width:100%}.bar>div{flex:1 1 150px}}
</style></head><body>
<div id="lock" class="card" hidden><h2>Daily inventory</h2><p>Enter the password to open today's report.</p><div id="err"></div>
<input type="password" id="pw" placeholder="Password" autocomplete="current-password"><label style="display:flex;gap:8px;align-items:center;margin-bottom:12px;font-size:14px"><input type="checkbox" id="keep" style="width:auto;height:auto;margin:0"> Keep me signed in on this device</label><button class="btn" id="go">Open report</button></div>
<div id="app" hidden>
<header class="hero"><h1><span>Daily</span> inventory</h1><p id="sub"></p><div class="stats" id="stats"></div></header>
<div class="wrap"><div id="notes"></div>
<div class="card bar">
 <div><label>Show</label><div class="tabs"><button class="tab on" data-k="">All</button><button class="tab" data-k="sale">Sale</button><button class="tab" data-k="rent">Rent</button></div></div>
 <div><label for="ms">Minimum match</label><select id="ms"><option value="0">Any</option><option value="70" selected>70 and above</option><option value="85">85 and above</option><option value="95">95 and above</option></select></div>
 <div><label for="mx">Flats that fit a listing</label><select id="mx"><option value="0">Any number</option><option value="3">3 or fewer</option><option value="10">10 or fewer</option><option value="25">25 or fewer</option></select></div>
 <div><label for="sc">Society</label><select id="sc"><option value="">All societies</option></select></div>
 <div><label for="so">Sort by</label><select id="so"><option value="few">Fewest flats to call first</option><option value="score">Best match score</option><option value="new">New today first</option><option value="pa">Price, low to high</option><option value="pd">Price, high to low</option></select></div>
 <div><label for="q">Search</label><input type="search" id="q" placeholder="Owner, phone, flat, society"></div>
 <label class="chk"><input type="checkbox" id="nw"> New today only</label></div>
<div class="top"><div class="count"><span id="cnt"></span> <small id="cnt2"></small></div><button class="btn" id="csv">Download these rows as CSV</button></div>
<div class="res"><table><thead><tr><th>Match</th><th>Owner</th><th>Phone</th><th>Listing</th><th>BHK</th><th>Size</th><th>Floor</th><th>Asking price</th><th>Posted</th><th>How it fits</th><th></th></tr></thead><tbody id="body"></tbody></table><div class="empty" id="empty" hidden>No rows match these filters.</div></div>
<div id="sen" style="height:1px"></div></div></div>
<script id="enc" type="text/plain">__ENC__</script><script id="d" type="application/json">__DATA__</script>
<script>(function(){var $=function(i){return document.getElementById(i)},R=[],kind='',cur=[],shown=0,B=80;
function e(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function fp(p){var d=p.replace(/\D/g,'');return /^[6-9]\d{9}$/.test(d)?d.slice(0,5)+' '+d.slice(5):p}
function tel(p){var d=p.replace(/\D/g,'');return 'tel:'+(d.length>10&&d[0]!=='0'?'+'+d:d)}
function boot(D){R=D.rows;$('lock').hidden=true;$('app').hidden=false;$('sub').textContent='Owners in your master directory who look like they have listed a flat on 99acres. '+D.date;
 $('stats').innerHTML=[['Sale listings',D.stats.sale],['Rent listings',D.stats.rent],['New today',D.stats.new],['Owner matches',R.length],['Scanned on 99acres',D.stats.scanned]].map(function(x){return '<div class="stat"><strong>'+x[1]+'</strong>'+x[0]+'</div>'}).join('');
 $('notes').innerHTML=D.notes.map(function(n){return '<div class="note">'+e(n)+'</div>'}).join('');
 var c={};R.forEach(function(r){c[r.society]=(c[r.society]||0)+1});$('sc').innerHTML='<option value="">All societies</option>'+Object.keys(c).sort().map(function(s){return '<option value="'+e(s)+'">'+e(s)+' ('+c[s]+')</option>'}).join('');render()}
function row(r){var up='';if(r.new)up+='<span class="chip y">NEW</span>';if(r.pc<0)up+='<span class="chip y">Price dropped from '+e(r.prev)+'</span>';if(r.pc>0)up+='<span class="chip">Price raised from '+e(r.prev)+'</span>';
 var own=(r.sus?'<span class="call s" title="This number looks wrong. Check it before dialling.">'+fp(r.phone)+' ?</span>':'<a class="call" href="'+tel(r.phone)+'">'+fp(r.phone)+'</a>')+'<button class="cp" data-p="'+e(r.phone)+'">Copy</button>';
 return '<tr><td data-l="Match"><span class="sc">'+r.score+'</span></td>'+
 '<td class="w" data-l="Owner"><div class="nm">'+e(r.owner)+'</div><div class="sub">'+e(r.society)+' &middot; '+(r.otower&&r.unit.indexOf(r.otower)!==0?e(r.otower)+' &middot; ':'')+e(r.unit)+(r.note?' &middot; call note: '+e(r.note):'')+'</div></td>'+
 '<td class="w" data-l="Phone">'+(r.phone?own:'<span class="sub">No number on file</span>')+'</td>'+
 '<td class="w" data-l="Listing">'+up+'<span class="chip '+(r.kind==='rent'?'k':'')+'">'+(r.kind==='rent'?'For rent':'For sale')+'</span><div class="sub">'+e(r.title)+'</div></td>'+
 '<td data-l="BHK">'+(r.bhk?'<span class="chip k">'+r.bhk+' BHK</span>':'-')+'</td><td data-l="Size">'+(r.area?r.area.toLocaleString('en-IN')+' sq ft':'-')+'</td>'+
 '<td data-l="Floor">'+(r.floor==null?'-':(r.floor===0?'Ground':r.floor)+(r.total?' of '+r.total:''))+'</td>'+
 '<td data-l="Asking price"><div class="price">'+e(r.price_text)+'</div><div class="sub">'+e(r.psf)+'</div></td>'+
 '<td data-l="Posted"><span class="chip '+(r.by==='owner'?'k':'d')+'">'+(r.by?'by '+r.by:'poster not shown')+'</span>'+(r.posted?'<div class="sub">'+e(r.posted)+'</div>':'')+(r.furn?'<div class="sub">'+e(r.furn)+'</div>':'')+'</td>'+
 '<td class="w" data-l="How it fits"><div class="fit">One of '+r.n+(r.n===1?' flat':' flats')+' that fit this listing</div><details><summary>Why</summary><div class="fit">'+e(r.why)+'</div></details></td>'+
 '<td class="w">'+(r.url?'<a class="open" href="'+e(r.url)+'" target="_blank" rel="noopener">Open on 99acres</a>':'')+'</td></tr>'}
function render(){var ms=+$('ms').value,mx=+$('mx').value,sc=$('sc').value,q=$('q').value.toLowerCase().trim(),nw=$('nw').checked,so=$('so').value;
 cur=R.filter(function(r){return(!kind||r.kind===kind)&&r.score>=ms&&(!mx||r.n<=mx)&&(!sc||r.society===sc)&&(!nw||r.new)&&(!q||(r.owner+' '+r.phone+' '+r.unit+' '+r.society+' '+r.title).toLowerCase().indexOf(q)>=0)});
 cur.sort(function(a,b){if(so==='score')return(b.score-a.score)||(a.n-b.n);if(so==='new')return(b.new-a.new)||(b.score-a.score);if(so==='pa')return(a.price||1e18)-(b.price||1e18)||(b.score-a.score);if(so==='pd')return(b.price||0)-(a.price||0)||(b.score-a.score);return(a.n-b.n)||(b.score-a.score)});
 var ls=new Set(cur.map(function(r){return r.id}));$('cnt').textContent=cur.length.toLocaleString('en-IN')+' owner matches';$('cnt2').textContent='from '+ls.size+' listings';
 $('body').innerHTML='';shown=0;$('empty').hidden=cur.length>0;more()}
function more(){if(shown>=cur.length)return;var end=Math.min(shown+B,cur.length),h='';for(var i=shown;i<end;i++)h+=row(cur[i]);$('body').insertAdjacentHTML('beforeend',h);shown=end;io.unobserve($('sen'));io.observe($('sen'))}
var io=new IntersectionObserver(function(x){if(x[0].isIntersecting)more()},{rootMargin:'700px 0px'});
document.querySelectorAll('.tab').forEach(function(b){b.onclick=function(){document.querySelectorAll('.tab').forEach(function(x){x.classList.remove('on')});b.classList.add('on');kind=b.dataset.k;render()}});
['ms','mx','sc','so','q','nw'].forEach(function(i){$(i).addEventListener('input',function(){clearTimeout(window._t);window._t=setTimeout(render,80)})});
$('body').addEventListener('click',function(ev){var b=ev.target.closest('.cp');if(!b)return;var p=b.dataset.p;function ok(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},1200)}
 if(navigator.clipboard&&window.isSecureContext)navigator.clipboard.writeText(p).then(ok);else{var t=document.createElement('textarea');t.value=p;document.body.appendChild(t);t.select();try{document.execCommand('copy');ok()}catch(x){}document.body.removeChild(t)}});
$('csv').onclick=function(){var Q=function(v){v=v==null?'':String(v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
 var L=['Match,Owner,Phone,Society,Tower,Flat,Call note,Type,Listing,BHK,Size sq ft,Floor,Asking price,Per sq ft,Posted by,Posted,Furnishing,Flats that fit,New today,Why it matches,Link'];
 cur.forEach(function(r){L.push([r.score,r.owner,r.phone,r.society,r.otower,r.unit,r.note,r.kind,r.title,r.bhk,r.area,r.floor,r.price_text,r.psf,r.by,r.posted,r.furn,r.n,r.new?'yes':'',r.why,r.url].map(Q).join(','))});
 var a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+L.join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download='inventory.csv';document.body.appendChild(a);a.click();document.body.removeChild(a)};
async function dec(b64,pw){var raw=Uint8Array.from(atob(b64),function(c){return c.charCodeAt(0)}),salt=raw.slice(0,16),iv=raw.slice(16,28),ct=raw.slice(28);
 var km=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']);
 var key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:salt,iterations:__ITER__,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']);
 var buf=await crypto.subtle.decrypt({name:'AES-GCM',iv:iv},key,ct);return JSON.parse(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).text())}
var enc=$('enc').textContent.trim();
if(!enc){boot(JSON.parse($('d').textContent))}else{$('lock').hidden=false;
 async function tryOpen(pw,silent){try{$('go').disabled=true;$('go').textContent='Opening...';var D=await dec(enc,pw);try{if($('keep').checked)localStorage.setItem('lwpw',pw)}catch(x){}boot(D)}catch(x){if(!silent)$('err').textContent='That password did not work.';$('go').disabled=false;$('go').textContent='Open report'}}
 $('go').onclick=function(){tryOpen($('pw').value,false)};$('pw').addEventListener('keydown',function(ev){if(ev.key==='Enter')$('go').click()});
 try{var s=localStorage.getItem('lwpw');if(s)tryOpen(s,true)}catch(x){}}
})();</script></body></html>'''

def render(payload, password=None):
    if password:
        enc = base64.b64encode(encrypt_bytes(json.dumps(payload, ensure_ascii=False).encode('utf-8'), password)).decode()
        data = '{}'
    else:
        enc, data = '', json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    return PAGE.replace('__ENC__', enc).replace('__DATA__', data).replace('__ITER__', str(ITER))

def write_csv(rows, path):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Match', 'Owner', 'Phone', 'Society', 'Tower', 'Flat', 'Call note', 'Type', 'Listing', 'BHK', 'Size sq ft', 'Floor', 'Asking price', 'Per sq ft',
                    'Posted by', 'Posted', 'Furnishing', 'Flats that fit', 'New today', 'Why it matches', 'Link'])
        for r in sorted(rows, key=lambda r: (r['n'], -r['score'])):
            w.writerow([r['score'], r['owner'], r['phone'], r['society'], r['otower'], r['unit'], r['note'], r['kind'], r['title'], r['bhk'] or '', r['area'] or '',
                        '' if r['floor'] is None else r['floor'], r['price_text'], r['psf'], r['by'] or '', r['posted'] or '', r['furn'] or '', r['n'], 'yes' if r['new'] else '', r['why'], r['url']])

def write_report(listings, notes, scanned, out_html, out_csv, payload_json=None):
    p = build_payload(listings, notes, scanned)
    open(out_html, 'w', encoding='utf-8').write(render(p))
    write_csv(p['rows'], out_csv)
    if payload_json: json.dump(p, open(payload_json, 'w', encoding='utf-8'), ensure_ascii=False)
    return p
