"""紅樹林一帶的山坡:產生 地形_紅樹林.txt 與高度格檔,並把道路、房屋、樹木抬到坡面上。
最後才跑。已抬高過的檔案第一行會有標記,不會重複抬高;重新產生過的檔案要再跑一次本程式。"""
exec(open(__file__.replace('ter.py','sc.py'),encoding='utf-8').read())
sys.path.insert(0,SP);import ground;from ground import G
from scipy.spatial import cKDTree
OUT='地形_紅樹林.txt';HF='地形_紅樹林_高度.txt';MARK='#已依山坡抬高(tools/scene_gen/ter.py)';IMP='import %s 25.0657556 121.5181223'%OUT
RF,HSF,TF='道路_北投至淡水.txt','房屋_北投至淡水.txt','軌旁_北投至淡水.txt'
rd=lambda f:open(f,encoding='utf-8').read().splitlines();rng=np.random.default_rng(21)
def wr(f,L): open(f,'w',encoding='utf-8',newline='').write('\n'.join(L)+'\n')
def ends(t):
    """building 沿長邊兩端的世界座標(含高度)"""
    x,y,z,rx,ry,L=[float(t[i]) for i in(1,2,3,4,5,8)];r,q=math.radians(ry),math.radians(rx);c=L/2*math.cos(q);d=np.array((math.sin(r)*c,math.sin(q)*L/2,math.cos(r)*c))
    return np.array((x,y,z))-d,np.array((x,y,z))+d
# --- 道路中線 ---
raw=rd(RF);done=raw[0].startswith(MARK);SEG=[]
for l in raw:
    t=l.split()
    if l.startswith('building') and float(t[9])==.4 and float(t[7])>3 and re.search('道路|巷道|匝道',t[10]): a,b=ends(t);SEG.append((a[0],a[2],b[0],b[2],float(t[7])/2,a[1],b[1]))
SEG=np.array(SEG);SA,SB,SW=SEG[:,:2],SEG[:,2:4],SEG[:,4];SD=SB-SA;LL=np.maximum((SD**2).sum(1),1e-6)
TR=cKDTree((SA+SB)/2);RM=np.sqrt(LL).max()/2+40
def road(p,m=1.5):
    """最近的路面:返回 (到路緣距離, 中線上的點, 路面高),附近沒有路時為 None"""
    k=np.array(TR.query_ball_point(p,RM))
    if not len(k): return None
    u=np.clip(((p-SA[k])*SD[k]).sum(1)/LL[k],0,1);q=SA[k]+SD[k]*u[:,None];d=np.hypot(*(p-q).T);j=d.argmin() if (d<.3).any() else (d-SW[k]).argmin()
    return d[j]-SW[k][j],q[j],SEG[k[j],5]*(1-u[j])+SEG[k[j],6]*u[j]
def lift(p):
    """路面範圍內取中線的坡高,其他地方取當地坡高"""
    p=np.asarray(p,float)
    if G(p)[0]<=0 and G(p+30).max()<=0: return 0.
    r=road(p);return float(G(r[1])[0]) if r and r[0]<1.5 else float(G(p)[0])
f=lambda v:('%.2f'%v).rstrip('0').rstrip('.')
# --- 道路:切成 10 公尺一段,兩端各自抬高 ---
if not done:
    O=[MARK];n=0
    for l in raw:
        t=l.split()
        if not l.startswith('building'): O.append(l);continue
        a,b=ends(t);L=float(t[8]);N=max(1,math.ceil(L/11));P=[a+(b-a)*i/N for i in range(N+1)];g=[lift(p[[0,2]]) for p in P]
        if max(g)<.03: O.append(l);continue
        if L<3 or abs(float(t[4]))>45: t[2]=f(float(t[2])+lift((float(t[1]),float(t[3]))));O.append(' '.join(t));continue   # 橋柱等短物件
        slab=float(t[9])==.4 and float(t[7])>3;n+=1
        for i in range(N):
            p,q=P[i]+(0,g[i],0),P[i+1]+(0,g[i+1],0);m=(p+q)/2;d=q-p;h=math.hypot(d[0],d[2]);s=t[:];s[1],s[2],s[3]=f(m[0]),'%.3f'%m[1],f(m[2]);s[4]=f(-math.degrees(math.atan2(d[1],h)) if 0 else math.degrees(math.atan2(d[1],h)));s[8]=f(math.hypot(d[1],h)+.12)
            if len(s)>15: s[15]=f(float(t[15])/N);s[12]=f((float(t[12])+i*float(t[15])/3/N)%1)
            O.append(' '.join(s))
            if slab and max(g[i],g[i+1])>.3:   # 路基擋土牆,填滿下坡側的落差
                w=float(t[7])-.1;s=s[:7]+[f(w),s[8],'2.6','沿線/混凝土長面.jpg',f(rng.random()),'0','0','2',f(w/6),f(h/8)];s[2]='%.3f'%(m[1]-2.62);O.append(' '.join(s))
    wr(RF,O);print('道路抬高',n,'行數',len(raw),'->',len(O))
# --- 房屋:同一棟一起抬高,補上基座 ---
raw=rd(HSF)
if not raw[0].startswith(MARK):
    O=[MARK];blk=[];nb=0
    def flush():
        global nb
        T=[l.split() for l in blk if l.startswith('building')]
        if not T: O.extend(blk);return
        big=max(T,key=lambda t:float(t[7])*float(t[8]));x,z,ry,w,d=[float(big[i]) for i in(1,3,5,7,8)];r=math.radians(ry)
        C=[(x+u*w/2*math.cos(r)+v*d/2*math.sin(r),z-u*w/2*math.sin(r)+v*d/2*math.cos(r)) for u in(-1,0,1) for v in(-1,0,1)];g=G(C);h=float(g[4]+g.max())/2
        if h<.1: O.extend(blk);return
        nb+=1
        for l in blk:
            t=l.split()
            if l.startswith(('building','tree','cylinder','gableroof','flexroof')): t[2]=f(float(t[2])+h);l=' '.join(t)
            O.append(l)
        e=h-float(g.min())+1.2
        O.append('building %s %s %s 0 %s 0 %s %s %s 沿線/混凝土長面.jpg %.1f 0 0 2 %.2f %.2f'%(big[1],f(h-.4-e),big[3],big[5],f(w-.1),f(d-.1),f(e),rng.random(),max(w,d)/6,e/8))
    for l in raw:
        if l.startswith('#') and blk and any(q.startswith('building') for q in blk): flush();blk=[]
        blk.append(l)
    flush();wr(HSF,O);print('房屋抬高',nb)
# --- 樹木 ---
raw=rd(TF)
if not raw[0].startswith(MARK):
    O=[MARK];n=0
    for l in raw:
        if l.startswith('tree'):
            t=l.split();g=lift((float(t[1]),float(t[3])))
            if g>.05: n+=1;t[2]=f(float(t[2])+g-.2);l=' '.join(t)
        O.append(l)
    wr(TF,O);print('樹木抬高',n)
# --- 地形面:道路底下與兩旁壓低,軌道附近與離軌道太遠處留空 ---
LR=[l.split() for l in rd('輕軌_紅樹林.txt') if l.startswith('building')];LP=np.array([(float(t[1]),float(t[3])) for t in LR]);LT=cKDTree(LP)
H=ground.GRID-.5;   # 比地面(-0.4)略低起算,坡腳平順沒入地面
gx,gz=np.meshgrid(ground.X,ground.Z);keep=(ground.TRACK<760)|((LT.query(np.c_[gx.ravel(),gz.ravel()])[0].reshape(gx.shape)<330)&(ground.TRACK<900))
near=keep&(H>0)&(ground.TRACK<620)
for j,i in np.argwhere(near):
    p=np.array((gx[j,i],gz[j,i]));r=road(p)
    if r and r[0]<8.5: H[j,i]=min(H[j,i],float(G(r[1])[0])-.75)
some=ground.GRID>.02
solid=np.zeros_like(keep)                      # 只留下有坡的格子及其外圍一圈
for dj in(-1,0,1):
    for di in(-1,0,1): solid|=np.roll(np.roll(some,dj,0),di,1)
H[~(keep&solid)]=np.nan
ok=np.isfinite(H);js,iz=np.where(ok.any(1))[0],np.where(ok.any(0))[0];j0,j1,i0,i1=js[0],js[-1]+1,iz[0],iz[-1]+1
wr(HF,['#紅樹林一帶山坡高度(公尺),由 tools/scene_gen/ter.py 產生;高程來源 NASA SRTM(公有領域)','%g'%ground.STEP]+[' '.join('-' if np.isnan(v) else '%.1f'%v for v in row) for row in H[j0:j1,i0:i1]])
O=['#紅樹林一帶的山坡(世界座標子場景),由 tools/scene_gen/ter.py 產生','#高程來源 NASA SRTM(公有領域),軌道旁與淡水站周圍整平','terrain %s %g 0 %g 沿線/樹冠.png 32'%(HF,ground.X[i0],ground.Z[j0]),'#坡上的樹']
# --- 坡上的樹:靠近軌道的一側才種 ---
B=[]
for q in(HSF,RF):
    for l in rd(q):
        t=l.split()
        if l.startswith('building') and float(t[3])>8400 and float(t[7])>1: B.append([float(t[i]) for i in(1,3,5,7,8)])
B=np.array(B);BT=cKDTree(B[:,:2]);tr=0
for x in np.arange(ground.X[i0],ground.X[i1-1],15.):
    for z in np.arange(ground.Z[j0],ground.Z[j1-1],15.):
        p=np.array((x,z))+rng.uniform(-6,6,2);g=G(p)[0];d=np.interp(0,[0],[ground.TRACK[int((p[1]-ground.Z[0])/10)%len(ground.Z),int((p[0]-ground.X[0])/10)%len(ground.X)]])
        if g<1 or d>230 or rng.random()<.35 or LT.query(p)[0]<7: continue
        k=B[BT.query_ball_point(p,75)]
        if len(k):
            r=np.radians(k[:,2]);a,b=p[0]-k[:,0],p[1]-k[:,1]
            if ((np.abs(a*np.cos(r)-b*np.sin(r))<k[:,3]/2+2.5)&(np.abs(a*np.sin(r)+b*np.cos(r))<k[:,4]/2+2.5)).any(): continue
        tr+=1;O.append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png'%(p[0],g-.6,p[1],rng.uniform(5,9.5)))
wr(OUT,O);print('地形',H[j0:j1,i0:i1].shape,'樹',tr)
raw=open('scene.txt',encoding='utf-8').read()
if IMP not in raw:
    k='import 輕軌_紅樹林.txt 25.0657556 121.5181223';assert k in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+'\n'+IMP))
