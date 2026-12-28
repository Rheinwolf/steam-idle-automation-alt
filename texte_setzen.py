"""Setzt die Release-Texte aus texte_neu.json (nur Titel + Text, sonst nichts). Fortsetzbar: gleiche werden uebersprungen.
   python texte_setzen.py          nur zeigen
   python texte_setzen.py --los    setzen"""
import json,subprocess,sys,time
from pathlib import Path
R='repos/rheinwolf/steam-idle-automation/releases'
def gh(*a,inp=None):
    p=subprocess.run(['gh','api',*a],input=inp,capture_output=True,text=True,encoding='utf-8')
    if p.returncode: raise SystemExit(f'{a}: {p.stderr}')
    return json.loads(p.stdout)
N=json.loads(Path(__file__).with_name('texte_neu.json').read_text(encoding='utf-8'))
alle={}
for s in range(1,9):
    d=gh(f'{R}?per_page=100&page={s}')
    for x in d: alle[x['tag_name']]=x
    if len(d)<100: break
g=lambda t:t.replace('\r\n','\n').strip()
n=0
Path(__file__).with_name('texte_vorher.json').write_text(json.dumps({t:{'name':alle[t]['name'],'body':alle[t]['body']} for t in N},ensure_ascii=False),encoding='utf-8') if not Path(__file__).with_name('texte_vorher.json').exists() else None
for t,x in N.items():
    a=alle[t]
    if g(a['body'])==g(x['body']) and a['name']==x['name']: continue
    n+=1
    if '--los' in sys.argv:
        y=gh('-X','PATCH',f"{R}/{a['id']}",'--input','-',inp=json.dumps({'name':x['name'],'body':x['body']}))
        assert g(y['body'])==g(x['body']) and y['tag_name']==t and y['prerelease']==a['prerelease'] and y['created_at']==a['created_at'],t
        print(t,'gesetzt',flush=True); time.sleep(1)
print(n,'geaendert' if '--los' in sys.argv else 'zu aendern','von',len(N))
