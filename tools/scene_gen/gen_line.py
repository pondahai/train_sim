import sys,os,math,json,random,zlib
SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools',os.getcwd()]
import numpy as np
from retex import *
from pages import PAGES
import scene_cli as cli
from pan import frame,MARKS
from warp import warp
import poly
rng=random.Random(7)
F1,F2='高架橋_劍潭至北投.txt','沿線_劍潭至北投.txt'
IMP=['#沿線:高架橋、地面、道路、建物、樹(世界座標,由底圖與 OSM 產生後可手動修改)',f'import {F1} 25.063 121.5203',f'import {F2} 25.063 121.5203']
s=rd('scene.txt')
for l in IMP: s=s.replace(l+'\r\n','')
wr('scene.txt',s);scene,_=cli.parse('scene.txt')
R=cli.split_routes(scene)
def samp(r):
    o=[]
    for d,g in r:
        for t in np.arange(0,g.length,1.0):
            p,f=g.get_position_orientation(t);o.append((*p,f[0],f[1],d+t))
    return np.array(o)
RT=[samp(r) for r in R]
LINES=list(RT)
for r in R:
    for d,g in r:
        for b in g.visual_branches:
            P=np.array(b['points'],float);k=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,[0,2]],axis=0).T))];t=np.arange(0,k[-1],1.0)
            q=np.column_stack([np.interp(t,k,P[:,i]) for i in range(3)]);f=np.gradient(q[:,[0,2]],axis=0);f/=np.hypot(*f.T)[:,None]
            LINES.append(np.column_stack([q,f,t*0]))
ALL=np.concatenate(LINES);NB=RT[0]
# ---- 佔用網格
X0,Z0,X1,Z1=-1100,2200,2700,7950
occ=np.zeros((Z1-Z0,X1-X0),bool);trk=occ.copy();road=occ.copy()
def cells(cx,cz,w,d,ry,step=1.0):
    """中心、寬(local X)、深(local Z)、絕對 ry → 內部取樣點與局部座標"""
    u=np.arange(-w/2+.5,w/2,step);v=np.arange(-d/2+.5,d/2,step);U,V=np.meshgrid(u,v);a=math.radians(ry);c,s=math.cos(a),math.sin(a)
    return U,V,cx+U*c+V*s,cz-U*s+V*c
def ix(X,Z): return np.clip(Z-Z0,0,Z1-Z0-1).astype(int),np.clip(X-X0,0,X1-X0-1).astype(int)
def mark(g,*a): 
    _,_,X,Z=cells(*a,step=.7);g[ix(X,Z)]=1
for ln,b in scene.buildings:
    x,y,z,rx,ry,rz,w,d,h=b[1:10]
    if min(w,d)>=5 and h>1.5 and w*d<9000 and Z0<z<Z1: mark(occ,x,z,w+1,d+1,ry)
for ln,c in scene.cylinders:
    if c[7]>4 and Z0<c[3]<Z1: mark(occ,c[1],c[3],c[7]*2,c[7]*2,0)
for p in ALL[ALL[:,2]>Z0]:
    i,j=ix(p[0],p[2]);trk[max(i-5,0):i+6,max(j-5,0):j+6]=1
for k in np.where(NB[:,2]>Z0)[0][::3]:       # 車站用地
    x,y,z,fx,fz,s0=NB[k]
    for a,b,l,r in((8478,8640,8,33),):
        if a<s0<b:
            for t in range(-r,l+1): i,j=ix(x+t*fz,z-t*fx);trk[i-1:i+2,j-1:j+2]=1
# ---- 高架橋
o1=['#高架橋(世界座標子場景):橋面板、矮護欄、橋墩','#既有橋面與車站範圍已略過']
have=[(b[1],b[2],b[3],math.radians(b[5]),b[7],b[8],b[9]) for _,b in scene.buildings if b[9]<=2.2 and b[3]>1500 and b[7]*b[8]<2600]
hv=np.array(have)
def covered(P):
    m=np.zeros(len(P),bool)
    for x,y,z,a,w,d,h in have:
        n=np.where((abs(P[:,0]-x)<d/2+w)&(abs(P[:,2]-z)<d/2+w))[0]
        if len(n)==0: continue
        dx,dz=P[n,0]-x,P[n,2]-z;c,s=math.cos(a),math.sin(a);u=dx*c-dz*s;v=dx*s+dz*c
        m[n]|=(abs(u)<w/2)&(abs(v)<d/2)&(P[n,1]-y>-.5)&(P[n,1]-y<3)
    return m
DK='concreate_wall.jpg 0 0 0 0 1'
piers=[];nd=0
for L_ in LINES:
    m=(L_[:,1]>2.6)&(L_[:,2]>Z0-600)&~covered(L_)
    i=0;acc=12
    while i<len(L_):
        if not m[i]: i+=1;continue
        j=i
        h0=math.atan2(L_[i,4],L_[i,3]);flat_=lambda e:abs((math.atan2(L_[e,4],L_[e,3])-h0+math.pi)%(2*math.pi)-math.pi)<.045 and abs(L_[e,1]-L_[i,1])<.12
        while j+1<len(L_) and m[j+1] and j-i<24 and flat_(j+1): j+=1
        p,q=L_[i],L_[j];l=max(math.hypot(q[0]-p[0],q[2]-p[2]),1)+1.4;cx,cz=(p[0]+q[0])/2,(p[2]+q[2])/2;y=min(p[1],q[1]);mid=L_[(i+j)//2];cx,cz=(cx+mid[0])/2,(cz+mid[2])/2
        a=math.degrees(math.atan2(q[2]-p[2],q[0]-p[0])) if j>i else math.degrees(h0);ry=90-a
        o1.append(f'building {cx:.2f} {y-1:.2f} {cz:.2f} 0 {ry:.2f} 0 4 {l:.1f} 1 {DK} {max(1,round(l/6))}');nd+=1
        for side in(-1,1):
            ar=math.radians(a);ox,oz=cx+side*2.1*math.sin(ar),cz-side*2.1*math.cos(ar);tx,tz=cx+side*4.4*math.sin(ar),cz-side*4.4*math.cos(ar)
            dd=np.hypot(ALL[:,0]-tx,ALL[:,2]-tz)
            if ((dd<2.6)&(abs(ALL[:,1]-y)<2)).any(): continue
            e=[L_[i],L_[(i+j)//2],L_[j]]
            if any((np.hypot(ALL[:,0]-(t[0]+side*2.1*t[4]),ALL[:,2]-(t[2]-side*2.1*t[3]))<1.85).any() for t in e): continue
            o1.append(f'building {ox:.2f} {y-1.1:.2f} {oz:.2f} 0 {ry:.2f} 0 .2 {l:.1f} 1.75 {L}素面.png 0 0 0 2 {4*max(1,round(l/4))} 3')
        acc+=j-i+1
        if acc>=25:
            low=((np.hypot(ALL[:,0]-cx,ALL[:,2]-cz)<4.5)&(ALL[:,1]<y-1.5)).any()
            if not low and not any(math.hypot(cx-u,cz-v)<4 for u,v in piers):
                piers.append((cx,cz));o1.append(f'cylinder {cx:.2f} -.8 {cz:.2f} 0 0 0 1.1 {y-.2:.2f}');o1.append(f'building {cx:.2f} {y-1.9:.2f} {cz:.2f} 0 {ry:.2f} 0 4 2.4 .9 {DK} 1')
            acc=0
        i=j+1
wr(F1,'\r\n'.join(o1)+'\r\n')
# ---- 地面
o2=['#沿線(世界座標子場景):地面、河川、道路、建物、樹','#唭哩岸以南前排建物的外框與樓層讀自底圖;後排與劍潭~士林的建物資料來源: © OpenStreetMap contributors (ODbL)','#地面']
G=100;near=set()
for p in ALL[(ALL[:,2]>2320)&(ALL[:,1]>3)][::10]:
    for dx in range(-190,191,95):
        for dz in range(-190,191,95): 
            if dx*dx+dz*dz<200**2: near.add((math.floor((p[0]+dx)/G),math.floor((p[2]+dz)/G)))
rows={}
for gx,gz in near: rows.setdefault(gz,[]).append(gx)
for gz in sorted(rows):
    a=sorted(rows[gz]);st=a[0]
    for i,g in enumerate(a):
        if i+1==len(a) or a[i+1]!=g+1 or g-st>=1:
            n=g-st+1;o2.append(f'building {(st+n/2)*G:g} -1.4 {(gz+.5)*G:g} 0 0 0 {n*G} {G} 1 {L}市區地面.png 0 0 0 2 {n*24} 18')
            if i+1<len(a): st=a[i+1]
def nb(mile): return NB[min(max(int(np.searchsorted(NB[:,5],mile)),0),len(NB)-1)]
def at(mile,off): p=nb(mile);return p[0]+off*p[4],p[2]-off*p[3],math.degrees(math.atan2(p[4],p[3]))
def pg(j,x,y): c,Rr,D=frame(j);q=c+(x/6-80)*Rr+(y/6-80)*D;return q
def poly_boxes(pts,w,top,tex,tile,g=None,h=.4):
    out=[]
    for a,b in zip(pts[:-1],pts[1:]):
        a,b=np.array(a),np.array(b);l=np.hypot(*(b-a));ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]));c=(a+b)/2
        out.append(f'building {c[0]:.1f} {top-h:.2f} {c[1]:.1f} 0 {90-ang:.1f} 0 {w} {l+w*.12:.1f} {h} {L}{tex}.png 0 0 0 2 4 {3*max(1,round(l/tile))}')
        if g is not None: mark(g,c[0],c[1],w,l,-90-ang+180-90-0 if False else (-ang-90))
    return out
o2.append('#河川(雙溪、磺溪、礦港溪)與堤防')
RIV=[([at(4193,k)[:2] for k in(190,95,0,-95,-190)],72),([pg(8,-300,830),pg(8,0,700),pg(8,480,400),pg(8,960,80),pg(8,1200,-60)],20),([pg(26,60,900),pg(26,300,600),pg(26,440,480),pg(26,870,370),pg(26,1300,290)],13)]
riv=occ.copy()*False
for pts,w in RIV:
    o2+=poly_boxes(pts,w,-.3,'河水',20,riv)
    for side in(-1,1):
        q=[];P=np.array(pts,float)
        for i in range(len(P)):
            t=P[min(i+1,len(P)-1)]-P[max(i-1,0)];t/=np.hypot(*t);q.append(P[i]+side*(w/2+.4)*np.array([t[1],-t[0]]))
        for l in poly_boxes(q,.8,1.6,'素面',4,h=2.1): o2.append(l)
occ|=riv
# ---- 前排建物(底圖判讀)
B=[]
free=lambda X,Z:occ[ix(X,Z)]|trk[ix(X,Z)]
def place(cx,cz,w,d,ry,n,src,lim=.45,roads=False):
    w0,d0=w,d
    while True:
        U,V,X,Z=cells(cx,cz,w,d,ry);bad=free(X,Z)|(road[ix(X,Z)] if roads else False)
        if bad.mean()<.02: break
        e=[(bad[:,:2].mean(),0,1),(bad[:,-2:].mean(),0,-1),(bad[:2].mean(),1,1),(bad[-2:].mean(),1,-1)];k=max(e)
        if k[0]==0: return False
        a=math.radians(ry);c,s=math.cos(a),math.sin(a)
        if k[1]==0: w-=1;cx+=k[2]*.5*c;cz-=k[2]*.5*s
        else: d-=1;cx+=k[2]*.5*s;cz+=k[2]*.5*c
        if min(w,d)<5 or w*d<lim*w0*d0: return False
    mark(occ,cx,cz,w,d,ry);B.append((cx,cz,w,d,ry,n,src));return True
miss=0
for j,bs in PAGES.items():
    c,Rr,D=frame(j);p=nb(MARKS[j]);a=math.degrees(math.atan2(p[4],p[3]));hor=abs(Rr@np.array([p[3],p[4]]))>.7
    for x0,y0,x1,y1,n in bs:
        q=pg(j,(x0+x1)/2,(y0+y1)/2);w,d=(x1-x0)/6,(y1-y0)/6
        if hor: w,d=d,w
        miss+=not place(q[0],q[1],w-.6,d-.6,-a-90,n,'map')
nf=len(B);print('front',nf,'skip',miss)
# ---- 道路
o2.append('#道路(東華街/西安街、公館路、光明路、大業路一帶)')
def rd_off(T,w):
    ks=sorted(T);m=np.arange(ks[0],ks[-1]+1,18.0);pts=[at(k,np.interp(k,ks,[T[q] for q in ks]))[:2] for k in m];return poly_boxes(pts,w,-.2,'道路',18,road)
M=lambda j:3780+150*j
o2+=rd_off({M(4):31,M(12):31,M(18):31,M(19):26,M(20):25,M(23):29.5,M(24):28},9)
o2+=rd_off({M(4):-15,M(17):-14,M(18):-14,M(19):-19,M(20):-18,M(23):-17,M(24):-17},9)
o2+=rd_off({M(24)+60:34,M(25):31,M(26):16,M(27):31,M(28):34,M(29):31,M(30):28,M(31):21,M(32):26,M(33):28},14)
o2+=rd_off({M(31):-40,M(32):-41,M(33):-50},10)
for j,k in((4,410),(9,350),(12,205),(13,850),(15,400),(17,430),(20,570),(23,770),(25,900),(28,535),(29,490),(31,640)):
    p=pg(j,k,480) if 19<=j<=24 else pg(j,480,k);i=np.hypot(NB[:,0]-p[0],NB[:,2]-p[1]).argmin();x,y,z,fx,fz,_=NB[i]
    o2+=[l for l in poly_boxes([(x+t*fz,z-t*fx) for t in(-125,125)],10,-.17,'道路',18,road)]
# ---- 後排(OSM)
E={}
for f in('b0','b1','b2'):
    for e in json.load(open(f'{SP}/{f}.json',encoding='utf-8'))['elements']:
        if e['type']=='way' and 'geometry' in e: E[e['id']]=e
def rect(P):
    best=None
    for a in {round(math.atan2(*(q-p)[::-1])%(math.pi/2),3) for p,q in zip(P[:-1],P[1:])}:
        c,s=math.cos(a),math.sin(a);u=P@[c,s];v=P@[-s,c];A=np.ptp(u)*np.ptp(v)
        if best is None or A<best[0]: best=(A,a,(u.max()+u.min())/2,(v.max()+v.min())/2,np.ptp(u),np.ptp(v))
    A,a,u,v,w,d=best;return u*math.cos(a)-v*math.sin(a),u*math.sin(a)+v*math.cos(a),w,d,math.degrees(a),A
C=[]
EL=NB[(NB[:,2]>2300)]
for e in E.values():
    P=warp([poly.w(g['lat'],g['lon']) for g in e['geometry']]);x,z,w,d,a,A=rect(P)
    if not(2380<z<7850): continue
    D=np.hypot(EL[:,0]-x,EL[:,2]-z).min()
    if D>125 or w*d<110 or max(w,d)>130: continue
    t=e.get('tags',{});n=None
    try: n=int(float(t['building:levels']))
    except Exception:
        try: n=max(1,round(float(t['height'].split()[0])/3.3))
        except Exception: pass
    if n is None: n=[4,4,5,5,3,7][e['id']%6] if w*d>200 else [2,3,4,4][e['id']%4]
    C.append((D,x,z,w,d,-a,n))
for D,x,z,w,d,r,n in sorted(C): place(x,z,w,d,r,min(n,30),'osm',.6,True)
print('osm',len(B)-nf,'of',len(C))
# ---- 建物輸出
o2.append('#建物:每棟=騎樓層+標準層(每層一排窗)+女兒牆;樓層數寫在註解')
def emit(cx,cz,w,d,ry,n,src):
    k=zlib.crc32(f'{cx:.0f},{cz:.0f}'.encode());rel=ry+180;b=lambda y,W,D_,h,t,dx=0,dz=0:(lambda a:f'building {cx+dx*math.cos(a)+dz*math.sin(a):.1f} {y:.2f} {cz-dx*math.sin(a)+dz*math.cos(a):.1f} 0 {rel%360:.1f} 0 {W:.1f} {D_:.1f} {h:.2f} {t}')(math.radians(ry))
    out=[f'#{n}樓'];plain=lambda m=5:flat('素面',max(w,d),4,4,m)
    if n<=2 and w*d>900: out.append(b(-.4,w,d,n*4.2+.4,f'{L}鐵皮.png 0 0 0 2 {4*max(1,round((w+d)/2/10))} {3*n}'));H=n*4.2
    else:
        g=3.9 if 3<=n<=14 else 0
        if g: out.append(b(-.4,w,d,g+.4,f'{L}騎樓店面_{1+k%2}.png 0 0 0 2 {4*max(1,round((w+d)/2/17))} 3'))
        f=n-1 if g else n;H=g+f*3.3
        out.append(b(g if g else -.4,w,d,f*3.3+(0 if g else .4),facade(w,d,f*3.3 if n>=8 else min(f,6)*3.3,f'{cx:.0f}{cz:.0f}').rsplit(' ',1)[0]+f' {3*f}'))
    out.append(b(H,w+.3,d+.3,.8,plain().replace('素面','屋頂')))
    if src=='map' or n>=8:
        if n>=8: out.append(b(H+.8,w*.4,d*.4,3.2,plain()))
        elif n>=3 and k%5<3: out.append(b(H+.8,w*.55,d*.5,2.6,f'{L}鐵皮.png 0 0 0 2 8 3',dz=d*.12*(1 if k&8 else -1)))
    return out
for b_ in sorted(B,key=lambda t:t[1]): o2+=emit(*b_)
# ---- 山丘與樹
o2.append('#唭哩岸山、奇岩山坡')
for j,x,y,r,h in((21,130,60,36,20),(24,860,60,42,26),(22,860,40,40,20)):
    q=pg(j,x,y);o2.append(f'hill {q[0]:.0f} -2 {q[1]:.0f} {r} {h}')
o2.append('#行道樹與綠帶')
nt=0
for mile in np.arange(3560,8860,11.0):
    for lo,hi in((-8.5,-7),(17,23),(-24,-21)):
        off=rng.uniform(lo,hi);x,z,_=at(mile+rng.uniform(-3,3),off)
        if rng.random()<.35: continue
        i,j=ix(x,z)
        if (occ|trk)[i-2:i+3,j-2:j+3].any() or road[i-1:i+2,j-1:j+2].any(): continue
        o2.append(f'tree {x:.1f} -.4 {z:.1f} {rng.uniform(4.2,6.2) if abs(off)<12 else rng.uniform(5,9):.1f}');nt+=1
wr(F2,'\r\n'.join(o2)+'\r\n')
s=rd('scene.txt');k='#劍潭山\r\n';assert s.count(k)==1;wr('scene.txt',s.replace(k,'\r\n'.join(IMP)+'\r\n'+k))
print('decks',nd,'piers',len(piers),'trees',nt,'lines',len(o1),len(o2))
