"""weiter.py <bare> <neu11.json> <n> auf|zu: Version n (306..316) im neuen Repository. auf = Branch hochladen und PR n eroeffnen (Nummer wird geprueft); zu = main per Fast-Forward auf den Commit, GitHub markiert den PR als gemergt."""
import json,subprocess,sys,time
G,F,n,was=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4]
R='repos/Rheinwolf/steam-idle-automation'; URL='https://github.com/Rheinwolf/steam-idle-automation.git'
def run(cmd,i=None):
    r=subprocess.run(cmd,input=i,capture_output=True)
    if r.returncode: sys.exit('STOPP '+' '.join(cmd[:6])+'\n'+(r.stderr+r.stdout).decode('utf-8','replace')[-600:])
    return r.stdout.decode('utf-8')
def api(m,p,b=None):
    o=run(['gh','api','-X',m,R+p]+(['--input','-'] if b is not None else []),json.dumps(b).encode() if b is not None else None); return json.loads(o) if o.strip() else None
c=run(['git','-C',G,'rev-list','--reverse','kette']).split(); assert len(c)==316
assert api('GET','')['id']==1514042392
v=f'{n//100}.{n//10%10}.{n%10}'; br='version/'+v; d={x['n']:x for x in json.load(open(F,encoding='utf-8'))}[n]
assert api('GET','/git/ref/heads/main')['object']['sha']==c[n-2],'main steht nicht auf dem Vorgaenger'
if was=='auf':
    last=api('GET','/issues?state=all&per_page=1&sort=created&direction=desc')[0]['number']; assert last==n-1,f'letzte Nummer ist {last}'
    run(['git','-C',G,'push','-q',URL,f'{c[n-1]}:refs/heads/{br}'])
    p=api('POST','/pulls',{'title':d['title'],'body':d['body'],'head':br,'base':'main'}); assert p['number']==n,p['number']
    api('POST',f'/issues/{n}/assignees',{'assignees':['Rheinwolf']}); print(p['html_url'])
else:
    assert api('GET',f'/pulls/{n}')['head']['sha']==c[n-1]
    run(['git','-C',G,'push','-q',URL,f'{c[n-1]}:refs/heads/main'])
    for _ in range(40):
        if api('GET',f'/pulls/{n}')['merged']: break
        time.sleep(2)
    else: sys.exit('STOPP: nicht als gemergt markiert')
    subprocess.run(['git','-C',G,'push','-q',URL,f':refs/heads/{br}'],capture_output=True); print(v,'gemergt',c[n-1])
