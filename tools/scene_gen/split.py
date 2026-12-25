import json,sys,math;SP=sys.argv[1];n=json.load(open(SP+'/cmd_new.json'));t=open('scene.txt',encoding='utf-8').read();N={}
for w in n:
    o=[]
    for c in n[w]:
        q=c.split()
        if q[0]=='curve':
            R,A=float(q[1]),float(q[2]);L=R*abs(math.radians(A));pts=max(2,int(abs(A)));k=1
            while (L/k/(max(2,int(abs(A)/k))-1))**2/8/R>.05: k+=1
            o+=['curve %s %.6g%s'%(q[1],A/k,' '+q[3] if len(q)>3 else '')]*k
        else: o.append(c)
    N[w]=o;a='\n'.join(n[w]);assert t.count(a)==1,w;t=t.replace(a,'\n'.join(o));print(w,len(n[w]),len(o))
open('scene.txt','w',encoding='utf-8',newline='').write(t);json.dump(N,open(SP+'/cmd_split.json','w'))
