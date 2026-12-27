"""vorbereiten.py <bare> <privater Schluessel>: unterschreibt umzug/roh (306 Commits), prueft alles und setzt die 305 Tags. Laedt nichts hoch."""
import subprocess,sys,os
G,key=sys.argv[1:3]; WHO='Rheinwolf <358530610+Rheinwolf@users.noreply.github.com>'
def git(*a,i=None): return subprocess.run(['git','-C',G,*a],input=i,capture_output=True,check=True).stdout.decode('utf-8','replace')
here=os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable,os.path.join(here,'sign.py'),G,'roh','fertig',key,WHO],check=True)
old=git('rev-list','--reverse','roh').split(); new=git('rev-list','--reverse','fertig').split()
assert len(old)==len(new)==306,(len(old),len(new))
f='--format=%T|%an|%ae|%at|%ct|%B%x00'
assert git('log','--reverse',f,'roh')==git('log','--reverse',f,'fertig'),'Inhalt, Autor, Zeit oder Text weicht ab'
pub=open(key+'.pub').read().split()
al=os.path.join(here,'allowed'); open(al,'w',newline='\n').write('358530610+Rheinwolf@users.noreply.github.com '+pub[0]+' '+pub[1]+'\n')
sig=git('-c','gpg.format=ssh','-c','gpg.ssh.program=ssh-keygen','-c','gpg.ssh.allowedSignersFile='+al,'log','--format=%G?','fertig').split()
assert sig==['G']*306,{x:sig.count(x) for x in set(sig)}
lines=''.join(f'create refs/tags/v{n//100}.{n//10%10}.{n%10} {c}\n' for n,c in enumerate(new[:305],1))
git('update-ref','--stdin',i=lines.encode()); git('update-ref','refs/heads/main',new[304])
print('OK: 306 Commits unterschrieben und gueltig, 305 Tags, main =',new[304],'v3.0.6 =',new[305])
