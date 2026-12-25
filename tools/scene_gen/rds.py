exec(open(__file__.replace('rds.py','sc.py'),encoding='utf-8').read())
import heapq,re,scene_cli as cli
from PIL import Image,ImageDraw
g_=open(SP+'/gbr.py',encoding='utf-8').read();i=g_.index('def base(');j=g_.index("base(128,128,(186");exec("Lx='沿線/';T='textures/沿線/';rng=np.random.default_rng(3);K='混凝土長面.jpg';k=[0];O=[]\n"+g_[i:j]+g_[g_.index('def beam('):g_.index('# ---- 主橋')])
for n in(2,3):
    w=64*n;im=base(w,192,(74,74,76),6);d=ImageDraw.Draw(im);[d.rectangle((x,0,x+2,191),fill=(226,226,222)) for x in(6,w-9)];[d.rectangle((w*q//n-1,20,w*q//n+1,104),fill=(226,226,222)) for q in range(1,n)];im.save(T+'道路_單向%d.png'%n)
base(128,192,(82,82,84),7).save(T+'巷道.png')
GRID=-.17;H1=7.3;SL=.055
BR=set(map(int,re.findall(r'\d{8,}',g_[g_.index("way([-1338627475]"):g_.index("O.append('#引道與匝道')")])))|{250500239}
GDI=set(map(int,re.findall(r'\((\d{8,}),',g_[g_.index('GD=['):g_.index('gp=[]')])))
E_=json.load(open(SP+'/north.json',encoding='utf-8'))['elements']
KIND={'trunk':5,'primary':5,'secondary':4,'tertiary':3,'trunk_link':4,'primary_link':4,'secondary_link':4,'unclassified':1,'residential':1}
trk=np.vstack([F['out'],F['in']])[:,[0,1,2]]
def td(p): a=np.hypot(trk[:,0]-p[0],trk[:,2]-p[1]);i=a.argmin();return a[i],trk[i,1]
old=[l.split() for l in open('沿線_劍潭至北投.txt',encoding='utf-8') if re.search('道路|柏油',l) and l.startswith('building')]
old=[(float(p[1]),float(p[3]),math.radians(float(p[5])),float(p[7])/2,float(p[8])/2) for p in old if float(p[3])>7000]
def dup(p):
    for x,z,r,w,d in old:
        a,b=p[0]-x,p[1]-z
        if abs(a*math.cos(r)-b*math.sin(r))<w+1 and abs(a*math.sin(r)+b*math.cos(r))<d: return True
    return False
WY=[];adj={};src={}
key=lambda p:(round(p[0],1),round(p[1],1))
for e in E_:
    t=e.get('tags',{});h=t.get('highway')
    if h not in KIND or not e.get('geometry') or e['id'] in BR or t.get('tunnel')=='yes': continue
    P=np.array([W(o['lat'],o['lon']) for o in e['geometry'] if o]);q=[]
    for a,b in zip(P,P[1:]):
        n=max(1,math.ceil(np.hypot(*(b-a))/10));q+=[a+(b-a)*m/n for m in range(n)]
    q=np.array(q+[P[-1]]);lim=230 if KIND[h]>=3 else 130;r=np.array([rel(p) for p in q])
    e_=F['out'][-1];kp=(np.abs(r[:,1])<lim)&(r[:,0]>20)&(r[:,0]<9812)|(np.hypot(q[:,0]-e_[0],q[:,1]-e_[2])<(520 if KIND[h]>=3 else 430))   # 終點周圍放寬
    if not kp.any(): continue
    ow=t.get('oneway')=='yes' or h.endswith('_link')
    try: ln=int(t['lanes'])
    except Exception: ln=(2 if KIND[h]==5 else 1) if ow else 2
    w=3.4*ln+1.2 if KIND[h]>=3 else (6 if not ow else 4.6)
    tex=('匝道' if ln==1 else '道路_單向%d'%min(ln,3)) if ow else ('道路_四線' if ln>=4 else '道路')
    if KIND[h]==1: tex='巷道'
    WY.append(dict(id=e['id'],P=q,r=r,kp=kp,w=w,tex=tex,kd=KIND[h],br=t.get('bridge'),n=t.get('name','')))
    for a,b in zip(q,q[1:]):
        L=float(np.hypot(*(b-a)));adj.setdefault(key(a),[]).append((key(b),L));adj.setdefault(key(b),[]).append((key(a),L))
    sg=np.sign(r[:,1]);x=np.any((np.diff(sg)!=0)&(np.abs(r[:-1,1])<12))
    for p,rr in zip(q,r):
        dd,ty=td(p)
        if x and dd<16 and ty<2 and rr[0]>200: src[key(p)]=H1
        elif t.get('bridge')=='viaduct': src[key(p)]=max(src.get(key(p),0),6.)
        elif t.get('bridge'): src[key(p)]=max(src.get(key(p),0),.7)
Y={};pq=[(-v,a) for a,v in src.items()];heapq.heapify(pq)
while pq:
    v,a=heapq.heappop(pq);v=-v
    if Y.get(a,-9)>=v or v<GRID: continue
    Y[a]=v
    for b,L in adj.get(a,()): 
        n=v-SL*L
        if n>GRID and n>Y.get(b,-9): heapq.heappush(pq,(-n,b))
print('路',len(WY),'抬高結點',len(Y),'跨軌',sum(v==H1 for v in src.values()))
rd=lambda ln:'0 0 0 2 4 %.2f'%(3*ln/9)
ALL=[(w['P'],w['w'],w['id']) for w in WY];AP=np.vstack([p for p,_,_ in ALL]);AW=np.concatenate([[w/2]*len(p) for p,w,_ in ALL]);AI=np.concatenate([[i]*len(p) for p,_,i in ALL]);AY=np.array([Y.get(key(p),GRID) for p in AP])
O+=['#北投至淡水沿線道路(世界座標子場景):依 OSM 線形,標線為示意','#大度路、中央北路跨過軌道處做成高架(實際捷運在此走隧道);小橋略為抬高','#資料來源: © OpenStreetMap contributors (ODbL)']
C=dict(段=0,近軌略過=0,重複略過=0,橋柱=0)
for m,w in enumerate(sorted(WY,key=lambda w:(w['kd'],w['id']))):
    q,r,kp=w['P'],w['r'],w['kp'];hw=w['w'];off=.012*(w['kd']-3)+.009*(m%4)
    y=np.array([Y.get(key(p),GRID) for p in q]);y=np.where(y<=GRID+.01,GRID+off,y);ok=[];acc=99
    for i in range(len(q)-1):
        c=(q[i]+q[i+1])/2;rr=(r[i]+r[i+1])/2;g=kp[i] and kp[i+1]
        if g and w['id'] in GDI and 4060<rr[0]<5250: g=False
        el=min(y[i],y[i+1])>1.2;dd,ty=td(c)
        if g and not el and dd<hw/2+2.6 and ty<2.5: g=False;C['近軌略過']+=1
        if g and dup(c): g=False;C['重複略過']+=1
        ok.append(g)
    if w['n'] and any(ok) and w['kd']>=3: O.append('#'+w['n'])
    i=0
    while i<len(ok):
        if not ok[i]: i+=1;continue
        flat=lambda a:abs(y[a]-(GRID+off))<1e-6
        jx=i+1
        if flat(i) and flat(i+1):  # 平地直線合併
            while jx<len(ok) and ok[jx] and flat(jx+1):
                d=q[jx+1]-q[i];L=np.hypot(*d)
                if L>90 or max(abs(d[0]*(p-q[i])[1]-d[1]*(p-q[i])[0])/max(L,.1) for p in q[i+1:jx+1])>.35: break
                jx+=1
        a,b=q[i],q[jx];L=float(np.hypot(*(b-a)))
        if L<.3: i=jx;continue
        beam((a[0],y[i],a[1]),(b[0],y[jx],b[1]),hw,.4,w['tex']+'.png',rd(L),True,.6 if w['kd']>=3 else .3);C['段']+=1
        my=(y[i]+y[jx])/2
        if my>.55:
            v=np.array([-(b-a)[1],(b-a)[0]])/L
            if my>1: beam((a[0],y[i]-.25,a[1]),(b[0],y[jx]-.25,b[1]),hw+.3,min(1.1,my),K,None,True,.5)
            for s in(-1,1):
                e0,e1=a+v*s*hw/2,b+v*s*hw/2;md=(e0+e1)/2
                if ((np.hypot(*(AP-md).T)<AW+1.2)&(AI!=w['id'])).any(): continue
                beam((e0[0],y[i]+.8,e0[1]),(e1[0],y[jx]+.8,e1[1]),.25,1.0,K,None,True,.4)
            acc+=L;c=(a+b)/2
            if my>1.2 and my<=3 and np.hypot(trk[:,0]-c[0],trk[:,2]-c[1]).min()>hw/2+4:  # 低處做成實心路堤
                beam((a[0],y[i]-.6,a[1]),(b[0],y[jx]-.6,b[1]),hw,max(.5,my-.6+.5),K,None,True,.5)
            elif my>3 and acc>20 and td(c)[0]>5.2 and not ((np.hypot(*(AP-c).T)<AW+1.2)&(AI!=w['id'])&(AY<my-3)).any():
                acc=0;C['橋柱']+=1;h=(b-a)/L;O.append('building %.2f -.6 %.2f 0 %.2f 0 %.1f 1.5 %.2f %s%s %.1f 0 0 2 .7 %.2f'%(c[0],c[1],math.degrees(math.atan2(*h)),min(hw*.5,5),my-1.35+.6,Lx,K,C['橋柱']*.3%1,my/8))
        i=jx
print(C,len(O));open('道路_北投至淡水.txt','w',encoding='utf-8',newline='').write('\n'.join(O)+'\n')
t_=open('scene.txt',encoding='utf-8').read();ln='import 道路_北投至淡水.txt 25.0657556 121.5181223\n'
if ln not in t_:
    q='import 房屋_北投至淡水.txt 25.0657556 121.5181223\n';assert t_.count(q)==1;open('scene.txt','w',encoding='utf-8',newline='').write(t_.replace(q,ln+q))
# 與站體、房屋重疊檢查
f_=open(SP+'/fill.py',encoding='utf-8').read();i=f_.index('def cor(');exec(f_[i:f_.index('OB=[]')])
s,_=cli.parse('scene.txt');A=[];B=[]
for l,b in s.buildings:
    x,yy,z,ww,d,h=[float(b[i]) for i in(1,2,3,7,8,9)];l=str(l)
    if '道路_北投至淡水' in l:
        if h==.4 and yy<.5: A.append((l,x,z,ww,d,float(b[5])))
    elif z>7400 and yy+h>1.3 and yy<1 and not re.search('關渡大橋|路基|沿線_',l): B.append((l,x,z,math.hypot(ww,d)/2,cor(x,z,ww,d,float(b[5]),-.4)))
    
BX=np.array([[b[1],b[2],b[3]] for b in B]);import collections;H=collections.Counter();ex=[]
for l,x,z,ww,d,ry in A:
    c=cor(x,z,ww-1,d,ry)
    for i in np.where(np.hypot(BX[:,0]-x,BX[:,1]-z)<BX[:,2]+math.hypot(ww,d)/2)[0]:
        if sat(c,B[i][4]): H[B[i][0].rsplit(':',1)[0]]+=1;ex.append((l.split(':')[1],B[i][0],tuple(int(v) for v in rel((x,z)))))
print('重疊',H);print(ex[::max(1,len(ex)//25)])
CY=[(float(c[1]),float(c[3]),str(l)) for l,c in s.cylinders if float(c[3])>7400]
print('軌道橋柱落在路面',[(l,int(rel((x,z))[0])) for x,z,l in CY if any(abs((x-a[1])*math.cos(math.radians(a[5]))-(z-a[2])*math.sin(math.radians(a[5])))<a[3]/2+.8 and abs((x-a[1])*math.sin(math.radians(a[5]))+(z-a[2])*math.cos(math.radians(a[5])))<a[4]/2 for a in A)])
