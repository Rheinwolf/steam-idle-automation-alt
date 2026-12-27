"""vorbereiten3.py <bare> <privater Schluessel>: dritte Fassung (roh4). Sichert die alten Zeiger unter refs/alt2/, unterschreibt roh4 (306 Commits), prueft alles, setzt main und 305 Tags neu, packt mit Bitmap und misst, wie viel hochgeladen wird. Laedt nichts hoch."""
import subprocess,sys,os
G,key=sys.argv[1:3]; WHO='Rheinwolf <358530610+Rheinwolf@users.noreply.github.com>'
def git(*a,i=None): return subprocess.run(['git','-C',G,*a],input=i,capture_output=True,check=True).stdout.decode('utf-8','replace')
here=os.path.dirname(os.path.abspath(__file__))
for l in git('for-each-ref','--format=%(objectname) %(refname)','refs/tags','refs/heads/main','refs/heads/fertig').splitlines():
    o,r=l.split(' ',1); git('update-ref','refs/alt2/'+r[5:],o)
subprocess.run([sys.executable,os.path.join(here,'sign.py'),G,'roh4','fertig',key,WHO],check=True)
old=git('rev-list','--reverse','roh4').split(); new=git('rev-list','--reverse','fertig').split()
assert len(old)==len(new)==306,(len(old),len(new))
f='--format=%T|%an|%ae|%at|%ct|%B%x00'
assert git('log','--reverse',f,'roh4')==git('log','--reverse',f,'fertig'),'Inhalt, Autor, Zeit oder Text weicht ab'
pub=open(key+'.pub').read().split()
al=os.path.join(here,'allowed'); open(al,'w',newline='\n').write('358530610+Rheinwolf@users.noreply.github.com '+pub[0]+' '+pub[1]+'\n')
sig=git('-c','gpg.format=ssh','-c','gpg.ssh.program=ssh-keygen','-c','gpg.ssh.allowedSignersFile='+al,'log','--format=%G?','fertig').split()
assert sig==['G']*306,{x:sig.count(x) for x in set(sig)}
lines=''.join(f'update refs/tags/v{n//100}.{n//10%10}.{n%10} {c}\n' for n,c in enumerate(new[:305],1))
git('update-ref','--stdin',i=lines.encode()); git('update-ref','refs/heads/main',new[304])
print('OK: 306 Commits unterschrieben und gueltig, 305 Tags, main =',new[304],'v3.0.6 =',new[305])
first=next((n for n in range(305) if git('rev-parse',f'refs/alt2/tags/v{(n+1)//100}.{(n+1)//10%10}.{(n+1)%10}').strip()!=new[n]),None)
print('erster geaenderter Commit:',None if first is None else first+1)
git('repack','-adbq')
i='refs/heads/main\n'+''.join('^'+c+'\n' for c in git('for-each-ref','--format=%(objectname)','refs/alt2/tags').split())
p=subprocess.run(['git','-C',G,'pack-objects','--revs','--thin','--stdout','-q','--delta-base-offset','--use-bitmap-index'],input=i.encode(),capture_output=True,check=True).stdout
print('Upload-Groesse MB:',round(len(p)/1e6,1))
