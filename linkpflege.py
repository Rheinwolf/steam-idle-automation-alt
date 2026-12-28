"""Mac-/iPhone-Links im Release-Text passend zu den Dateien: fehlt die Datei, steht dort "later"; ist sie da, ein Link.
   mac-files.yml macht aus "later" spaeter selbst wieder Links. Aendert nur den Text.
   python linkpflege.py          nur zeigen
   python linkpflege.py --los    setzen (fortsetzbar)"""
import json,re,subprocess,sys,time
R='repos/rheinwolf/steam-idle-automation/releases'; B='https://github.com/Rheinwolf/steam-idle-automation/releases/download/'
def gh(*a,inp=None):
    p=subprocess.run(['gh','api',*a],input=inp,capture_output=True,text=True,encoding='utf-8')
    if p.returncode: raise SystemExit(f'{a}: {p.stderr}')
    return json.loads(p.stdout)
SPAET=('macOS-Setup.dmg','macOS-Portable.zip','iOS-unsigned.ipa')
def neu(x):
    t=x['tag_name']; pre=f'SteamIdleAutomation-{t}-'; have={a['name'] for a in x['assets']}; b=x['body'].replace('\r\n','\n')
    url=lambda n:f'{B}{t}/{pre}{n}'
    for n in SPAET:
        if pre+n in have: b=re.sub(r'<kbd>⏳ ([^<]*) \(later\)</kbd><!-- '+re.escape(n)+' -->',lambda m:f'<a href="{url(n)}">{m[1]}</a>',b)
        else:
            k=lambda m:f'<kbd>⏳ {m[1]} (later)</kbd><!-- {n} -->'
            b=re.sub(r'\[<kbd>⬇️ ([^<]*)</kbd>\]\('+re.escape(url(n))+r'\)',k,b); b=re.sub(r'<a href="'+re.escape(url(n))+r'">([^<]*)</a>',k,b)
    return b
alle=[];s=1
while True:
    d=gh(f'{R}?per_page=100&page={s}'); alle+=d; s+=1
    if len(d)<100: break
z=0
for x in alle:
    if x['prerelease'] or neu(x)==x['body'].replace('\r\n','\n'): continue
    z+=1
    if '--los' in sys.argv:
        x=gh(f"{R}/{x['id']}"); b=neu(x)
        y=gh('-X','PATCH',f"{R}/{x['id']}",'--input','-',inp=json.dumps({'body':b}))
        assert y['tag_name']==x['tag_name'] and y['name']==x['name'] and y['prerelease']==x['prerelease'] and y['created_at']==x['created_at']
        print(x['tag_name'],'gesetzt',flush=True); time.sleep(1)
print(z,'geaendert' if '--los' in sys.argv else 'zu aendern','von',len(alle))
