exec(open(__file__.replace('depot.py','sc.py'),encoding='utf-8').read())
Lx='沿線/';rng=np.random.default_rng(8)
D=json.load(open(SP+'/dep.json',encoding='utf-8'))['elements'];J=json.load(open(SP+'/stq.json',encoding='utf-8'))['elements']
M=np.vstack([F['out'],F['in']])[:,[0,2]]
O=['#北投機廠(世界座標子場景):側線、廠房、行政大樓、停放列車、圍牆','#資料來源: © OpenStreetMap contributors (ODbL)']
def xy(e): return np.array([W(q['lat'],q['lon']) for q in e['geometry']])
def near(p): return np.hypot(M[:,0]-p[0],M[:,1]-p[1]).min()
def ins(P,x,z):
    c=False
    for (a,b),(d,e) in zip(P,np.roll(P,1,0)):
        if (b>z)!=(e>z) and x<(d-a)*(z-b)/(e-b)+a: c=not c
    return c
land=xy(next(e for e in D if e['id']==770978354))[:-1]
def box(p,q,w,y,h,tex,uv,ext=0.):
    L=math.hypot(*(q-p));return 'building %.2f %.3f %.2f 0 %.2f 0 %g %.2f %g %s%s %s'%(*np.insert((p+q)/2,1,y),math.degrees(math.atan2(*(q-p))),w,L+ext,h,Lx,tex,uv)
# 廠房(先算,側線在室內不必畫)
sheds=[e for e in D if e.get('tags',{}).get('building')=='depot' and e.get('geometry')]
SH=[xy(e)[:-1] for e in sheds]
def rects(P):
    d=np.roll(P,-1,0)-P;i=np.hypot(*d.T).argmax();a=math.atan2(*d[i]);u=np.array([math.sin(a),math.cos(a)]);v=np.array([math.cos(a),-math.sin(a)])
    Q=np.c_[P@v,P@u];t=[]
    for z in sorted(Q[:,1]):
        if not t or z-t[-1]>4: t.append(z)
    R=[]
    for z0,z1 in zip(t,t[1:]):
        m=(z0+z1)/2;X=[]
        for (x1,y1),(x2,y2) in zip(Q,np.roll(Q,-1,0)):
            if (y1>m)!=(y2>m): X.append(x1+(m-y1)/(y2-y1)*(x2-x1))
        X.sort()
        for a0,a1 in zip(X[::2],X[1::2]):
            if a1-a0>3: R.append((a0,a1,z0,z1))
    return a,u,v,R
O.append('#地面(道碴)')
g=40
for x in np.arange(land[:,0].min(),land[:,0].max(),g):
    for z in np.arange(land[:,1].min(),land[:,1].max(),g):
        c=np.array((x+g/2,z+g/2));k=sum(ins(land,c[0]+a,c[1]+b) for a in(-15,0,15) for b in(-15,0,15))
        if k>=6 and near(c)>32: O.append(f'building {c[0]:.1f} -1.35 {c[1]:.1f} 0 0 0 {g} {g} 1 沿線/道碴.png 0 0 0 2 24 18')
O.append('#側線');yard=[];n=0
for e in J:
    t=e.get('tags',{})
    if t.get('railway')!='subway' or t.get('service') not in('yard','crossover') or t.get('bridge') or not e.get('geometry'): continue
    P=xy(e)
    if rel(P.mean(0))[0]<560 or rel(P.mean(0))[0]>2500: continue
    # 簡化折線
    K=[0]
    for i in range(1,len(P)-1):
        a,b=P[K[-1]],P[i+1];d=b-a;m=max(abs(np.cross(d,P[j]-a))/max(np.hypot(*d),1e-6) for j in range(K[-1]+1,i+1))
        if m>.25: K.append(i)
    K.append(len(P)-1);n+=1
    for i,j in zip(K,K[1:]):
        p,q=P[i],P[j];L=math.hypot(*(q-p));N=max(1,math.ceil(L/60));T=np.linspace(0,1,N*6+1);ok=[]
        for a,b in zip(T,T[1:]):
            c=p+(q-p)*(a+b)/2;ok.append(near(c)>3.3 and not any(ins(S,*c) for S in SH))
        k=0
        while k<len(ok):
            if ok[k]:
                m=k
                while m<len(ok) and ok[m]: m+=1
                a,b=p+(q-p)*T[k],p+(q-p)*T[m]
                if math.hypot(*(b-a))>1.5: O.append(box(a,b,3.4,-.7,.4+.0035*(len(yard)%14),'側線.png','0 0 0 2 4 %.2f'%(3*math.hypot(*(b-a))/5),.5));yard.append((a,b))
                k=m
            else: k+=1
print('側線',n,'段',len(yard))
O.append('#廠房')
for e,P in zip(sheds,SH):
    a,u,v,R=rects(P);A=sum((r[1]-r[0])*(r[3]-r[2]) for r in R);h=11 if A>5000 else 7;ry=math.degrees(a)
    for x0,x1,z0,z1 in R:
        w,l=x1-x0,z1-z0;c=v*(x0+x1)/2+u*(z0+z1)/2
        O.append(f'building {c[0]:.2f} -.4 {c[1]:.2f} 0 {ry:.2f} 0 {w:.1f} {l:.1f} {h} 沿線/廠房牆.png 0 0 0 2 {4*max(1,round(max(w,l)/28))} 3')
        # 鋸齒狀:一跨約 22 公尺的矮斜屋頂
        k=max(1,round(w/22));s=w/k
        for i in range(k):
            q=c+v*(-w/2+s*(i+.5))
            for sg in(-1,1):
                m=q+v*sg*s/4;t=math.degrees(math.atan2(1.8,s/2));O.append(f'building {m[0]:.2f} {h-.4+.75:.2f} {m[1]:.2f} 0 {ry:.2f} {sg*t:.2f} {math.hypot(s/2,1.8)+.3:.2f} {l+1:.1f} .25 沿線/廠房屋頂.png 0 0 0 2 4 {3*max(1,round(l/10))}')
O.append('#行政大樓、宿舍')
for e in D:
    t=e.get('tags',{})
    if t.get('building') in('office','dormitory','service') and e.get('geometry') and 1000<rel(xy(e).mean(0))[0]<2560:
        a,u,v,R=rects(xy(e)[:-1]);f=int(t.get('building:levels',5 if t['building']=='office' else 4 if t['building']=='dormitory' else 1));tx={'office':'辦公_灰','dormitory':'公寓_米白','service':'車站外牆'}[t['building']]
        O.append('#%s %d樓'%(t.get('name','辦公樓').replace(' ',''),f))
        for x0,x1,z0,z1 in R:
            c=v*(x0+x1)/2+u*(z0+z1)/2;w,l=x1-x0,z1-z0;H=3.4*f+(2 if f==1 else 0)
            O.append(f'building {c[0]:.2f} -.4 {c[1]:.2f} 0 {math.degrees(a):.2f} 0 {w:.1f} {l:.1f} {H:.1f} 沿線/{tx}.png 0 0 0 2 {4*max(1,round(max(w,l)/9))} {3*f}');O.append(f'building {c[0]:.2f} {H-.4:.2f} {c[1]:.2f} 0 {math.degrees(a):.2f} 0 {w+.3:.1f} {l+.3:.1f} .8 沿線/屋頂.png 0 0 0 2 {4*max(1,round(l/14))} 3')
O.append('#停放列車');used=[];k=0
for a,b in sorted(yard,key=lambda s:-math.hypot(*(s[1]-s[0]))):
    L=math.hypot(*(b-a));d=(b-a)/L;nc=min(6,int((L-6)/23.6))
    if nc<2 or k>=8: continue
    pos=[a+d*(3+23.6*(i+.5)) for i in range(nc)]
    if any(near(p)<7 for p in pos) or any(np.hypot(*(p-q))<15 and abs(np.cross(d,p-q))<4.2 for p in pos for q in used): continue
    k+=1;used+=pos
    for p in pos: O.append(box(p-d*11.4,p+d*11.4,3.1,.55,3.1,'列車.png','0 0 0 2 1 1'));O.append(box(p-d*9,p+d*9,2.4,-.25,.8,'混凝土長面.jpg','0 0 0 2 .5 .3'))
print('列車',k)
O.append('#圍牆(鐵柵,只在平原側)')
bl=[P for P in SH]
for p,q in zip(land,np.roll(land,-1,0)):
    L=math.hypot(*(q-p));N=max(1,round(L/12))
    for a,b in zip(np.linspace(0,1,N+1),np.linspace(0,1,N+1)[1:]):
        c=p+(q-p)*(a+b)/2;s,l=rel(c)
        t=M[np.hypot(M[:,0]-c[0],M[:,1]-c[1]).argmin()]-c;t/=np.hypot(*t)
        if not ins(land,*(c+t*3)): continue           # 面向正線的一側沒有圍牆(2024 年車窗影片)
        if near(c)<9 or near(p+(q-p)*a)<6 or near(p+(q-p)*b)<6 or 1170<s<1340 and abs(l)<26 or 2620<s: continue
        if any(ins(S,*c) for S in SH) or any(abs(np.cross((y-x)/np.hypot(*(y-x)),c-x))<3 and 0<(c-x)@(y-x)/((y-x)@(y-x))<1 for x,y in yard): continue
        O.append(box(p+(q-p)*a,p+(q-p)*b,.04,-.5,2.4,'鐵柵.png','0 0 0 2 %.2f 3'%(L/N)))
open('北投機廠.txt','w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print(len(O))
