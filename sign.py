"""sign.py <bare> <von-branch> <nach-branch> <privater Schluessel> <"Name <mail>">: unterschreibt jeden Commit neu (SSH), Autor und Zeiten bleiben, Committer wird der Schluesselinhaber."""
import re,subprocess,sys,tempfile,os
G,src,dst,key,who=sys.argv[1:]
def git(*a,i=None): return subprocess.run(['git','-C',G,*a],input=i,capture_output=True,check=True).stdout
new={}
for c in git('rev-list','--reverse','--topo-order',src).decode().split():
    head,_,msg=git('cat-file','commit',c).partition(b'\n\n'); out=[]
    for l in head.split(b'\n'):
        if l.startswith((b'gpgsig',b' ')): continue
        if l.startswith(b'parent '): l=b'parent '+new[l[7:].decode()].encode()
        if l.startswith(b'committer '): l=re.sub(rb'^committer .*? (\d+ [+-]\d{4})$',lambda m:b'committer '+who.encode()+b' '+m[1],l)
        out.append(l)
    raw=b'\n'.join(out)+b'\n\n'+msg
    sig=subprocess.run(['ssh-keygen','-q','-Y','sign','-n','git','-f',key],input=raw,capture_output=True,check=True).stdout.rstrip(b'\n')
    raw=b'\n'.join(out)+b'\ngpgsig-sha256 '+sig.replace(b'\n',b'\n ')+b'\n\n'+msg
    new[c]=git('hash-object','-t','commit','-w','--stdin',i=raw).decode().strip()
git('update-ref','refs/heads/'+dst,new[c]); print(len(new),new[c])
