import argparse
import json
import os
import re
import sys
import time
import urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://jaehxbsqmodbbanaulbl.supabase.co/rest/v1/rpc/site_snapshot'
WIRE_URL = 'https://jaehxbsqmodbbanaulbl.supabase.co/rest/v1/rpc/site_wire'
STD8 = ['Food', 'Water', 'Shelter', 'Energy', 'Education', 'Health', 'Livelihood', 'Enablers']
ABOUT = {'counts': 'The website’s numbers from the one deal database of Perfect Nations: every deal, the deals of each BASE standard, the most active funders and nations. Counts, never sums. Written every 15 minutes by tools/site_snapshot.py from public.site_snapshot(); do not edit by hand.', 'league': 'Every funder active in two nations or more, ranked by deals in the one deal database: [name, profile slug, type, deals, nations, regions, latest year-month, deals by standard (std), top nations]; the regions (total deals, then [funder index, deals, nations]); every nation [slug, name, blueprint, deals, funders, standards]. Counts, never sums. Written by tools/site_snapshot.py; do not edit.', 'nations': 'For each nation: [deals in the one deal database, lines of its capital instruments register in the database]. Written by tools/site_snapshot.py; do not edit by hand.', 'wire': 'The Perfect Nations Wire from the one deal database (public.site_wire()): every entry as published, with the deal it marks (deal) and its scope (nation, regional or global), newest first. Read by State of Nations. Written by tools/site_snapshot.py; do not edit by hand.'}

def key():
    for p in ('apps/connect/src/lib/supabase.ts', 'apps/connect/tools/deal_audio.py'):
        if os.path.exists(os.path.join(ROOT, p)):
            m = re.search("KEY = '(sb_publishable_[A-Za-z0-9_-]+)'", open(os.path.join(ROOT, p), encoding='utf-8').read())
            if m:
                return m.group(1)
    sys.exit('site_snapshot: the app publishable key was not found')

def ask(url=URL):
    req = urllib.request.Request(url, data=b'{}', method='POST', headers={'apikey': key(), 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))

def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None

def body(d):
    return {k: v for k, v in (d or {}).items() if k not in ('asof', 'about')}

def wait_for_wire(path, minutes):
    old = (read(path) or {}).get('wire')
    end = time.time() + 60 * minutes
    while True:
        try:
            w = ask(WIRE_URL)
            if isinstance(w, list) and w and isinstance(w[0], dict) and ('site_wire' in w[0]):
                w = w[0]['site_wire']
            new = (w or {}).get('wire') if isinstance(w, dict) else None
            if isinstance(new, list) and new != old:
                print('site_snapshot: the deal database holds a new wire (%d entries)' % len(new))
                return
        except Exception as e:
            print('site_snapshot: the wire was not read while waiting (%s)' % e)
        if time.time() + 180 > end:
            print('site_snapshot: no new wire after %d minutes; writing the snapshot as it is' % minutes)
            return
        time.sleep(180)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='site-data')
    ap.add_argument('--from', dest='src', default='')
    ap.add_argument('--wire-from', dest='wsrc', default='')
    ap.add_argument('--allow-drop', action='store_true')
    ap.add_argument('--wait', type=int, default=0)
    a = ap.parse_args()
    if a.wait > 0 and (not a.src):
        wait_for_wire(os.path.join(a.out, 'site', 'wire.json'), a.wait)
    snap = read(a.src) if a.src else ask()
    if isinstance(snap, list) and snap and isinstance(snap[0], dict) and ('site_snapshot' in snap[0]):
        snap = snap[0]['site_snapshot']
    c, lg, nat = (snap.get('counts') or {}, snap.get('league') or {}, snap.get('nations') or {})
    deals, nations, funders = (int(c.get('deals') or 0), int(c.get('nations') or 0), len(lg.get('f') or []))
    if deals < 1000 or nations < 150 or (not funders) or (len(nat) < 150):
        sys.exit('site_snapshot: refused, the answer is not whole (%d deals, %d nations, %d funders, %d nation rows)' % (deals, nations, funders, len(nat)))
    site = os.path.join(a.out, 'site')
    os.makedirs(site, exist_ok=True)
    prev = read(os.path.join(site, 'counts.json'))
    held = bool(prev and (not a.allow_drop) and (deals < 0.98 * int(prev.get('deals') or 0)))
    if held:
        print('::error::site_snapshot: counts held, the total fell from %d to %d deals (more than 2 percent); the wire is still written. Run with --allow-drop once the removal is confirmed.' % (int(prev['deals']), deals))
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
                f.write('held=1\n')
    asof = snap.get('asof') or ''
    files = {'counts': dict(c, v=1), 'league': dict(lg, v=1, std=STD8), 'nations': {'v': 1, 'n': nat}}
    if held:
        files = {}
    try:
        wsnap = read(a.wsrc) if a.wsrc else None if a.src else ask(WIRE_URL)
    except Exception as e:
        wsnap = None
        print('site_snapshot: the wire was not read (%s); wire.json kept as it is' % e)
    if isinstance(wsnap, list) and wsnap and isinstance(wsnap[0], dict) and ('site_wire' in wsnap[0]):
        wsnap = wsnap[0]['site_wire']
    wire = (wsnap or {}).get('wire') if isinstance(wsnap, dict) else None
    if isinstance(wire, list) and len(wire) >= 100:
        files['wire'] = {'v': 1, 'page': 'wire', 'count': len(wire), 'wire': wire}
    elif wsnap is not None:
        print('site_snapshot: the wire was refused (%s entries); wire.json kept as it is' % (len(wire) if isinstance(wire, list) else 'no'))
    changed = []
    for name, data in files.items():
        path = os.path.join(site, name + '.json')
        old = read(path)
        if old is not None and body(old) == body(data):
            continue
        out = {'about': ABOUT[name], 'asof': asof}
        out.update(data)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
            f.write('\n')
        changed.append(name)
    print('site_snapshot: %d deals, %d nations, %d funders; %s' % (deals, nations, funders, 'written: ' + ', '.join(changed) if changed else 'unchanged'))
if __name__ == '__main__':
    main()
