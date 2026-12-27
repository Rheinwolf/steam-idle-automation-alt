"""releases.py <releases.json> <tag|alle> ...: legt Releases mit Tobias' Konto an (nur fehlende). Der Bau haengt spaeter die Dateien an; GitHub laesst den Bau-Automaten aeltere Staende nicht selbst anlegen."""
import json,subprocess,sys,time
R='repos/Rheinwolf/steam-idle-automation'
def gh(*a,body=None):
    r=subprocess.run(['gh','api',*a]+(['--input','-'] if body else []),input=json.dumps(body).encode() if body else None,capture_output=True)
    return r.returncode,r.stdout.decode('utf-8'),r.stderr.decode('utf-8','replace')
rc,o,e=gh(R); assert rc==0 and json.loads(o)['id']==1514042392,e
for x in json.load(open(sys.argv[1],encoding='utf-8')):
    if 'alle' not in sys.argv[2:] and x['tag'] not in sys.argv[2:]: continue
    if gh(f"{R}/git/ref/tags/{x['tag']}")[0]: sys.exit('STOPP: Tag fehlt '+x['tag'])
    if gh(f"{R}/releases/tags/{x['tag']}")[0]==0: print(x['tag'],'gibt es schon'); continue
    rc,o,e=gh('-X','POST',R+'/releases',body={'tag_name':x['tag'],'name':x['name'],'body':x['body'],'prerelease':x['prerelease'],'make_latest':'false'})
    if rc: sys.exit(f"STOPP bei {x['tag']}: {e[-400:]}")
    print(x['tag'],json.loads(o)['html_url'],flush=True); time.sleep(8)
