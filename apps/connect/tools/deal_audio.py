import argparse, datetime as dt, hashlib, json, os, re, subprocess, time, urllib.request
URL = 'https://jaehxbsqmodbbanaulbl.supabase.co/rest/v1/'
KEY = 'sb_publishable_mWTJ89WE7UVVx3f-xswk_Q_FvdYnLNQ'
HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, '..', 'content', 'audio.json'), encoding='utf-8'))
DAILY = json.load(open(os.path.join(HERE, '..', 'content', 'daily.json'), encoding='utf-8'))
VOICE, MAKE = ('bf_emma', 'v1')
COMMON = re.compile('^(?:People|Children|Citizens|Adults|Households|Homes|Families|Women|Girls|Young|Of|Ten-year-olds)\\b')
KEEP = 240
SOUGHT = re.compile('\\b(seeks?|seeking|plans? to|planned|proposes?|proposed|considers?|considering|requests?|in talks)\\b', re.I)

def get(path):
    for i in range(4):
        try:
            r = urllib.request.Request(URL + path, headers={'apikey': KEY})
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))
CUR = [('(?:US\\$|USD)', 'US dollars'), ('(?:€|EUR)', 'euros'), ('(?:£|GBP)', 'pounds'), ('(?:¥|JPY)', 'yen'), ('(?:₹|INR)', 'rupees'), ('(?:A\\$|AUD)', 'Australian dollars'), ('(?:C\\$|CAD)', 'Canadian dollars'), ('(?:RMB|CNY)', 'yuan'), ('CHF', 'Swiss francs'), ('OMR', 'Omani rials'), ('COP', 'Colombian pesos'), ('MXN', 'Mexican pesos'), ('ZAR', 'South African rand'), ('KES', 'Kenyan shillings'), ('KD', 'Kuwaiti dinars'), ('XOF', 'CFA francs'), ('FCFA', 'CFA francs'), ('SEK', 'Swedish kronor'), ('NOK', 'Norwegian kroner'), ('DKK', 'Danish kroner'), ('PLN', 'zlotys'), ('\\$', 'dollars')]
SCALE = {'bn': 'billion', 'b': 'billion', 'm': 'million', 'mn': 'million', 'k': 'thousand', 'tn': 'trillion'}

def say(s):
    s = s.replace('’', "'").replace('–', ' to ').replace('\xa0', ' ')
    for pat, name in CUR:
        s = re.sub(pat + '\\s?(\\d[\\d,]*(?:\\.\\d+)?)(?:\\s?(bn|billion|mn|million|tn|trillion|crore|b|m|k)\\b)?', lambda m: ' '.join((x for x in (m[1].replace(',', ''), SCALE.get(m[2] or '', m[2] or ''), name) if x)), s)
    s = re.sub('~\\s?(?=\\d)', 'about ', s)
    s = re.sub('(\\d)(m|bn)(?= [A-Z])', lambda m: m[1] + ' ' + SCALE[m[2]], s)
    s = re.sub('(\\d),(\\d{3})', '\\1\\2', s).replace('%', ' percent').replace('&', 'and')
    s = re.sub('\\bU\\.?S\\.?(?= )', 'US', s)
    for k, v in C['sound'].items():
        s = re.sub('(?<!\\w)' + re.escape(k) + '(?!\\w)', v, s)
    s = re.sub('\\bA/B\\b', 'A B', s)
    return re.sub('\\b([A-Z]{2,6})(s?)\\b', lambda m: ' '.join(m[1]) + ("'s" if m[2] else ''), s)
ABBR = re.compile('\\b(?:J\\.P|U\\.S|No|Inc|Ltd|Co|St|Mr|Ms|Dr|A\\.Ş|A\\.O|S\\.A|e\\.g|i\\.e|approx)\\.$')

def sentences(t):
    out = []
    for x in re.split('(?<=[.!?])\\s+(?=[A-Z“"€$£¥])', (t or '').strip()):
        if out and ABBR.search(out[-1]):
            out[-1] += ' ' + x
        elif x:
            out.append(x)
    return out

def note_script(n):
    where = n.get('nation') or ''
    lines = sentences(n.get('standfirst'))
    if not lines:
        return None
    first = where + '. ' if where and (not lines[0].startswith(where)) else ''
    ps = [(first + lines[0], lines[0])] + [(x, x) for x in lines[1:]]
    v = sentences(n.get('view'))
    if v:
        ps.append(('Why it matters. ' + v[0], v[0]))
    risk = next((str(b) for a, b in n.get('terms') or [] if a == 'Risk'), None)
    if risk:
        r = sentences(risk)[0].rstrip('.') + '.'
        ps.append(('One caution. ' + r, 'Caution: ' + r))
    un = [u for u in n.get('unstated') or [] if u][:3]
    if un:
        t = ', '.join((x[0].lower() + x[1:] if x[1:2].islower() else x for x in un)) + '.'
        ps.append(('Not yet stated: ' + t, 'Not yet stated: ' + t))
    return ps

def latest_three(notes):
    return [n for n in notes if not SOUGHT.search(n.get('wire_title') or n['title'])][:3]

def nation_script(name, count, latest, gap):
    many = f"{count} deal{('' if count == 1 else 's')}"
    ps = [(f'{name}, in brief. Perfect Nations has {many} in detail since March.', f'{many} in detail since March.'), ('The latest. ' + latest[0] + '.', 'The latest: ' + latest[0] + '.')]
    if len(latest) > 1:
        ps.append(('Before it. ' + latest[1] + '.', 'Before it: ' + latest[1] + '.'))
    if gap:
        ps.append(('The widest gap. ' + gap, 'The widest gap: ' + gap))
    return ps

def of_day(day, what):
    return DAILY[what][(day - dt.date.fromisoformat(DAILY['start'])).days % len(DAILY[what])]

def today_script(day, notes):
    date = f"{day.strftime('%A')}, {day.day} {day.strftime('%B')}"
    hello = f'Welcome. This is Perfect Nations Today, for {date}.'
    brief = of_day(day, 'stories')['brief'].removeprefix('Now, the story. ')
    ps = [(hello, hello), (f'The story of the day. {brief}', f'Today’s story: {brief}')]
    for word, n in zip(('Now, the latest three deals. First', 'Second', 'Third'), latest_three(notes)):
        s = sentences(n['standfirst'])[0]
        ps.append((f"{word}, {n['nation']}. {s}", f"{n['nation']}: {s}"))
    name, mean = C['terms'][day.toordinal() % len(C['terms'])]
    ps.append((f'The term of the day. {name}. {mean}', f'Term of the day: {name}. {mean}'))
    ps.append(('This is Perfect Nations Today.', 'This is Perfect Nations Today.'))
    return (ps, name)

class Maker:

    def __init__(self, a, old):
        self.a, self.old, self.k, self.used = (a, old, None, set())

    def make(self, folder, key, ps):
        spoken = [say(p[0]) for p in ps]
        h = hashlib.sha256(json.dumps([MAKE, VOICE, spoken, [p[1] for p in ps]], ensure_ascii=False).encode()).hexdigest()[:10]
        name = f'{folder}/{key}-{h}.mp3'
        self.used.add(name)
        path = os.path.join(self.a.out, name)
        prev = self.old.get(name)
        if prev and os.path.exists(path):
            return prev
        if self.a.print:
            print('\n' + name)
            [print('  ' + x) for x in spoken]
            return {'file': name, 'seconds': 0, 'cues': []}
        import numpy as np, soundfile as sf
        if not self.k:
            from kokoro_onnx import Kokoro
            self.k = Kokoro(self.a.model, self.a.voices)
        parts, cues, t = ([], [], 0.0)
        for x, (_, show) in zip(spoken, ps):
            w, sr = self.k.create(x, voice=VOICE, speed=1.0, lang='en-gb')
            gap = np.zeros(int(sr * 0.32), dtype=w.dtype)
            cues.append([round(t, 1), show])
            parts += [w, gap]
            t += (len(w) + len(gap)) / sr
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sf.write('/tmp/take.wav', np.concatenate(parts), sr)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/take.wav', '-af', 'loudnorm=I=-17', '-ac', '1', '-ar', '24000', '-b:a', '40k', path], check=True)
        print(f'{name}  {t:.0f} s', flush=True)
        return {'file': name, 'seconds': round(t), 'cues': cues}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True)
    p.add_argument('--model')
    p.add_argument('--voices')
    p.add_argument('--notes', type=int, default=KEEP)
    p.add_argument('--nations', type=int, default=12)
    p.add_argument('--data', help='a saved copy of the answers, for a test')
    p.add_argument('--print', action='store_true')
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ix = os.path.join(a.out, 'index.json')
    was = json.load(open(ix, encoding='utf-8')) if os.path.exists(ix) else {}
    old = {c['file']: c for g in ('deals', 'nations', 'extras') for c in (was.get(g) or {}).values()}
    for x in (was.get('today'), was.get('next')):
        if x:
            old[x['file']] = {k: x[k] for k in ('file', 'seconds', 'cues')}
    if a.data:
        d = json.load(open(a.data, encoding='utf-8'))
    else:
        d = {'notes': get(f'deal_notes_cards?select=no,title,nation,published_on,standfirst,view,terms,unstated,wire_id&order=published_on.desc,no.desc&limit={min(a.notes, KEEP)}'), 'wire': get('capital_wire?select=id,title,nations,published_on,position&order=published_on.desc,position&limit=1000'), 'nations': get('nations?select=slug,name,gap,gap_text')}
    m = Maker(a, old)
    notes = d['notes']
    order = {w['id']: i for i, w in enumerate(d['wire'])}
    one = {}
    for n in sorted(notes, key=lambda n: n['no']):
        one[n.get('wire_id')] = n
    news = sorted([n for w, n in one.items() if w in order], key=lambda n: order[n['wire_id']])
    heads = {w['id']: w.get('title') for w in d['wire']}
    for n in news:
        n['wire_title'] = heads[n['wire_id']]
    out = {'made': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'voice': 'AI voice (Kokoro, British English)', 'deals': {}, 'nations': {}, 'extras': {}}
    for k, ps in C['extras'].items():
        out['extras'][k] = m.make('x', k, [(x['say'], x['show']) for x in ps])
    for s in DAILY['stories']:
        out['extras'][s['key']] = m.make('x', s['key'], [(x.get('say', x['show']), x['show']) for x in s['script']])
    out['daily'] = {k: DAILY[k] for k in ('start', 'stories', 'focus')}
    day = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).date()
    if len(news) >= 3:
        for name, d_ in (('today', day), ('next', day + dt.timedelta(days=1))):
            ps, term = today_script(d_, news)
            out[name] = {**m.make('t', str(d_), ps), 'day': str(d_), 'term': term, 'deals': [n['no'] for n in latest_three(news)], 'story': of_day(d_, 'stories')['key']}
    for n in notes:
        ps = note_script(n)
        if ps:
            out['deals'][str(n['no'])] = m.make('d', n['no'], ps)
    if a.notes < KEEP:
        for no, c in (was.get('deals') or {}).items():
            if no not in out['deals']:
                out['deals'][no] = c
                m.used.add(c['file'])
    count = {}
    for w in d['wire']:
        for x in w.get('nations') or []:
            count[x] = count.get(x, 0) + 1
    by = {n['name']: n for n in d['nations']}
    title = {n['wire_id']: n['title'] for n in notes if n.get('wire_id')}
    ranked = sorted(((k, v) for k, v in count.items() if k in by), key=lambda x: (-x[1], x[0]))
    soon = {of_day(day + dt.timedelta(days=i), 'focus') for i in range(3)}
    for name, c in [x for i, x in enumerate(ranked) if i < a.nations or by[x[0]]['slug'] in soon]:
        latest = [title[w['id']] for w in d['wire'] if name in (w.get('nations') or []) and w['id'] in title][:2]
        g = by[name]
        gap = f"{g['gap']} {COMMON.sub(lambda x: x[0].lower(), g['gap_text'])}" if g.get('gap') and g.get('gap_text') else g.get('gap_text')
        if latest:
            out['nations'][g['slug']] = m.make('n', g['slug'], nation_script(name, c, latest, gap))
    if a.print:
        return
    for f in ('d', 'n', 'x', 't'):
        p_ = os.path.join(a.out, f)
        for x in os.listdir(p_) if os.path.isdir(p_) else []:
            if f'{f}/{x}' not in m.used:
                os.remove(os.path.join(p_, x))
    json.dump(out, open(ix, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(out['deals']), 'deals,', len(out['nations']), 'nations, today', out.get('today', {}).get('day'))
if __name__ == '__main__':
    main()
