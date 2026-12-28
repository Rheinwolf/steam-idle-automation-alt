"""deployments_neu.py [--los] [bis]: legt alle Deployments ab v0.0.1 aufsteigend neu an. Fortsetzbar (deployments_neu.json).
Ohne --los wird nur gezaehlt. Erst starten, wenn KEIN Lauf "Release and package" mehr aktiv ist. Laeuft am PC (gh als Rheinwolf)."""
import json, os, re, subprocess, sys, time
R = 'repos/Rheinwolf/steam-idle-automation'; F = 'deployments_neu.json'; LOS = '--los' in sys.argv
BIS = int(next((a for a in sys.argv[1:] if a.isdigit()), 317))
NOTIZ = {'v0.1.0': 'source code only'}      # die Programmdateien liessen sich nie bauen
num = lambda n: f'v{n//100}.{n//10%10}.{n%10}'
def gh(*a, body=None):
    for t in (0, 15, 60, 300, 900, 1800):      # Grenzen von GitHub: warten statt abbrechen
        time.sleep(t)
        r = subprocess.run(['gh', 'api', *a] + (['--input', '-'] if body else []), input=json.dumps(body).encode() if body else None, capture_output=True)
        if r.returncode == 0: return json.loads(r.stdout or b'null')
        e = (r.stderr + r.stdout).decode(errors='replace')
        if '404' in e and 'DELETE' in a: return None
        print('  warte:', e.strip()[-160:], flush=True)
    raise SystemExit('GitHub antwortet nicht: ' + e[-300:])
def alle():
    out = []; p = 1
    while True:
        b = gh(f'{R}/deployments?per_page=100&page={p}'); out += b; p += 1
        if len(b) < 100: return out
def zeigen(ds):
    ds = sorted(ds, key=lambda d: d['id']); refs = [d['ref'] for d in ds]; soll = [num(n) for n in range(1, BIS + 1)]
    print(len(ds), 'Deployments, doppelt', sorted({r for r in refs if refs.count(r) > 1}), 'fremd', sorted(set(refs) - set(soll)),
          'fehlt', [v for v in soll if v not in refs][:10], 'Reihenfolge stimmt', refs == soll, flush=True)
    return refs == soll
tags = {r['ref'].split('/')[-1] for r in gh(f'{R}/git/matching-refs/tags/v')}
assert all(num(n) in tags for n in range(1, BIS + 1)), 'ein Tag fehlt'
da = alle()
if zeigen(da) or not LOS: sys.exit()
akt = [r for s in ('in_progress', 'queued', 'waiting', 'pending') for r in gh(f'{R}/actions/runs?status={s}&per_page=100')['workflow_runs']
       if r['name'] in ('Release and package', 'Count the versions') and r['id'] not in (52172876428, 52172878802)]
assert not akt, f'es laeuft noch etwas: {[(r["name"], r["head_branch"]) for r in akt]}'
st = json.load(open(F)) if os.path.exists(F) else {'weg': [d['id'] for d in da], 'neu': {}}
def sichern(): json.dump(st, open(F, 'w'))
sichern()
for i in list(st['weg']):
    gh(f'{R}/deployments/{i}/statuses', '--method', 'POST', body={'state': 'inactive'}); gh(f'{R}/deployments/{i}', '--method', 'DELETE')
    st['weg'].remove(i); sichern(); time.sleep(1)
    if len(st['weg']) % 50 == 0: print('noch zu loeschen', len(st['weg']), flush=True)
for n in range(1, BIS + 1):
    v = num(n)
    if st['neu'].get(v) == 'ok': continue
    text = f'Steam Idle Automation {v}' + (f' – {NOTIZ[v]}' if v in NOTIZ else '')
    i = st['neu'].get(v)
    if not i:
        i = gh(f'{R}/deployments', '--method', 'POST', body={'ref': v, 'environment': 'release', 'description': text, 'task': 'deploy', 'auto_merge': False,
            'required_contexts': [], 'production_environment': False, 'transient_environment': False, 'payload': {'version': v[1:]}})['id']
        st['neu'][v] = i; sichern()
    gh(f'{R}/deployments/{i}/statuses', '--method', 'POST', body={'state': 'success', 'description': text, 'auto_inactive': True,
        'environment_url': f'https://github.com/Rheinwolf/steam-idle-automation/releases/tag/{v}'})
    st['neu'][v] = 'ok'; sichern(); time.sleep(1)
    if n % 50 == 0: print('angelegt bis', v, flush=True)
zeigen(alle())
