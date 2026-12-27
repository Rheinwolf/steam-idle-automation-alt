"""prs.py <bare> <neu.json> [bis]: Issue 1 und PRs 2..305 im neuen Repository. Fortsetzbar: beginnt beim naechsten freien Eintrag.
main muss auf dem Commit der letzten fertigen Nummer stehen; jede PR-Nummer wird geprueft, bei Abweichung sofort Schluss."""
import json,subprocess,sys,time
G,F=sys.argv[1:3]; END=int(sys.argv[3]) if len(sys.argv)>3 else 305
R='repos/Rheinwolf/steam-idle-automation'; URL='https://github.com/Rheinwolf/steam-idle-automation.git'
data={x['n']:x for x in json.load(open(F,encoding='utf-8'))}
def run(cmd,i=None):
    for t in (0,20,60,120):
        time.sleep(t); r=subprocess.run(cmd,input=i,capture_output=True)
        if r.returncode==0: return r.stdout.decode('utf-8')
        e=(r.stderr+r.stdout).decode('utf-8','replace')
        # nur Lesen/Pushen/PATCH wiederholen; ein POST koennte trotz Fehler gezaehlt haben
        if 'POST' in cmd and 'rate limit' not in e.lower(): break
    sys.exit('STOPP bei '+' '.join(cmd[:6])+'\n'+e[-600:])
def api(method,path,body=None):
    out=run(['gh','api','-X',method,f'{R}{path}']+(['--input','-'] if body is not None else []),json.dumps(body).encode() if body is not None else None)
    return json.loads(out) if out.strip() else None
def push(*ref): run(['git','-C',G,'push','-q',URL,*ref])
new=subprocess.run(['git','-C',G,'rev-list','--reverse','main'],capture_output=True,check=True).stdout.decode().split()
assert len(new)==305 and api('GET','')['id']==1514042392
assert api('GET','/actions/permissions')['enabled'] is False,'Actions muessen aus sein'
last=api('GET','/issues?state=all&per_page=1&sort=created&direction=desc'); last=last[0]['number'] if last else 0
if last==0:
    d=data[1]; i=api('POST','/issues',{'title':d['title'],'body':d['body'],'assignees':['Rheinwolf']})
    assert i['number']==1,i['number']; api('PATCH','/issues/1',{'state':'closed','state_reason':'completed'}); last=1
for n in range(last,END+1):
    v=f'{n//100}.{n//10%10}.{n%10}'; br='version/'+v; sha=new[n-1]
    if n==1: continue
    if n>last:
        assert api('GET','/git/ref/heads/main')['object']['sha']==new[n-2],f'main steht nicht auf Commit {n-1}'
        push(f'{sha}:refs/heads/{br}'); d=data[n]
        p=api('POST','/pulls',{'title':d['title'],'body':d['body'],'head':br,'base':'main'})
        if p['number']!=n: sys.exit(f"STOPP: PR {p['number']} statt {n}")
        api('POST',f'/issues/{n}/assignees',{'assignees':['Rheinwolf']})
    push(f'{sha}:refs/heads/main')          # Fast-Forward = GitHub markiert als gemergt
    for _ in range(40):
        p=api('GET',f'/pulls/{n}')
        if p['merged']: break
        time.sleep(2)
    else: sys.exit(f'STOPP: PR {n} wurde nicht als gemergt markiert')
    subprocess.run(['git','-C',G,'push','-q',URL,f':refs/heads/{br}'],capture_output=True)
    print(n,v,'gemergt',flush=True); time.sleep(3)
print('FERTIG bis',END)
