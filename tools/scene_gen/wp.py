"""中山水管橋(基隆河,捷運橋上游側約 60 公尺,雙塔斜張的自來水管橋):產生 中山水管橋.txt(獨立場景)與 textures/沿線/水管橋_*.png。

位置、橋塔里程、鋼梁間距:國土測繪中心 2024 年正射影像;名稱與走向:OSM。
高度由橋塔、橋面在影像上的陰影長度,以及一張已知焦距的河岸照片推算,兩者相符;外觀依照片(只作參考,貼圖自己畫)。
水管直徑、南端(在高速公路下,影像看不到)與兩端的彎管、閥室是示意。
參數 --tex 只重畫貼圖。
"""
import math,os,sys;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
T='textures/沿線/';L='沿線/';rng=np.random.default_rng(596361022)
RED,TEAL,PIPE,CABLE,RAIL='水管橋_紅.png','水管橋_青.png','水管橋_水管.png','水管橋_鋼索.png','水管橋_欄杆.png'
def textures():
    def paint(n,m,base,s=3,v=60): return np.ones((n,m,3))*np.array(base,float)+rng.normal(0,s,(n,m,1))+(gaussian_filter(rng.normal(0,1,(n,m)),14,mode='wrap')*v)[...,None]
    def save(a,f): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+f)
    save(paint(128,128,(172,40,46)),RED);save(paint(64,64,(92,142,148)),TEAL);save(paint(64,64,(214,208,190)),CABLE)
    a=paint(128,256,(126,116,110),3,90);a[:,:4]-=26;save(a,PIPE)
    a=paint(96,192,(160,44,50));al=np.zeros((96,192));al[:,:8]=255                 # 一格 2 公尺:立柱加三根橫桿
    for y in(0,42,76): al[y:y+7]=255
    save(np.dstack([a,al]),RAIL)
if '--tex' in sys.argv or not os.path.exists(T+RED): textures()
if '--tex' in sys.argv: sys.exit()
A=np.array((-447.0,1154.0));D=np.array((-.43629,.89981));N=np.array((D[1],-D[0]))  # 量測起點、往北岸、橫向(正值朝捷運橋)
MID=78.;ORG=np.round(A+D*MID+N*-2.2,2)                                         # 橋中心
HT=35.;S0,S1=-70.,70.5                                                         # 橋塔(±35)、鋼梁兩端
GB,GT=8.45,9.35;GX=2.35                                                        # 鋼梁底、頂、離中線
TOP,FORK,HEAD=30.,17.8,7.8;R=1.;PY=8.42                                        # 塔頂、分岔、橋墩頂;水管半徑與中心
O=[];RY=math.degrees(math.atan2(*D))
def box(z,x,y,w,d,h,tex,uv='0 0 0 2 4 3'): p=D*z+N*x;O.append('building %.3f %.3f %.3f 0 %.3f 0 %.3f %.3f %.3f %s %s'%(p[0],y,p[1],RY,w,d,h,L+tex,uv))
def frus(z,x,y,w,d,w2,d2,h,tex): p=D*z+N*x;O.append('flexroof %.3f %.3f %.3f 0 %.3f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s'%(p[0],y,p[1],RY,w,d,w2,d2,h,L+tex))
def bar(P,Q,w,h,tex,uv='0 0 0 2 4 3'):
    """方桿:P、Q 是中心線兩端 (z,x,y)"""
    P,Q=[np.array((*(D*a+N*b),c)) for a,b,c in(P,Q)];d=Q-P;H=math.hypot(d[0],d[1]);rx=math.atan2(d[2],H);n=np.array((-d[0]/H*math.sin(rx),-d[1]/H*math.sin(rx),math.cos(rx)));c=(P+Q)/2-n*h/2
    O.append('building %.3f %.3f %.3f %.2f %.3f 0 %.3f %.3f %.3f %s %s'%(c[0],c[2],c[1],math.degrees(rx),math.degrees(math.atan2(d[0],d[1])),w,np.linalg.norm(d),h,L+tex,uv))
def tube(P,Q,r,tex,us=2,vs=3.):
    """圓管:cylinder 由起點沿自己的 +y 伸出,rx 把它放倒(負角才會倒向前進方向)"""
    P,Q=[np.array((*(D*a+N*b),c)) for a,b,c in(P,Q)];d=Q-P;l=np.linalg.norm(d);rx=math.degrees(math.acos(d[2]/l))
    O.append('cylinder %.3f %.3f %.3f %.2f %.3f 0 %.2f %.3f %s 0 0 0 2 %g %.2f'%(P[0],P[2],P[1],-rx,math.degrees(math.atan2(d[0],d[1])),r,l,L+tex,us,vs))
CON='混凝土長面.jpg'
# ---- 鋼梁、欄杆、橫梁、水管、檢修走道
Z=np.linspace(S0,S1,11)
for x in(-GX,GX):
    for a,b in zip(Z,Z[1:]): box((a+b)/2,x,GB,.55,b-a,GT-GB,RED,'0 0 0 2 %.1f 3'%((b-a)*1.3));box((a+b)/2,x+math.copysign(.2,x),GT,.03,b-a,1.1,RAIL,'0 0 0 2 %.1f 3'%(4*round((b-a)/2)))
for z in np.arange(S0+1.75,S1,3.5): box(z,0,GT+.02,2*GX,.32,.28,TEAL);tube((z-.14,0,PY),(z+.14,0,PY),R+.1,TEAL)
for a,b in zip(Z,Z[1:]): tube((a,0,PY),(b,0,PY),R,PIPE,2,(b-a)*.75)
box((S0+S1)/2,.55,GT+.3,.9,S1-S0,.06,RED,'0 0 0 2 180 3')
# ---- 橋塔:倒 Y 形,每側每面五根鋼索
for zt in(-HT,HT):
    box(zt,0,-9,5.,2.6,9+HEAD-2.2,CON,'0 0 0 2 1.7 7');frus(zt,0,HEAD-2.2,5.4,2.8,10.4,3.4,1.2,CON);box(zt,0,HEAD-1,10.4,3.4,1.,CON)
    for q in(-1,1): bar((zt,q*3.95,HEAD-.1),(zt,q*.5,FORK+.5),1.5,.95,RED,'0 0 0 2 4 9')
    frus(zt,0,FORK-.5,2.1,1.5,1.45,1.5,2.6,RED);frus(zt,0,FORK+2.1,1.45,1.5,1.05,1.3,TOP-FORK-2.1,RED);p=D*zt
    O.append('cylinder %.3f %.3f %.3f 0 0 0 .05 1.6 %s 0 0 0 2 1 2'%(p[0],TOP,p[1],L+CABLE))
    for q in(-1,1):
        for s in(-1,1):
            for i in range(5):
                F=np.array((zt+s*7.*(i+1)-(s*.6 if i==4 else 0),q*GX,GT));E=np.array((zt+s*.6,q*.45,22.+i));u=(E-F)/np.linalg.norm(E-F)
                bar(F,E,.11,.11,CABLE);bar(F,F+u*1.1,.24,.24,RED)                # 鋼索與梁上的紅色套管
# ---- 兩端:橋台與彎管(示意)
for q,z0,g in((-1,S0,-.6),(1,S1,-.8)):
    for x in(-2.2,2.2): box(z0-q*.6+q*(1.2 if q>0 else 0),x,g-1,1.1,1.6,GB-g+1,CON,'0 0 0 2 .7 3')
    z1=z0+q*.9;P=[(z0,0,PY),(z1,0,PY-.15),(z1+q*.9,0,PY-.75),(z1+q*1.35,0,PY-1.7),(z1+q*1.5,0,g-.5)]
    for a,b in zip(P,P[1:]): tube(a,b,R,PIPE,2,max(1,math.dist(a,b)*.75))
    box(z1+q*1.5,0,g-.6,2.8,2.6,1.5,CON,'0 0 0 2 .7 1')
key=lambda l:(l.split()[0],next(w for w in l.split() if w.endswith(('.png','.jpg'))))
open('中山水管橋.txt','w',encoding='utf-8',newline='').write('\n'.join(['#中山水管橋(獨立子場景,世界方位,原點在橋中心的河面上方),由 tools/scene_gen/wp.py 產生','#位置依正射影像與 OSM(© OpenStreetMap contributors,ODbL);高度由陰影與照片推算,水管直徑與兩端是示意']+sorted(O,key=key))+'\n')
print('中山水管橋',len(O),'件,原點',ORG)
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n'
Q=[l for l in raw.split(NL) if not l.startswith(('#中山水管橋','import 中山水管橋.txt'))];i=next(k for k,l in enumerate(Q) if l.startswith('import 明治橋.txt'))
Q[i+1:i+1]=['#中山水管橋(tools/scene_gen/wp.py;位置要和 ORG 相同)','import 中山水管橋.txt %g 0 %g 0'%tuple(ORG)];new=NL.join(Q)
if new!=raw: open('scene.txt','w',encoding='utf-8',newline='').write(new)
