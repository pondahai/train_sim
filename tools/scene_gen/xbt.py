"""新北投站周圍的山坡:產生 地形_新北投.txt 與兩個高度格檔(坡面、樹林),連同坡上的道路、房屋與樹。

高程來自 xbt_dem.json(NASA SRTM),道路、房屋、樹林範圍來自 xbt.json(OSM)。既有物件不動:
軌道兩旁與既有房屋、道路底下維持平地,往外漸漸接到實際地勢。先跑 nxb.py;軌道或支線房屋改了就重跑本程式。
"""
import json,math,os,sys,zlib;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np,scene_cli as cli
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
from PIL import Image,ImageDraw
from retex import *
from osm_buildings import min_area_rect,polygon_area,latlon_to_en
def grab(f,a,b): t=open(SP+'/'+f,encoding='utf-8').read();i=t.index(a);return t[i:t.index(b,i)]
exec(grab('gen_line.py','def emit(','for b_ in sorted(B'));exec(grab('depot.py','def rects(',"O.append('#地面(道碴)')"));exec(grab('fill.py','def cor(','OB=[]'));exec(grab('hs.py','def low(','for e in D:'))
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
OUT='地形_新北投.txt';HF='地形_新北投_高度.txt';FF='地形_新北投_樹林高度.txt';ANCHOR='import 新北投支線.txt 25.0657556 121.5181223';IMP='import %s 25.0657556 121.5181223'%OUT
rng=np.random.default_rng(31);STEP=10.;X=np.arange(150,2801,STEP);Z=np.arange(6900,9101,STEP);GX,GZ=np.meshgrid(X,Z);GP=np.c_[GX.ravel(),GZ.ravel()]
ease=lambda v,a,b:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(v,float)-a)/(b-a),0,1))
def grid(P,A):
    """格點陣列 A 在各點的內插值"""
    P=np.atleast_2d(np.asarray(P,float));i=np.clip((P[:,0]-X[0])/STEP,0,len(X)-1.001);j=np.clip((P[:,1]-Z[0])/STEP,0,len(Z)-1.001);a,b=i.astype(int),j.astype(int);u,v=i-a,j-b
    return (A[b,a]*(1-u)+A[b,a+1]*u)*(1-v)+(A[b+1,a]*(1-u)+A[b+1,a+1]*u)*v
# ---- 軌道與既有物件(都維持平地)
old=open(OUT,encoding='utf-8').read() if os.path.exists(OUT) else None
if old: open(OUT,'w').close()
try: s_,_=cli.parse('scene.txt')
finally:
    if old: open(OUT,'w',encoding='utf-8',newline='').write(old)
TK=np.array([g.get_position_orientation(t)[0] for r in cli.split_routes(s_) for _,g in r for t in np.arange(0,g.length,5.)])[:,[0,2]]
TK=TK[(TK[:,0]>-300)&(TK[:,0]<3300)&(TK[:,1]>6400)&(TK[:,1]<9600)];TT=cKDTree(TK);DT=TT.query(GP)[0].reshape(GX.shape)
FP=[];OBJ=[]
for l,b in s_.buildings:
    x,y,z,ry,w,d,h=[float(b[i]) for i in(1,2,3,5,7,8,9)]
    if not(0<x<2950 and 6750<z<9250) or (w*d>800 and y+h<.6): continue
    r=math.radians(ry);nu,nv=max(2,int(w/10)+2),max(2,int(d/10)+2);FP+=[(x+u*w*math.cos(r)+v*d*math.sin(r),z-u*w*math.sin(r)+v*d*math.cos(r)) for u in np.linspace(-.5,.5,nu) for v in np.linspace(-.5,.5,nv)]
    if h>2 or '道路' in str(b[16]) or '巷道' in str(b[16]): OBJ.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,ry)))
DO=cKDTree(np.array(FP)).query(GP)[0].reshape(GX.shape);OT=cKDTree(np.array([o[:2] for o in OBJ]));OR=max(o[2] for o in OBJ)
# ---- 坡高:扣掉軌道沿線本身的地面高程(北投站約 12、新北投站約 25 公尺)
D=json.load(open(SP+'/xbt_dem.json'));dx,dz,dh=np.array(D['x']),np.array(D['z']),np.maximum(np.array(D['h'],float),0)
rows=np.array([np.interp(X,dx,q) for q in dh]);DEM=gaussian_filter(np.array([np.interp(Z,dz,c) for c in rows.T]).T,3.2)
BASE=np.interp(GX,[1500,2177],[25,12])
FLAT=ease(DT,90,330)*ease(DO,10,130)
G0=np.maximum(DEM-BASE,0)*FLAT*ease(GX,2790,2450)*ease(GZ,6910,7200)*ease(GZ,9095,8950)
G=G0.copy()
# ---- 道路:路面取平滑後的坡高,路旁地面整平到路緣
E_=json.load(open(SP+'/xbt.json',encoding='utf-8'));KW={'trunk':(5,3),'primary':(5,3),'secondary':(4,3),'tertiary':(3,2),'unclassified':(1,2),'residential':(1,2),'living_street':(1,2),'tertiary_link':(3,1)}
geo=lambda e:np.array([W(*o) for o in e['g']]);O=[];RS=[];nr=0
def slab(P,Q,w,h,tex,uv,ext=.5):
    d=Q-P;H=math.hypot(d[0],d[2]);rx=math.atan2(d[1],H);n=np.array([-d[0]/H*math.sin(rx),math.cos(rx),-d[2]/H*math.sin(rx)]);c=(P+Q)/2-n*h
    O.append(('R' if h<1 else 'W','building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f 沿線/%s %s'%(c[0],c[1],c[2],math.degrees(rx),math.degrees(math.atan2(d[0],d[2])),w,np.linalg.norm(d)+ext,h,tex,uv)))
inside=lambda p,m=30:X[0]+m<p[0]<X[-1]-m and Z[0]+m<p[1]<Z[-1]-m
def hit(A,c,R,L,T,RM):
    return any(math.hypot(L[k][0]-c[0],L[k][1]-c[1])<L[k][2]+R and sat(A,L[k][3]) for k in T.query_ball_point(c,R+RM))
for m,e in enumerate(sorted((e for e in E_ if e['t'].get('highway') in KW and e['t'].get('tunnel')!='yes'),key=lambda e:(KW[e['t']['highway']][0],e['id']))):
    t=e['t'];kd,ln=KW[t['highway']];ln=int(t.get('lanes',ln));ow=t.get('oneway')=='yes';P=geo(e);w=3.4*ln+1.2 if kd>=3 else 6.
    tex=('匝道' if ln==1 else '道路_單向%d'%min(ln,3)) if ow else '道路' if kd>=3 else '巷道'
    S=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))];n=max(1,math.ceil(S[-1]/11));q=np.unique(np.r_[np.linspace(0,S[-1],n+1),S]);q=q[np.r_[True,np.diff(q)>1.5]];Q=np.c_[np.interp(q,S,P[:,0]),np.interp(q,S,P[:,1])];g=grid(Q,G0)
    if len(q)>4: g[1:-1]=(g[:-2]+2*g[1:-1]+g[2:])/4
    top=-.15+.012*(kd-3)+.007*(m%5)
    for i in range(len(Q)-1):
        a,b=Q[i],Q[i+1];c=(a+b)/2;L=float(np.hypot(*(b-a)))
        if L<.5 or not(inside(a) and inside(b)) or TT.query(c)[0]<w/2+9: continue
        if hit(cor(c[0],c[1],w*.8,L*.3,math.degrees(math.atan2(*(b-a)))),c,L,OBJ,OT,OR): continue      # 既有道路或房屋已在這裡
        slab(np.array((a[0],g[i]+top,a[1])),np.array((b[0],g[i+1]+top,b[1])),w,.4,tex+'.png','0 0 0 2 4 %.2f'%(3*L/9));nr+=1
        RS.append((*a,*b,w/2,g[i],g[i+1]))
        if max(g[i],g[i+1])>.6: slab(np.array((a[0],g[i]+top-.35,a[1])),np.array((b[0],g[i+1]+top-.35,b[1])),w-.1,2.4,'混凝土長面.jpg','%.1f 0 0 2 %.2f 0.9'%(rng.random(),w/6))
RS=np.array(RS);RA,RB,RW=RS[:,:2],RS[:,2:4],RS[:,4];RT_=cKDTree((RA+RB)/2);RL=np.hypot(*(RB-RA).T);RM=RL.max()/2
def road(p,far=30):
    k=np.array(RT_.query_ball_point(p,RM+far),int)
    if not len(k): return 1e9,0.
    d=RB[k]-RA[k];u=np.clip(((p-RA[k])*d).sum(1)/np.maximum((d**2).sum(1),1e-6),0,1);q=np.hypot(*(RA[k]+d*u[:,None]-p).T)-RW[k];j=q.argmin();return q[j],RS[k[j],5]*(1-u[j])+RS[k[j],6]*u[j]
RD=np.full(G.shape,1e9)
for j,i in np.argwhere(G0>.05):
    RD[j,i],h=road(GP[j*len(X)+i])
    if RD[j,i]<14: k=ease(RD[j,i],7,14);G[j,i]=G[j,i]*k+(h+.1)*(1-k)
print('道路段',nr)
# ---- 房屋:OSM 輪廓,已有房屋的略過;同一棟取平均坡高並補基座
L='沿線/';nb=0;HB=[]                                      # emit() 用的貼圖資料夾
for e in E_:
    k=e['t'].get('building')
    if not k or k in('roof','carport','construction','no','train_station'): continue
    P=geo(e);P=P[:-1] if np.hypot(*(P[0]-P[-1]))<.01 else P
    if len(P)<3: continue
    c=P.mean(0);A=polygon_area([tuple(q) for q in P])
    if A<45 or not inside(c,60) or TT.query(c)[0]>1000: continue
    try: lv=round(float(e['t']['building:levels']))
    except Exception: lv=0
    v=zlib.crc32(str(e['id']).encode());n=lv or (1 if k in('industrial','warehouse','shed','service','garage') else 4 if k in('school','college','public','hospital') else 1+v%3 if A<90 else 7+v%4 if k in('apartments','hotel') and A>350 else (4,4,5,3,3)[v%5])
    mr=min_area_rect([tuple(q) for q in P])
    if A/(mr[2]*mr[3])>.72 or A<150: R=[(mr[0],mr[1],mr[2],mr[3],-mr[4])]
    else: a,u,w_,q=rects(P);R=[((w_*(x0+x1)/2+u*(z0+z1)/2)[0],(w_*(x0+x1)/2+u*(z0+z1)/2)[1],x1-x0,z1-z0,math.degrees(a)) for x0,x1,z0,z1 in q]
    R=[r for r in R if min(r[2:4])>3 and TT.query(r[:2])[0]>math.hypot(*r[2:4])/2+8 and road(np.array(r[:2]))[0]>min(r[2:4])/2-1.5 and not hit(cor(*r,1),r[:2],math.hypot(*r[2:4])/2,OBJ,OT,OR)]
    if not R: continue
    C=np.vstack([np.vstack([cor(*r),[r[:2]]]) for r in R]);g=grid(C,G);h=float(np.median(g)+g.max())/2;nb+=1
    for x,z,w,d,ry in R:
        HB.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,ry,2.5)))
        L_=low(x,z,w,d,ry,n,('公寓_米白','公寓_灰','公寓_粉褐')[v%3]) if n<=2 else low(x,z,w,d,ry,n,'辦公_灰') if k in('school','college','office','hospital','public') else emit(x,z,w,d,ry-180,n,'osm')
        for l in L_:
            if l[0]=='#': continue
            t=l.split();t[2]='%.2f'%(float(t[2])+h);O.append(('B',' '.join(t)))
        f=h-float(g.min())+1.2
        if f>1.5: O.append(('F','building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f %.2f 沿線/混凝土長面.jpg %.1f 0 0 2 %.2f %.2f'%(x,h-.4-f,z,ry%360,w-.1,d-.1,f,rng.random(),max(w,d)/6,f/8)))
print('房屋',nb)
HT=cKDTree(np.array([o[:2] for o in HB]));HR=max(o[2] for o in HB)
# ---- 樹林:有坡、離房屋道路夠遠,或 OSM 標為樹林的地方;m 為 0~1 的覆蓋程度
def poly(keys):
    im=Image.new('L',(len(X),len(Z)));d=ImageDraw.Draw(im)
    for e in E_:
        if any(e['t'].get(a)==b for a,b in keys): d.polygon([((x-X[0])/STEP,(z-Z[0])/STEP) for x,z in geo(e)],fill=255)
    return np.asarray(im)>0
WD=poly([('natural','wood'),('landuse','forest')]);OPEN=poly([('landuse','farmland'),('landuse','cemetery'),('leisure','pitch'),('leisure','golf_course'),('natural','water'),('natural','grassland'),('leisure','track')])
allb=np.vstack([np.array([o[:2] for o in HB]),np.array([o[:2] for o in OBJ])]);DB=cKDTree(allb).query(GP)[0].reshape(G.shape)
M=((DB>26)&(RD>7)&(G0>2.5)|WD&(DB>14)&(RD>5)&(G0>1.2))&~OPEN;m=gaussian_filter(M.astype(float),.8)*(RD>4)
# 樹冠面比坡面高約 3 公尺,邊緣沉到坡面下,兩片相交處就是林緣
TOP=G-.5-1.2+4.4*m+m*gaussian_filter(rng.normal(0,1,G.shape),1.1)*2.2
keep=(DT>28)&((DO>9)|(G<.02));H=np.where(keep,G-.5,np.nan)
near=gaussian_filter((m>.12).astype(float),.9)>.05;TOP[~near]=np.nan
def write(f,A,note):
    open(f,'w',encoding='utf-8',newline='').write('\n'.join([note,'%g'%STEP]+[' '.join('-' if np.isnan(v) else '%.1f'%v for v in r) for r in A])+'\n')
write(HF,H,'#新北投站周圍山坡高度(公尺),由 tools/scene_gen/xbt.py 產生;高程來源 NASA SRTM(公有領域)')
write(FF,TOP,'#新北投站周圍樹林的樹冠高度(公尺),由 tools/scene_gen/xbt.py 產生')
# ---- 單棵樹:林緣與房屋之間
TR=[]
for x in np.arange(X[0]+20,X[-1]-20,17.):
    for z in np.arange(Z[0]+20,Z[-1]-20,17.):
        p=np.array((x,z))+rng.uniform(-7,7,2);g=grid(p,G)[0];c=grid(p,m)[0];d=TT.query(p)[0]
        if g<.8 or d>900 or c>.6 or rng.random()<(.35 if c>.1 else .62) or road(p)[0]<2.5 or grid(p,OPEN.astype(float))[0]>.3: continue
        if any(hit(cor(p[0],p[1],3,3,0),p,2.2,L,T,r) for L,T,r in((HB,HT,HR),(OBJ,OT,OR))): continue
        TR.append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png'%(p[0],g-.7,p[1],rng.uniform(5,9)))
key=lambda q:(q[0],q[1].split()[10])
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(['#新北投站周圍的山坡、坡上道路與房屋(世界座標子場景),由 tools/scene_gen/xbt.py 產生','#高程來源 NASA SRTM(公有領域);道路、房屋輪廓: © OpenStreetMap contributors (ODbL);未標樓層者為估計,樹是示意',
 'terrain %s %g 0 %g 沿線/草地.png 48'%(HF,X[0],Z[0]),'terrain %s %g 0 %g 沿線/樹冠.png 32'%(FF,X[0],Z[0])]+[l for _,l in sorted(O,key=key)]+['#坡上的樹']+TR)+'\n')
print('物件',len(O),'樹',len(TR),'最高 %.0f'%np.nanmax(H))
raw=open('scene.txt',encoding='utf-8',newline='').read()
if IMP not in raw:
    NL='\r\n' if '\r\n' in raw else '\n';assert ANCHOR in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(ANCHOR,ANCHOR+NL+IMP,1))
