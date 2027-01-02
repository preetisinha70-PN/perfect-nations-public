import argparse, hashlib, html, json, os, re, shutil, time, urllib.request
from PIL import Image, ImageDraw, ImageFont
URL = 'https://jaehxbsqmodbbanaulbl.supabase.co/rest/v1/'
KEY = 'sb_publishable_mWTJ89WE7UVVx3f-xswk_Q_FvdYnLNQ'
HERE = os.path.dirname(os.path.abspath(__file__))
APP = 'https://app.perfectnations.com'
MAKE = 'v2'
EARTH, LAGOON, IVORY, GOLD = ('#0B3D45', '#0F4C5C', '#F4ECD8', '#E3C258')
STD = {'Food': '#5E7D2B', 'Water': '#1F6FA3', 'Shelter': '#A4532C', 'Energy': '#B26B00', 'Education': '#5B4B9A', 'Health': '#B03A4E', 'Livelihood': '#0E7C6B', 'Transport': '#5A6470', 'Enablers': '#5A6470'}
W, H = (1200, 630)

def call(path, body=None):
    for i in range(4):
        try:
            r = urllib.request.Request(URL + path, headers={'apikey': KEY, 'Content-Type': 'application/json'}, data=json.dumps(body).encode() if body is not None else None)
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))

def fetch():
    out = []
    while True:
        rows = call('wire_cards?select=id,title,figure,nations,region,place,deal_type,standard&order=position&limit=500&offset=%d' % len(out))
        out += rows
        if len(rows) < 500:
            break
    by = {c['id']: c for c in out}
    ids = list(by)
    for i in range(0, len(ids), 40):
        some = ids[i:i + 40]
        for t in call('rpc/deal_texts', {'p_ids': some, 'p_langs': ['en']}):
            if t.get('title'):
                by[t['wire_id']]['title'] = t['title']
        for n in call('deal_notes_cards?select=no,wire_id,title,figure&order=no&wire_id=in.(%s)' % ','.join(some)):
            c = by[n['wire_id']]
            c['title'], c['figure'] = (n.get('title') or c['title'], n.get('figure') or c.get('figure'))
    return out

def font(size):
    return ImageFont.truetype(os.path.join(HERE, '..', 'public', 'legal', 'BarlowCondensed_700Bold.ttf'), size)

def wrap(d, text, f, width):
    lines, line = ([], '')
    for word in text.split():
        t = (line + ' ' + word).strip()
        if line and d.textlength(t, font=f) > width:
            lines.append(line)
            line = word
        else:
            line = t
    return lines + [line] if line else lines

def where(c):
    n = c.get('nations') or []
    return ', '.join(n[:3]) + (' +%d' % (len(n) - 3) if len(n) > 3 else '') if n else c.get('region') or ''

def picture(c, path, logo):
    im = Image.new('RGB', (W, H), LAGOON)
    d = ImageDraw.Draw(im)
    s = c.get('standard') or ''
    col = STD.get(s) or STD.get(s.rstrip('s')) or GOLD
    x0, width, mid = ((W - H) // 2, H - 90, W // 2)
    d.rectangle((x0, 0, x0 + H, H), fill=EARTH)
    d.rectangle((0, 0, W, 20), fill=col)
    line = lambda y, t, size, fill: d.text((mid - d.textlength(t, font=font(size)) / 2, y), t, font=font(size), fill=fill)
    y = 48
    for t in (where(c), c.get('deal_type')):
        if t:
            k = wrap(d, t.upper(), font(30), width)
            line(y, k[0] + ('' if len(k) == 1 else ' ...'), 30, IVORY)
            y += 38
    fig, foot = ((c.get('figure') or '').replace('₹', 'Rs ').replace('₦', 'NGN '), H - 104)
    fs = 0
    if fig:
        fs = 118
        while fs > 40 and d.textlength(fig, font=font(fs)) > width:
            fs -= 4
    room = foot - 20 - y - 14 - int(fs * 1.2)
    for size in range(62, 27, -2):
        lines = wrap(d, c['title'].replace('₹', 'Rs ').replace('₦', 'NGN '), font(size), width)
        if len(lines) * size * 1.14 <= room:
            break
    lines = lines[:max(1, int(room // (size * 1.14)))]
    y += 14 + int((room - len(lines) * size * 1.14) / 2)
    if fig:
        line(y, fig, fs, GOLD)
        y += int(fs * 1.2)
    for t in lines:
        line(y, t, size, IVORY)
        y += int(size * 1.14)
    name = 'PERFECT NATIONS'
    x = int(mid - (logo.width + 14 + d.textlength(name, font=font(34))) / 2)
    im.paste(logo, (x, foot), logo)
    d.text((x + logo.width + 14, foot + 15), name, font=font(34), fill=IVORY)
    im.convert('P', palette=Image.Palette.ADAPTIVE, colors=64).save(path, optimize=True)

def short(i):
    return i[:12] if re.fullmatch('[0-9a-f]{32}', i) else i

def page(c, key):
    e = lambda s: html.escape(str(s), quote=True)
    u = '%s/share/%s/' % (APP, short(c['id']))
    facts = ' · '.join((x for x in (c.get('figure'), where(c), c.get('deal_type')) if x))
    desc = facts + '. The facts and the term sheet, on Perfect Nations.' if facts else 'The facts and the term sheet, on Perfect Nations.'
    img = '%scard.png?%s' % (u, key)
    return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%(t)s | Perfect Nations</title><meta name="description" content="%(d)s"><meta name="pn-key" content="%(k)s">\n<meta property="og:type" content="article"><meta property="og:site_name" content="Perfect Nations"><meta property="og:title" content="%(t)s">\n<meta property="og:description" content="%(d)s"><meta property="og:url" content="%(u)s"><meta property="og:image" content="%(i)s">\n<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="%(t)s">\n<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="%(t)s"><meta name="twitter:description" content="%(d)s"><meta name="twitter:image" content="%(i)s">\n<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0B3D45;font:18px sans-serif}a{color:#E3C258}</style>\n</head><body><a href="/deal/%(id)s">%(t)s</a><script>location.replace(\'/deal/%(id)s\')</script></body></html>\n' % {'t': e(c['title']), 'd': e(desc), 'k': key, 'u': e(u), 'i': e(img), 'id': c['id']}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--cards')
    a = p.parse_args()
    cards = json.load(open(a.cards, encoding='utf-8')) if a.cards else fetch()
    cards = [c for c in cards if re.fullmatch('[A-Za-z0-9_-]{6,80}', str(c.get('id') or '')) and c.get('title')]
    if not cards:
        raise SystemExit('No deals were read: nothing is changed.')
    root = os.path.join(a.out, 'share')
    logo = Image.open(os.path.join(HERE, '..', 'assets', 'logo-gold.png')).convert('RGBA')
    logo.thumbnail((72, 72))
    if len({short(c['id']) for c in cards}) != len(cards):
        raise SystemExit('Two deals have the same short address.')
    made = 0
    for c in cards:
        key = hashlib.sha256(json.dumps([MAKE] + [c.get(k) for k in ('title', 'figure', 'nations', 'region', 'deal_type', 'standard')], ensure_ascii=False).encode()).hexdigest()[:12]
        d = os.path.join(root, short(c['id']))
        f = os.path.join(d, 'index.html')
        if os.path.exists(f) and 'name="pn-key" content="%s"' % key in open(f, encoding='utf-8').read():
            continue
        os.makedirs(d, exist_ok=True)
        picture(c, os.path.join(d, 'card.png'), logo)
        open(f, 'w', encoding='utf-8').write(page(c, key))
        if short(c['id']) != c['id']:
            old = os.path.join(root, c['id'])
            shutil.rmtree(old, ignore_errors=True)
            os.makedirs(old)
            open(os.path.join(old, 'index.html'), 'w', encoding='utf-8').write(page(c, key))
        made += 1
    keep, gone = ({short(c['id']) for c in cards} | {c['id'] for c in cards}, 0)
    for n in os.listdir(root) if os.path.isdir(root) else []:
        f = os.path.join(root, n, 'index.html')
        if n not in keep and os.path.exists(f) and ('name="pn-key"' in open(f, encoding='utf-8').read()):
            shutil.rmtree(os.path.join(root, n))
            gone += 1
    json.dump(sorted((short(c['id']) for c in cards)), open(os.path.join(root, 'list.json'), 'w'))
    print('%d deals, %d pages made, %d removed' % (len(cards), made, gone))
if __name__ == '__main__':
    main()
