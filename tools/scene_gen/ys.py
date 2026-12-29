"""劍潭山與圓山飯店周邊:產生 地形_劍潭山.txt(山坡、樹林、中山北路、公園、水池、劍潭活動中心)與高度格檔。

高程來自 ys_dem.json(NASA SRTM),飯店平台高度讀自國土測繪中心等高線(約標高 30 公尺);道路、房屋、水池輪廓來自 ys.json(OSM)。
場景高度 = 標高 - 5.5。活動中心外觀參考實景照片,未標樓層者為估計,樹的位置是示意。參數 --tex 只重畫貼圖。
先跑本程式,再跑 fd.py(飯店)、fz.py(福正宮)、near.py、kl.py(基隆河沿岸,會讓地形讓開河道)。
"""
import json,math,os,sys,zlib;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np
from PIL import Image,ImageDraw
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter,minimum_filter,maximum_filter,binary_dilation
T='textures/沿線/';rng=np.random.default_rng(41)
def textures():
    # 紅磚立面:8 公尺一張、兩層,橫向長窗與水泥樑
    a=np.ones((256,512,3))*np.array((148,78,58.))+rng.normal(0,9,(256,512,1));a[::8]*=.82
    g=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(g)
    for y in(0,128):
        d.rectangle((0,y,511,y+13),fill=(150,146,138))
        for x in(28,284): d.rectangle((x,y+38,x+200,y+96),fill=(46,54,58));[d.line((q,y+38,q,y+96),fill=(120,118,112),width=4) for q in range(x,x+201,50)];d.line((x,y+58,x+200,y+58),fill=(120,118,112),width=3)
    g.save(T+'活動中心_立面.png')
    a=np.ones((128,128,3))*np.array((128,126,118.))+rng.normal(0,12,(128,128,1));a[:10]*=1.2;a[:,::43]*=.6;Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+'水池_石岸.png')
    # 池水:深綠,帶細微波紋
    n=gaussian_filter(rng.normal(0,1,(256,256)),(2,7),mode='wrap');n/=n.std();Image.fromarray(np.clip(np.array((84,112,84.))+n[...,None]*5,0,255).astype('uint8')).save(T+'水池_水面.png')
textures()
if '--tex' in sys.argv: sys.exit()
import scene_cli as cli
from retex import *
from osm_buildings import min_area_rect,polygon_area,latlon_to_en
def grab(f,a,b): t=open(SP+'/'+f,encoding='utf-8').read();i=t.index(a);return t[i:t.index(b,i)]
exec(grab('gen_line.py','def emit(','for b_ in sorted(B'));exec(grab('depot.py','def rects(',"O.append('#地面(道碴)')"));exec(grab('fill.py','def cor(','OB=[]'));exec(grab('hs.py','def low(','for e in D:'))
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
OUT='地形_劍潭山.txt';HF='地形_劍潭山_高度.txt';FF='地形_劍潭山_樹林高度.txt';PF='地形_劍潭山_水池.txt';GF='地形_劍潭山_公園.txt'
A0='25.0657556 121.5181223';ANCHOR='import 沿線_民權西路至劍潭_校正.txt '+A0;IMP='import %s %s'%(OUT,A0)
STEP=10.;X=np.arange(-1900,-539,STEP);Z=np.arange(1000,2921,STEP);GX,GZ=np.meshgrid(X,Z);GP=np.c_[GX.ravel(),GZ.ravel()]
ease=lambda v,a,b:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(v,float)-a)/(b-a),0,1))
def grid(P,A):
    """格點陣列 A 在各點的內插值"""
    P=np.atleast_2d(np.asarray(P,float));i=np.clip((P[:,0]-X[0])/STEP,0,len(X)-1.001);j=np.clip((P[:,1]-Z[0])/STEP,0,len(Z)-1.001);a,b=i.astype(int),j.astype(int);u,v=i-a,j-b
    return (A[b,a]*(1-u)+A[b,a+1]*u)*(1-v)+(A[b+1,a]*(1-u)+A[b+1,a+1]*u)*v
def signed(P,poly):
    """點到多邊形邊界的距離,內部為正"""
    a=np.asarray(poly,float);b=np.roll(a,-1,0);d=np.full(len(P),1e9);c=np.zeros(len(P),bool)
    for p,q in zip(a,b):
        v=q-p;t=np.clip(((P-p)@v)/max(v@v,1e-9),0,1);d=np.minimum(d,np.hypot(*(P-p-t[:,None]*v).T))
        if p[1]!=q[1]: k=(p[1]>P[:,1])!=(q[1]>P[:,1]);c^=k&(P[:,0]<p[0]+(P[:,1]-p[1])/(q[1]-p[1])*(q[0]-p[0]))
    return np.where(c,d,-d)
# 山腳線:中山北路四、五段東緣與北安路北緣(依 OSM);北端依等高線
HILL=[(-735,1262),(-725,1300),(-705,1367),(-655,1545),(-643,1600),(-641,1660),(-662,1714),(-718,1797),(-768,1890),(-770,2050),(-788,2130),(-788,2200),(-806,2262),(-858,2342),(-898,2402),(-950,2482),(-985,2560),(-1005,2680),(-1015,2930),(-1910,2930),(-1910,1370),(-1159,1370),(-1060,1337),(-922,1234),(-862,1230),(-790,1226),(-752,1240)]
# 陸地範圍:基隆河北岸(依國土測繪等高線的 0 公尺線)
LAND=[(-530,1000),(-948,1000),(-948,1069),(-946,1156),(-1000,1205),(-1106,1281),(-1200,1305),(-1452,1322),(-1920,1322),(-1920,2940),(-530,2940)]
DI=signed(GP,HILL).reshape(GX.shape);DL=signed(GP,LAND).reshape(GX.shape)
# 飯店平台:主樓中心、前方(+z)與左方(+x)的方向;fd.py 用同一組
HC=np.array((-824.5,1428.));HT=math.radians(158.2);HF_=np.array((math.sin(HT),math.cos(HT)));HX=np.array((math.cos(HT),-math.sin(HT)));PLAT=24.5
hloc=lambda P:((np.asarray(P)-HC)@HX,(np.asarray(P)-HC)@HF_)
# ---- 既有場景(不含本程式的輸出)
TEMPLE=(-653.,-638.,1598.,1632.)                                 # 福正宮(fz.py)的廟埕:整平、不種樹,OSM 的廟房由 福正宮.txt 負責
PAD=(GX>TEMPLE[0])&(GX<TEMPLE[1]-5)&(GZ>TEMPLE[2])&(GZ<TEMPLE[3])
def blank(f): return open(f,encoding='utf-8',newline='').read() if os.path.exists(f) else None
OWN=[OUT,'圓山飯店.txt','圓山飯店牌樓.txt','福正宮.txt'];old={f:blank(f) for f in OWN}
for f in OWN:
    if old[f] is not None: open(f,'w').close()
try: s_,_=cli.parse('scene.txt')
finally:
    for f in OWN:
        if old[f] is not None: open(f,'w',encoding='utf-8',newline='').write(old[f])
TK=np.array([g.get_position_orientation(t)[0] for r in cli.split_routes(s_)[:2] for _,g in r for t in np.arange(0,g.length,5.)])[:,[0,2]]
TK=TK[(TK[:,0]>-1500)&(TK[:,0]<0)&(TK[:,1]>600)&(TK[:,1]<3400)];TT=cKDTree(TK);DT=TT.query(GP)[0].reshape(GX.shape)
FP=[];OBJ=[];TOPL=np.full(GX.shape,np.nan);LOWS=np.zeros(GX.shape,bool)
for l,b in s_.buildings:
    x,y,z,ry,w,d,h=[float(b[i]) for i in(1,2,3,5,7,8,9)];l=str(l);t=str(b[16])
    if not(-2100<x<-350 and 800<z<3100) or '近軌' in l: continue
    if ('基隆河沿岸' in l or '承德橋' in l) and '河水' not in t: continue        # kl.py 的物件只看河面
    r=math.radians(ry);c,s=math.cos(r),math.sin(r)
    if (w*d>1200 or '河水' in t) and y+h<1.2:                                   # 既有的大片地面與河面
        dx,dz=GX-x,GZ-z;k=(abs(dx*c-dz*s)<w/2)&(abs(dx*s+dz*c)<d/2)
        if y+h<-1.5: LOWS|=k
        else: TOPL=np.where(k,np.fmax(TOPL,y+h),TOPL)
        continue
    if '高速' in l or '高架橋' in l: continue
    nu,nv=max(2,int(w/8)+2),max(2,int(d/8)+2);FP+=[(x+u*w*c+v*d*s,z-u*w*s+v*d*c) for u in np.linspace(-.5,.5,nu) for v in np.linspace(-.5,.5,nv)]
    if h>1.5: OBJ.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,ry)))
DO=cKDTree(np.array(FP)).query(GP)[0].reshape(GX.shape);OT=cKDTree(np.array([o[:2] for o in OBJ]));OR=max(o[2] for o in OBJ);SLAB=np.isfinite(TOPL)
LOWS&=~SLAB;L0=np.where(SLAB,TOPL,-.35)                            # 平地高度
LG=gaussian_filter(minimum_filter(L0,5),1.)-.12;LR=gaussian_filter(maximum_filter(L0,5),2.)     # 地形面在既有地面之下,路面在其上
# ---- 坡高
D=json.load(open(SP+'/ys_dem.json'));dx,dz,dh=np.array(D['x']),np.array(D['z']),np.maximum(np.array(D['h'],float),0)
rows=np.array([np.interp(X,dx,q) for q in dh]) if dx[0]<dx[-1] else None;DEM=gaussian_filter(np.array([np.interp(Z,dz,c) for c in rows.T]).T,1.4)
G0=np.maximum(DEM-5.5,0)*ease(DI,-2,42)*ease(DO,8,42)*ease(GX,-1890,-1700)*ease(GZ,2915,2740)
hx,hz=hloc(GP);hx,hz=hx.reshape(GX.shape),hz.reshape(GX.shape)
prof=np.interp(hz,[-130,-95,-78,62,140,171,190],[37,31,PLAT,PLAT,15.5,12.5,10])      # 前方庭園往牌樓緩降
def boxd(x0,x1,z0,z1): return np.hypot(np.maximum(np.maximum(x0-hx,hx-x1),0),np.maximum(np.maximum(z0-hz,hz-z1),0))
hw=np.interp(hz,[-95,60,171],[66,66,24]);dd=np.hypot(np.maximum(abs(hx)-hw,0),np.maximum(np.maximum(-95-hz,hz-178),0));k=ease(dd,34,3);G0=G0*(1-k)+prof*k
G=G0.copy()
# ---- 道路
E_=json.load(open(SP+'/ys.json',encoding='utf-8'));KW={'trunk':(5,2),'primary':(5,2),'primary_link':(4,1),'secondary':(4,2),'tertiary':(3,2),'unclassified':(1,2),'residential':(1,2),'service':(0,1)}
geo=lambda e:np.array([W(*o) for o in e['g']]);O=[];RS=[];cnt={};add=lambda k:cnt.__setitem__(k,cnt.get(k,0)+1)
def slab(P,Q,w,h,tex,uv,ext=.5,k='R'):
    d=Q-P;H=math.hypot(d[0],d[2]);rx=math.atan2(d[1],H);n=np.array([-d[0]/H*math.sin(rx),math.cos(rx),-d[2]/H*math.sin(rx)]);c=(P+Q)/2-n*h
    O.append((k,'building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f 沿線/%s %s'%(c[0],c[1],c[2],math.degrees(rx),math.degrees(math.atan2(d[0],d[2])),w,np.linalg.norm(d)+ext,h,tex,uv)))
def hit(A,c,R,L,T,RM): return any(math.hypot(L[k][0]-c[0],L[k][1]-c[1])<L[k][2]+R and sat(A,L[k][3]) for k in T.query_ball_point(c,R+RM))
def resample(P,step=11.):
    S=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))];n=max(1,math.ceil(S[-1]/step));q=np.unique(np.r_[np.linspace(0,S[-1],n+1),S]);q=q[np.r_[True,np.diff(q)>1.5]]
    return np.c_[np.interp(q,S,P[:,0]),np.interp(q,S,P[:,1])]
sg=lambda p,poly:signed(np.atleast_2d(np.asarray(p,float)),poly)[0]
def zone(p):                                              # 次要道路只做山坡與活動中心一帶
    return sg(p,HILL)>-4 or (-690<p[0]<-545 and 1290<p[1]<1560)
WAYS=[e for e in E_ if e['t'].get('highway') in KW and e['t'].get('tunnel')!='yes']
for m,e in enumerate(sorted(WAYS,key=lambda e:(KW[e['t']['highway']][0],e['id']))):
    t=e['t'];kd,ln=KW[t['highway']];ln=int(t.get('lanes',ln));P=geo(e)
    if t.get('bridge')=='yes': continue
    if t.get('name')=='中山橋' or '承德' in t.get('name','') or '基河' in t.get('name','') or '通河' in t.get('name',''): continue
    w=3.4*ln+1.4 if kd>=3 else 5.6 if kd else 4.4;tex=('匝道' if ln==1 else '道路_單向%d'%min(ln,3)) if kd>=3 else '巷道'
    Q=resample(P);g=grid(Q,G0)+grid(Q,LR)
    if len(Q)>4: g[1:-1]=(g[:-2]+2*g[1:-1]+g[2:])/4
    top=.05+.02*kd+.006*(m%4)
    for i in range(len(Q)-1):
        a,b=Q[i],Q[i+1];c=(a+b)/2;L=float(np.hypot(*(b-a)))
        if L<.5 or not(-1700<c[0]<-545 and 1175<c[1]<2500) or TT.query(c)[0]<w/2+7 or sg(c,LAND)<4: continue
        if kd<3 and not zone(c): continue
        lx,lz=hloc(c)
        if abs(lx)<55 and -92<lz<56 or abs(lx)<17 and lz<144 and lz>50: continue                                 # 飯店平台的鋪面在 圓山飯店.txt
        if hit(cor(c[0],c[1],w*.8,L*.3,math.degrees(math.atan2(*(b-a)))),c,L,OBJ,OT,OR): add('道路讓開既有物件');continue
        slab(np.array((a[0],g[i]+top,a[1])),np.array((b[0],g[i+1]+top,b[1])),w,.5,'道路_'+tex+'.png' if tex=='巷道' and False else tex+'.png','0 0 0 2 4 %.2f'%(3*L/9));add('道路段')
        RS.append((*a,*b,w/2,g[i]-grid(a,LR)[0],g[i+1]-grid(b,LR)[0]))
        if max(RS[-1][5:])>.8: slab(np.array((a[0],g[i]+top-.45,a[1])),np.array((b[0],g[i+1]+top-.45,b[1])),w-.1,2.4,'混凝土長面.jpg','%.1f 0 0 2 %.2f 0.9'%(rng.random(),w/6),k='W')
RS=np.array(RS);RA,RB,RW=RS[:,:2],RS[:,2:4],RS[:,4];RT_=cKDTree((RA+RB)/2);RM=np.hypot(*(RB-RA).T).max()/2
def road(p,far=40):
    k=np.array(RT_.query_ball_point(p,RM+far),int)
    if not len(k): return 1e9,0.
    d=RB[k]-RA[k];u=np.clip(((p-RA[k])*d).sum(1)/np.maximum((d**2).sum(1),1e-6),0,1);q=np.hypot(*(RA[k]+d*u[:,None]-p).T)-RW[k];j=q.argmin();return q[j],RS[k[j],5]*(1-u[j])+RS[k[j],6]*u[j]
RD=np.full(G.shape,1e9)
for j,i in np.argwhere(DL>-5):
    RD[j,i],h=road(GP[j*len(X)+i])
    if RD[j,i]<15 and G0[j,i]>.05: k=ease(RD[j,i],7,15);G[j,i]=G[j,i]*k+h*(1-k)
# ---- 新生高架道路:依 OSM 走向,往南跨河接到國道下方;高度與橋墩位置是示意
for e in WAYS:
    t=e['t']
    if t.get('name')!='新生高架道路': continue
    Q=resample(geo(e),18.);w=3.4*int(t.get('lanes',2))+1.6;hy=np.interp(Q[:,1],[1300,1454,1562],[9.5,6.2,.35])+grid(Q,LR)
    for i in range(len(Q)-1):
        a,b=Q[i],Q[i+1];c=(a+b)/2;L=float(np.hypot(*(b-a)))
        if L<.5 or not 985<c[1]<1564: continue
        if t.get('bridge')!='yes' and c[1]>1562: continue
        P,R=np.array((a[0],hy[i],a[1])),np.array((b[0],hy[i+1],b[1]))
        slab(P,R,w,.12,'道路_單向%d.png'%min(int(t.get('lanes',2)),3),'0 0 0 2 4 %.2f'%(3*L/9),k='E');slab(P-(0,.12,0),R-(0,.12,0),w,1.3,'混凝土長面.jpg','%.1f 0.3 0 2 %.2f 0.4'%(rng.random(),L/6),k='V');add('高架路段')
        n=np.array((b[1]-a[1],0,a[0]-b[0]))/L*(w/2-.15)
        for s in(-1,1): slab(P+n*s+(0,.9,0),R+n*s+(0,.9,0),.25,1.,'高架護欄.png','0 0 0 2 %.2f 3'%L,k='U')
        if i%2==0 and hy[i]>5: gy=-11.5 if LOWS[int(np.clip((a[1]-Z[0])/STEP,0,len(Z)-1)),int(np.clip((a[0]-X[0])/STEP,0,len(X)-1))] else grid(a,G)[0]-1;O.append(('P','cylinder %.2f %.2f %.2f 0 0 0 1.1 %.2f 沿線/素面.png 0 0 0 2 8 6'%(a[0],gy,a[1],hy[i]-1.4-gy)));add('高架橋柱')
# ---- 房屋
L='沿線/';HB=[];MIL=[]
ACT={'經國紀念堂':5,'教學大樓':4,'志清大樓':4,'戒菸專線服務中心':3,'住宿大樓':11}
def put(R,n,style,h,v):
    for i,(x,z,w,d,ry) in enumerate(R):
        HB.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,ry,2.5)))
        if style:
            H=n*4.;c=f'{x:.1f} %.2f {z:.1f} 0 {ry%360:.1f} 0 %.1f %.1f %.2f 沿線/%s';L_=['building '+c%(-.4,w,d,H+.4,'%s.png 0 0 0 2 %d %g'%(style,4*max(1,round(max(w,d)/8)),1.5*n)),'building '+c%(H,w+.4,d+.4,.9,'紅磚.png 0 0 0 2 16 1'),'building '+c%(H+.9,w-.6,d-.6,.05,'屋頂.png 0 0 0 2 8 3')]
            if n>3 and i==0: L_.append('building '+c%(H+.9,min(w,14)*.6,min(d,14)*.6,3.4,'紅磚.png 0 0 0 2 6 3'))
        elif n<=2: L_=low(x,z,w,d,ry,n,('公寓_米白','公寓_灰','公寓_粉褐')[v%3])
        else: L_=[f'building {x:.1f} -0.40 {z:.1f} 0 {ry%360:.1f} 0 {w:.1f} {d:.1f} {n*3.3+.4:.2f} '+facade(w,d,min(n,6)*3.3,str(v)).rsplit(' ',1)[0]+f' {3*n}',f'building {x:.1f} {n*3.3:.2f} {z:.1f} 0 {ry%360:.1f} 0 {w+.3:.1f} {d+.3:.1f} 0.8 '+flat('屋頂',max(w,d),4,4,5)]
        for l in L_:
            if l[0]!='#': t=l.split();t[2]='%.2f'%(float(t[2])+h);O.append(('B',' '.join(t)))
for e in E_:
    k=e['t'].get('building');name=e['t'].get('name','')
    if name=='福正宮': G[PAD]=np.minimum(G,.85-LG)[PAD];continue
    if not k or k in('roof','carport','construction','no','train_station'): continue
    P=geo(e);P=P[:-1] if np.hypot(*(P[0]-P[-1]))<.01 else P
    if len(P)<3: continue
    c=P.mean(0);A=polygon_area([tuple(q) for q in P]);act=-680<c[0]<-505 and 1230<c[1]<1415
    if A<45 or not(-1650<c[0]<-505 and 1190<c[1]<2500) or not(act or sg(c,HILL)>3): continue
    lx,lz=hloc(c)
    if abs(lx)<70 and -225<lz<190: continue                                   # 飯店自己的建物
    try: lv=round(float(e['t']['building:levels']))
    except Exception: lv=0
    v=zlib.crc32(str(e['id']).encode());n=lv or (ACT.get(name,3) if act else 1+v%2 if A<250 or k in('yes','temple','shrine') and A<700 else 3 if A<900 else 4)
    mr=min_area_rect([tuple(q) for q in P])
    if A/(mr[2]*mr[3])>(.9 if act else .72) or A<150: R=[(mr[0],mr[1],mr[2],mr[3],-mr[4])]
    else: a,u,w_,q=rects(P);R=[((w_*(x0+x1)/2+u*(z0+z1)/2)[0],(w_*(x0+x1)/2+u*(z0+z1)/2)[1],x1-x0,z1-z0,math.degrees(a)) for x0,x1,z0,z1 in q]
    R=[r for r in R if min(r[2:4])>3 and TT.query(r[:2])[0]>math.hypot(*r[2:4])/2+6 and road(np.array(r[:2]))[0]>min(r[2:4])/2-1.5 and not hit(cor(*r,0),r[:2],math.hypot(*r[2:4])/2,OBJ,OT,OR)]
    if not R: add('略過的房屋');continue
    C=np.vstack([np.vstack([cor(*r),[r[:2]]]) for r in R]);g=grid(C,G)+grid(C,LR);h=float(min(np.median(g),g.min()+5));add('活動中心' if act else '房屋')
    if act: print('  活動中心',name or e['id'],[round(q) for q in c],n,'層',len(R),'塊')
    if g.max()>h+1.5:                                                         # 坡上的房屋:把樓後的山坡挖平
        for q in R:
            ry_=math.radians(q[4]);ex,ez=GX-q[0],GZ-q[1];u_,v_=abs(ex*math.cos(ry_)-ez*math.sin(ry_))-q[2]/2,abs(ex*math.sin(ry_)+ez*math.cos(ry_))-q[3]/2;G[(u_<7)&(v_<7)]=np.minimum(G,h+.3)[(u_<7)&(v_<7)]
    put(R,n,'活動中心_立面' if act or '活動' in name else None,h,v)
    for x,z,w,d,ry in R:
        f=h-float(g.min())+1.2
        if f>1.5: O.append(('F','building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f %.2f 沿線/混凝土長面.jpg %.1f 0 0 2 %.2f %.2f'%(x,h-.4-f,z,ry%360,w-.1,d-.1,f,rng.random(),max(w,d)/6,f/8)))
HT_=cKDTree(np.array([o[:2] for o in HB]));HR=max(o[2] for o in HB)
# ---- 公園草地、水池(活動中心旁)
POND=next(geo(e) for e in E_ if e['t'].get('natural')=='water');pc=POND.mean(0)
PARK=[(-545,1405),(-556,1492),(-585,1535),(-618,1535),(-634,1480),(-664,1362),(-652,1352),(-625,1352),(-610,1392),(-575,1392)]
def patch(f,poly,step,y,note,inner=None):
    x=np.arange(min(p[0] for p in poly)-step,max(p[0] for p in poly)+step*2,step);z=np.arange(min(p[1] for p in poly)-step,max(p[1] for p in poly)+step*2,step);gx,gz=np.meshgrid(x,z);P=np.c_[gx.ravel(),gz.ravel()]
    m=signed(P,poly)>-step*.4;m&=TT.query(P)[0]>13
    A=np.where(m.reshape(gx.shape),y,np.nan);write(f,A,note,step);return x[0],z[0]
def write(f,A,note,step=STEP): open(f,'w',encoding='utf-8',newline='').write('\n'.join([note,'%g'%step]+[' '.join('-' if np.isnan(v) else '%.2f'%v for v in r) for r in A])+'\n')
pl=float(grid(pc,LR)[0]);p0=patch(GF,PARK,4.,pl+.05,'#劍潭活動中心旁公園草地,由 tools/scene_gen/ys.py 產生');w0=patch(PF,[tuple(p) for p in POND[:-1]],2.,pl+.14,'#劍潭活動中心水池水面(輪廓:OSM),由 tools/scene_gen/ys.py 產生')
for a,b in zip(POND[:-1],POND[1:]):
    if np.hypot(*(b-a))>.4: slab(np.array((a[0],pl+.5,a[1])),np.array((b[0],pl+.5,b[1])),1.1,.6,'水池_石岸.png','%.2f 0 0 2 %.2f 1'%(rng.random(),2*np.hypot(*(b-a))),1.,k='Q')
# ---- 樹林
def poly(keys):
    im=Image.new('L',(len(X),len(Z)));d=ImageDraw.Draw(im)
    for e in E_:
        if any(e['t'].get(a)==b for a,b in keys) and len(e['g'])>2: d.polygon([((x-X[0])/STEP,(z-Z[0])/STEP) for x,z in geo(e)],fill=255)
    return np.asarray(im)>0
OPEN=poly([('landuse','farmland'),('landuse','cemetery'),('leisure','pitch'),('leisure','swimming_pool')])
DB=cKDTree(np.array([o[:2] for o in HB+OBJ])).query(GP)[0].reshape(G.shape);HOTEL=(dd<4)&(hz>-93)
M=(DB>17)&(RD>5)&(G0>1.6)&(DI>9)&~OPEN&~HOTEL;m=gaussian_filter(M.astype(float),.7)*(RD>3)*~HOTEL*~PAD
TOP=G+LG-.5-1.2+7.5*m+m*gaussian_filter(rng.normal(0,1,G.shape),1.)*3.
NEED=binary_dilation((~SLAB|(G>.02)),iterations=1)
Hh=G+LG;bank=ease(DL,0,-22);Hh=Hh*(1-bank)-11.6*bank                          # 河岸往水面下降
keep=NEED&(DT>26)&(DL>-34)&~LOWS&~(SLAB&(DO<7)&(G<.02));H=np.where(keep,Hh,np.nan)
near=(gaussian_filter((m>.12).astype(float),.9)>.05)&(DT>30);TOP[~near]=np.nan
write(HF,H,'#劍潭山高度(公尺),由 tools/scene_gen/ys.py 產生;高程來源 NASA SRTM(公有領域),飯店平台依國土測繪中心等高線')
write(FF,TOP,'#劍潭山樹冠高度(公尺),由 tools/scene_gen/ys.py 產生')
# ---- 單棵樹
TR=[]
def tree(p,a,b,clear=2.2,r=2.):
    p=np.asarray(p,float)
    if TT.query(p)[0]<9 or road(p)[0]<clear or sg(p,LAND)<3 or TEMPLE[0]<p[0]<TEMPLE[1] and TEMPLE[2]+4<p[1]<TEMPLE[3]: return
    if any(hit(cor(p[0],p[1],3,3,0),p,2.2,L_,T_,R_) for L_,T_,R_ in((HB,HT_,HR),(OBJ,OT,OR))): return
    if any(math.hypot(q[0]-p[0],q[1]-p[1])<r for q in tree.near(p)): return
    tree.g.setdefault((int(p[0]//10),int(p[1]//10)),[]).append(p);TR.append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png'%(p[0],grid(p,G)[0]+grid(p,LG)[0]-.2,p[1],rng.uniform(a,b)))
tree.g={};tree.near=lambda p:[q for i in(-1,0,1) for j in(-1,0,1) for q in tree.g.get((int(p[0]//10)+i,int(p[1]//10)+j),[])]
E=np.array(HILL[1:18]);Q=resample(E,7.)
for off,a,b in((6,7,10),(14,9,13),(24,10,14)):                                # 沿山腳三排
    for i in range(len(Q)-1):
        d=Q[i+1]-Q[i];n=np.array((-d[1],d[0]))/max(np.hypot(*d),.1);n=n if sg(Q[i]+n*5,HILL)>sg(Q[i]-n*5,HILL) else -n;p=Q[i]+n*off+rng.uniform(-2,2,2)
        lx,lz=hloc(p)
        if Q[i][1]<2420 and not(abs(lx)<32 and lz>55): tree(p,a,b,2.5,5.)
for x in np.arange(X[0]+200,-600,16.):                                        # 林緣與房屋之間
    for z in np.arange(1190,2700,16.):
        p=np.array((x,z))+rng.uniform(-6,6,2);c=grid(p,m)[0];lx,lz=hloc(p)
        if x>-1250 and sg(p,HILL)>8 and c<.55 and rng.random()<.6 and not(abs(lx)<62 and -95<lz<176) and grid(p,OPEN.astype(float))[0]<.3: tree(p,6,10,2.5,6.)
for i in range(420):                                                          # 水池與公園
    p=np.array((rng.uniform(-665,-545),rng.uniform(1345,1535)));k=sg(p,POND[:-1])
    if sg(p,PARK)>1 and k<-3: tree(p,6.5,10,2.5,7.5)
for s in(-1,1):                                                               # 飯店庭園兩側
    for q in np.arange(62,165,8.): tree(HC+HX*s*(float(np.interp(q,[62,165],[52,20]))+rng.uniform(-2,2))+HF_*q,6,9,1.5,5.)
key=lambda q:(q[0],q[1].split()[0],next(w for w in q[1].split() if w.endswith(('.png','.jpg'))))
WATER='building -1445 -11.75 1110 0 0 0 920 440 9.7 沿線/河水.png 0 0 0 2 176 64'
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(['#劍潭山、圓山飯店周邊(世界座標子場景),由 tools/scene_gen/ys.py 產生','#高程來源 NASA SRTM(公有領域);道路、房屋、水池輪廓: © OpenStreetMap contributors (ODbL);未標樓層者為估計,樹是示意',
 'terrain %s %g 0 %g 沿線/草地.png 48'%(HF,X[0],Z[0]),'terrain %s %g 0 %g 沿線/樹冠.png 30'%(FF,X[0],Z[0]),'terrain %s %g 0 %g 沿線/綠地.png 24'%(GF,*p0),'terrain %s %g 0 %g 沿線/水池_水面.png 14'%(PF,*w0),'#基隆河(圓山以東)',WATER]+[l for _,l in sorted(O,key=key)]+['#樹']+TR)+'\n')
print(cnt,'物件',len(O),'樹',len(TR),'最高 %.0f'%np.nanmax(H))
for n,p in(('劍潭站東 -850,2050',(-850,2050)),('山頂 -1128,2051',(-1128,2051)),('飯店',HC),('牌樓',(-768,1266)),('劍潭路口',(-735,2030))): print(' ',n,round(float(grid(p,G)[0]),1),'地面',round(float(grid(p,LR)[0]),2))
raw=open('scene.txt',encoding='utf-8',newline='').read()
if IMP not in raw:
    NL='\r\n' if '\r\n' in raw else '\n';assert ANCHOR in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(ANCHOR,ANCHOR+NL+IMP,1))
