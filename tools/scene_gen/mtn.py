"""關渡到竹圍之間的山與隧道:依 SRTM 高程(guandu_dem.json)擬合成一群 hill,隧道位置依 OSM。
先跑 lay.py、rds.py、hs.py、sta.py、gbr.py;之後再跑 gnd.py。"""
exec(open(__file__.replace('mtn.py','sc.py'),encoding='utf-8').read())
import scene_cli as cli
from PIL import Image
OUT='山_關渡.txt';T='textures/沿線/';rng=np.random.default_rng(8)
S0,S1=3849.,3967.          # 隧道(往淡水軌里程)
CUT=(3812.,3998.)          # 山可以蓋過軌道的範圍;隧道外的部分用透明貼圖挖開,兩側立擋土牆
HALF=5.6                   # 開挖半寬(從兩軌中線起算)
ROOF=6.3                   # 隧道頂板底高
raw=open('scene.txt',encoding='utf-8').read();bak=[(f,open(f,encoding='utf-8').read()) for f in(OUT,'軌旁_北投至淡水.txt') if os.path.exists(f)]
for f,_ in bak: open(f,'w').close()
try: scene,_=cli.parse('scene.txt')
finally:
    for f,s in bak: open(f,'w',encoding='utf-8',newline='').write(s)
D=json.load(open(SP+'/guandu_dem.json'));DX,DZ,DH=np.array(D['x']),np.array(D['z']),np.array(D['h'])
def dem(x,z):
    i=np.clip((np.asarray(x)-DX[0])/50,0,len(DX)-1.001);j=np.clip((np.asarray(z)-DZ[0])/50,0,len(DZ)-1.001);a,b=i.astype(int),j.astype(int);u,v=i-a,j-b
    return (DH[b,a]*(1-u)+DH[b,a+1]*u)*(1-v)+(DH[b+1,a]*(1-u)+DH[b+1,a+1]*u)*v
fo,fi=F['out'],F['in']
def mid(s):
    """兩軌中線上的點與航向"""
    i=np.searchsorted(fo[:,6],s);p=fo[i,[0,2]];h=fo[i,3];q=fi[np.hypot(fi[:,0]-p[0],fi[:,2]-p[1]).argmin(),[0,2]];return (p+q)/2,h
ML=np.array([[*mid(s)[0],mid(s)[1],s] for s in np.arange(3600,5700,1.)])
def loc(P):
    """世界座標 -> (里程, 對中線側移)"""
    P=np.atleast_2d(P);j=np.array([np.hypot(ML[:,0]-p[0],ML[:,1]-p[1]).argmin() for p in P]);m=ML[j];d=P-m[:,:2]
    return m[:,3]+d[:,0]*np.cos(m[:,2])+d[:,1]*np.sin(m[:,2]),d[:,0]*np.sin(m[:,2])-d[:,1]*np.cos(m[:,2])
def off(s,l): p,h=mid(s);return p[0]+l*math.sin(h),p[1]-l*math.cos(h)
# --- 限制點:(x, z, 山面最高可到的高度) ---
L=[];RD=[]
for ln,d in scene.buildings:
    x,y,z,rx,ry,rz,w,dd,h=d[1:10];n=str(d[16]);ln=str(ln)
    if not(4850<x<6500 and 5850<z<7350) or any(k in n for k in('地面','草地','綠地','河水')) or '路基' in ln: continue
    if w<.6 and '道路_' in ln: continue
    road='道路_' in ln or '關渡大橋' in ln
    r=math.radians(ry);g=math.tan(math.radians(rx))
    for u in np.linspace(-.5,.5,max(2,int(w/7)+2)):
        for v in np.linspace(-.5,.5,max(2,int(dd/7)+2)):
            a,b=u*(w+3),v*(dd+1);px,pz=x+a*math.cos(r)+b*math.sin(r),z-a*math.sin(r)+b*math.cos(r);top=y+h+b*g if abs(rz)<30 else y+h
            lim=(top-.75 if top>1 else -.5) if road else -.45
            L.append((px,pz,lim))
            if road and w>2.5: RD.append((px,pz,top))
for w in F:
    f=F[w];m=(f[:,6]>3400)&(f[:,6]<5900);s,_l=loc(f[m][::4][:,[0,2]]);
    for (x,z),q in zip(f[m][::4][:,[0,2]],s):
        if not CUT[0]<q<CUT[1]:
            h=f[np.hypot(f[:,0]-x,f[:,2]-z).argmin(),3]
            for e in(-6,0,6): L.append((x+e*math.sin(h),z-e*math.cos(h),-.5))
WT=[l.split() for l in open('沿線_北投至淡水.txt',encoding='utf-8') if '河水' in l]
L=np.array(L);RD=np.array(RD);print('限制點',len(L))
# --- 貪婪擬合:每次加入最能補足高程的山丘 ---
gx,gz=np.meshgrid(np.arange(4950,6051,12.5),np.arange(5900,7301,12.5));G=np.c_[gx.ravel(),gz.ravel()];TG=np.maximum(dem(G[:,0],G[:,1])-9,0)*1.1;cur=np.full(len(G),-1.5);H=[]
prof=lambda d,r:np.where(d<r,.5*(np.cos(math.pi*np.minimum(d/r,1))+1),0)
C=[(x,z) for x in np.arange(5000,6000,25.) for z in np.arange(5925,7300,25.) if dem(x,z)>14];cand=[]
for x,z in C:
    dL=np.hypot(L[:,0]-x,L[:,1]-z);dG=np.hypot(G[:,0]-x,G[:,1]-z)
    for r in(45,70,100,140,190,250):
        m=dL<r;pr=prof(dL[m],r);pk=dem(x,z)*1.05
        # 山腳從 -1.5 起,山面 = -1.5 + pk*形狀
        if m.any(): pk=min(pk,((L[m,2]+1.5)/np.maximum(pr,1e-4)).min())
        if pk<6 or pk/r>1.15: 
            if pk<6: continue
            pk=min(pk,r*1.15)
        a=np.flatnonzero(dG<r);cand.append((x,z,r,pk,a,-1.5+pk*prof(dG[a],r)))
print('候選',len(cand))
import heapq
def gain(c): a,v=c[4],c[5];new=np.maximum(cur[a],v);return (np.abs(cur[a]-TG[a])-np.abs(new-TG[a])).sum()-60
Q=[(-gain(c),i) for i,c in enumerate(cand)];heapq.heapify(Q)
while Q and len(H)<46:
    g,i=heapq.heappop(Q);g2=gain(cand[i])
    if g2<=0: continue
    if Q and g2<-Q[0][0]-1e-6: heapq.heappush(Q,(-g2,i));continue
    c=cand[i];H.append(c[:4]);cur[c[4]]=np.maximum(cur[c[4]],c[5])
print('山丘',len(H),'最高',round(cur.max(),1),'平均誤差',np.abs(cur-TG).mean().round(1))
# 大橋引道與沿河道路旁的山腳:實際路邊就是山坡,用小山丘補到貼近路邊
g2x,g2z=np.meshgrid(np.arange(5500,6101,8.),np.arange(6450,7350,8.));g2=np.c_[g2x.ravel(),g2z.ravel()]
rd=RD[RD[:,0]>5480][:,:2];dr=np.array([np.hypot(rd[:,0]-a,rd[:,1]-b).min() for a,b in g2]);k=(dr<95)&(dr>5);g2,dr=g2[k],dr[k]
t2=np.maximum(dem(g2[:,0],g2[:,1])*1.05,0);t2=np.where(t2<6,0,t2);c2=np.full(len(g2),-1.5)
for x,z,r,pk in H: c2=np.maximum(c2,-1.5+pk*prof(np.hypot(g2[:,0]-x,g2[:,1]-z),r))
foot=[];FT=[];BF=-5.                                # 底埋深一點,路邊一出來就是陡坡
for x,z in g2:
    e=float(dem(x,z))
    if e<8: continue
    dL=np.hypot(L[:,0]-x,L[:,1]-z);dG=np.hypot(g2[:,0]-x,g2[:,1]-z)
    for r in(28,38,50,65,85,110):
        m=dL<r;pk=min(e*1.1-BF,r*.72)
        if m.any(): pk=min(pk,((L[m,2]-BF)/np.maximum(prof(dL[m],r),1e-4)).min())
        if pk>8: a=np.flatnonzero(dG<r);foot.append((x,z,r,pk,a,BF+pk*prof(dG[a],r)))
q0=np.abs(np.maximum(c2,0)-t2).mean()
def g_(c): a,v=c[4],c[5];o=np.maximum(c2[a],0);return (np.abs(o-t2[a])-np.abs(np.maximum(o,v)-t2[a])).sum()-40
Q=[(-g_(c),i) for i,c in enumerate(foot)];heapq.heapify(Q)
while Q and len(FT)<60:
    g,i=heapq.heappop(Q);v=g_(foot[i])
    if v<=0: continue
    if Q and v<-Q[0][0]-1e-6: heapq.heappush(Q,(-v,i));continue
    c=foot[i];FT.append(c[:4]);c2[c[4]]=np.maximum(c2[c[4]],c[5])
print('路旁山腳',len(FT),'高程誤差 %.1f -> %.1f'%(q0,np.abs(np.maximum(c2,0)-t2).mean()))
# 洞口兩側的山腳:可以蓋過軌道開挖範圍,再用透明貼圖挖開
for A,B in((S0-34,S0-6),(S1+6,S1+34)):
    for sg in(-1,1):
        best=None
        for q in np.arange(A,B,4):
            for l in np.arange(13,46,3):
                x,z=off(q,sg*l);dL=np.hypot(L[:,0]-x,L[:,1]-z)
                for r in(20,26,32,40,50):
                    m=dL<r;pk=min(9.5,r*.42)
                    if m.any(): pk=min(pk,((L[m,2]+1.5)/np.maximum(prof(dL[m],r),1e-4)).min())
                    if pk>3.5 and (best is None or pk*r*r>best[0]): best=(pk*r*r,x,z,r,pk)
        if best: H.append(best[1:]);print('洞口山腳',np.round(best[1:],1))
# --- 貼圖 ---
def canopy(n=512,s=9):
    k=np.fft.fftfreq(n);kk=np.hypot(*np.meshgrid(k,k));f=lambda c:(lambda q:q/q.std())(np.fft.ifft2(np.fft.fft2(rng.normal(0,1,(n,n)))*np.exp(-(kk/c)**2)).real)
    a=f(.02);b=f(.07);h=f(.16);sh=np.roll(b,(3,3),(0,1))-b     # 樹冠的亮面與陰影
    v=1+.13*a+.16*b-.22*sh+.07*h;c=np.array((112,142,72.))*np.clip(v,.35,1.7)[...,None];c+=a[...,None]*np.array((7,3,0));return np.clip(c+rng.normal(0,5,(n,n,1)),0,255).astype('uint8')
CAN=canopy();Image.fromarray(CAN).save(T+'樹冠.png')
O=['#關渡到竹圍之間的山與捷運隧道(世界座標子場景)','#地形:NASA SRTM(公有領域)擬合;隧道位置: © OpenStreetMap contributors (ODbL);洞口外觀為示意','#山丘(洞口處的貼圖有透明部分)']
nh=0
def surf(P):
    P=np.atleast_2d(P);y=np.full(len(P),-1.5)
    for x,z,r,pk in H: y=np.maximum(y,-1.5+pk*prof(np.hypot(P[:,0]-x,P[:,1]-z),r))
    return y
for x,z,r,pk in H:
    P=np.array([off(s,l) for s in np.arange(CUT[0]-5,CUT[1]+5,3) for l in(-HALF,0,HALF)]);tex='樹冠.png';k='%.2f %.2f %.2f %.2f'%(2*r/32,2*r/32,rng.random(),rng.random())
    if (np.hypot(P[:,0]-x,P[:,1]-z)<r).any():
        n=1024;t=(np.arange(n)+.5)/n*2*r-r;X,Z=np.meshgrid(x+t,z+t);M=np.zeros((n,n),bool);near=np.zeros((n,n),bool)
        for s in np.arange(CUT[0]-20,CUT[1]+20,6): p=mid(s)[0];near|=(X-p[0])**2+(Z-p[1])**2<64
        jj=np.flatnonzero(near.ravel());PP=np.c_[X.ravel()[jj],Z.ravel()[jj]];s,l=[],[]
        for q in np.array_split(PP,max(1,len(PP)//4000)): d2=((q[:,None]-ML[None,150:450,:2])**2).sum(2);j=d2.argmin(1)+150;m=ML[j];d=q-m[:,:2];s.append(m[:,3]+d[:,0]*np.cos(m[:,2])+d[:,1]*np.sin(m[:,2]));l.append(d[:,0]*np.sin(m[:,2])-d[:,1]*np.cos(m[:,2]))
        s,l=np.concatenate(s),np.concatenate(l);y=-1.5+pk*prof(np.hypot(PP[:,0]-x,PP[:,1]-z),r)
        hole=(np.abs(l)<HALF)&((s<S0+.6)|(s>S1-.6)|(y<ROOF+.7));M.ravel()[jj[hole]]=True
        if M.any():
            nh+=1;u=((X/32)%1*512).astype(int),((Z/32)%1*512).astype(int);im=np.dstack([CAN[u[1],u[0]],np.where(M,0,255).astype('uint8')])
            # 貼圖的 v 由下往上,z 由小到大對應 v=0 到 1
            tex='山_關渡隧道%d.png'%nh;Image.fromarray(im[::-1],'RGBA').save(T+tex);k='1 1 0 0'
    O.append('hill %.1f -1.5 %.1f %g %.2f 沿線/%s %s'%(x,z,r,pk,tex,k))
for x,z,r,pk in FT: O.append('hill %.1f %g %.1f %g %.2f 沿線/樹冠.png %.2f %.2f %.2f %.2f'%(x,BF,z,r,pk,r/16,r/16,rng.random(),rng.random()))
O.append('#路與山腳之間的樹(照片上樹林緊貼路緣)');tr=[]
for i in rng.permutation(len(g2)):
    x,z=g2[i]+rng.uniform(-3,3,2)
    if not 6<dr[i]<22 or dem(x,z)<7 or c2[i]>5 or (tr and np.hypot(*(np.array(tr)-(x,z)).T).min()<8): continue
    if np.hypot(L[:,0]-x,L[:,1]-z).min()<5.5: continue
    tr.append((x,z));O.append('tree %.1f %.1f %.1f %.1f 沿線/樹_闊葉.png'%(x,max(-.5,c2[i]-1.5),z,rng.uniform(5,9)))
print('路旁樹',len(tr))
# --- 鞍部填土:隧道上方與道路兩側的階狀草地 ---
O.append('#隧道上方填土')
nt=0
for s in np.linspace(S0+6,S1-6,12):
    for l in np.arange(-65,66,10):
        x,z=off(s,l);d=np.hypot(RD[:,0]-x,RD[:,1]-z);h=min(7.0,float(dem(x,z))*.8,(RD[d<13,2]-.95).min() if (d<13).any() else 99)
        if abs(l)<9: h=max(h,ROOF+.55)
        if h<.3 or surf((x,z))[0]>h: continue
        b=-1. if abs(l)>9 else ROOF+.3;ry=90-math.degrees(mid(s)[1]);O.append('building %.2f %.2f %.2f 0 %.2f 0 10.6 10.4 %.2f 沿線/草地.png %.1f %.1f 0 2 2.5 1.9'%(x,b,z,ry,h-b,rng.random(),rng.random()));nt+=1
# --- 隧道本體、洞門、擋土牆 ---
K='混凝土長面.jpg'
def seg(a,b,l,w,y,h,tex=K,ly=8.):
    p,q=np.array(off(a,l)),np.array(off(b,l));n=math.hypot(*(q-p));m=(p+q)/2
    O.append('building %.2f %.2f %.2f 0 %.2f 0 %g %.2f %.2f 沿線/%s %.1f %.1f 0 2 %.2f %.2f'%(m[0],y,m[1],math.degrees(math.atan2(q[0]-p[0],q[1]-p[1])),w,n+.08,h,tex,rng.random(),rng.random(),max(w,h)/6,n/ly))
O.append('#隧道牆、頂板')
W=HALF-.6
for a in np.arange(S0,S1-1,7.375):
    b=a+7.375
    for l in(-W,W): seg(a,b,l,.5,-.6,ROOF+.6)
    seg(a,b,0,2*W+.5,ROOF,.4)
    for l in(-W+.3,W-.3): seg(a+1.5,b-1.5,l,.08,3.6,.14,'素面.png')
O.append('#洞門')
for s,e in((S0,-1),(S1,1)):
    for l in(-(W+3.4),W+3.4): seg(s-.5,s+.5,l,6.9,-.6,ROOF+1.9)
    seg(s-.5,s+.5,0,2*W,ROOF-.05,1.35);seg(s-.7,s+.7,0,2*W+14.2,ROOF+1.3,.35)
O.append('#洞口外擋土牆')
for A,B in((CUT[0]-6,S0-.5),(S1+.5,CUT[1]+6)):
    n=round((B-A)/6)
    for a,b in zip(np.linspace(A,B,n+1),np.linspace(A,B,n+1)[1:]):
        for sg in(-1,1):
            y=surf([off(q,sg*(HALF+e)) for q in(a,(a+b)/2,b) for e in(0,.6)]).max()
            if y>-.2: seg(a,b,sg*(HALF+.05),.5,-.6,min(max(y+.6,.6)+.6,9))
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print('填土',nt,'挖洞貼圖',nh,'行',len(O))
if OUT not in raw:
    k='import 沿線_北投至淡水.txt 25.0657556 121.5181223';assert k in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+'\nimport %s 25.0657556 121.5181223'%OUT))
