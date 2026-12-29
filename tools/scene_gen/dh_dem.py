"""dh_dem.json:把國土測繪中心等高線圖層(MOI_CONTOUR_2,10 公尺一條)數化成 25 公尺格的標高。

用法: python tools/scene_gen/dh_dem.py 圖磚暫存資料夾 [X0 X1 Z0 Z1 輸出檔];不給範圍就是綠山線的 dh_dem.json,藍海線是
      python tools/scene_gen/dh_dem.py 資料夾 8600 10900 11900 14900 bc_dem.json(兩個範圍要用不同的資料夾)
圖上只有部分線有標高數字,所以由條件求解:同一塊空白兩側的線最多差 10 公尺、棕線是 50 的倍數,
並以 NASA SRTM(opentopodata.org)的高度作初值;SRTM 在樓房密集處偏高,只用來判斷是哪一條線。
範圍改了要重跑 dh.py。
"""
import json,math,os,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator,RegularGridInterpolator as RG
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import lil_matrix
T=sys.argv[1];os.makedirs(T,exist_ok=True)
Zm=17;n=2**Zm
# 世界座標 -> 經緯度(近似與 osm_buildings 相同的平面換算,反解)
sys.path[:0]=['tools']
from osm_buildings import latlon_to_en
e1,n1=latlon_to_en(25.1443073,121.5065158,25.1343073,121.4965158);KE,KN=e1/.01,n1/.01
LL=lambda x,z:(25.1343073+(z-7577.7)/KN,121.4965158+(2177.5-x)/KE)
X0,X1,Z0,Z1=map(int,sys.argv[2:6]) if len(sys.argv)>2 else (5000,9200,9600,15500)
OUT_FILE=sys.argv[6] if len(sys.argv)>2 else "dh_dem.json"
def px(la,lo): return (lo+180)/360*n*256,(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*n*256
a=px(*LL(X1,Z1));b=px(*LL(X0,Z0));tx=range(int(a[0]//256),int(b[0]//256)+1);ty=range(int(a[1]//256),int(b[1]//256)+1)
def get(k):
    f=f'{T}/{k[0]}_{k[1]}.png'
    if not os.path.exists(f):
        try: open(f,'wb').write(urllib.request.urlopen(urllib.request.Request(f'https://wmts.nlsc.gov.tw/wmts/MOI_CONTOUR_2/default/GoogleMapsCompatible/{Zm}/{k[1]}/{k[0]}',headers={'User-Agent':'map-tile-script'}),timeout=30).read())
        except Exception as e: return 1
    return 0
def dem():
    xs=np.arange(X0,X1+1,100);zs=np.arange(Z0,Z1+1,100);P=[(x,z) for z in zs for x in xs];H=[]
    for i in range(0,len(P),100):
        body={'locations':'|'.join('%.6f,%.6f'%LL(*p) for p in P[i:i+100])}
        r=json.load(urllib.request.urlopen(urllib.request.Request('https://api.opentopodata.org/v1/srtm30m',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','User-Agent':'dem-query-script'}),timeout=60))
        H+=[v['elevation'] or 0 for v in r['results']];time.sleep(1.1)
    np.savez(T+'/srtm.npz',x=xs,z=zs,h=np.array(H,float).reshape(len(zs),len(xs)));return 'dem %d'%len(H)
with ThreadPoolExecutor(5) as ex:
    d=ex.submit(dem);k=[(x,y) for x in tx for y in ty];print(len(k),'張, 缺',sum(ex.map(get,k)));print(d.result())
m=dict(tx=[tx[0],tx[-1]],ty=[ty[0],ty[-1]],KE=KE,KN=KN)
# --- 數化 ---
(x0,x1),(y0,y1)=m['tx'],m['ty'];t0=time.time()
A=np.zeros(((y1-y0+1)*256,(x1-x0+1)*256,4),np.uint8)
for x in range(x0,x1+1):
    for y in range(y0,y1+1): A[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=np.array(Image.open(f'{T}/{x}_{y}.png').convert('RGBA'))
al=A[...,3]>5;c=A[...,:3].astype(int);brown=al&(c[...,0]-c[...,2]>60);black=al&(c.max(-1)<110);line=al
print(A.shape,'線像素',al.sum(),'棕',brown.sum(),'黑字',black.sum());u,n=np.unique(c[al].reshape(-1,3)//32,axis=0,return_counts=True);print(u[n.argsort()[::-1][:8]].tolist(),np.sort(n)[::-1][:8])
# 標高文字會切斷棕線:文字處也算線,且膨脹補起缺口
line=nd.binary_closing(np.pad(line,6),np.ones((2,2)))[6:-6,6:-6]
C,nc=nd.label(line,np.ones((3,3)));R,nr=nd.label(~line)
sz=nd.sum(line,C,range(nc+1));print('等高線元件',nc,'區塊',nr)
s=np.load(T+'/srtm.npz');n17=2**17
rows,cols=np.nonzero(line);
lon=((cols+.5)/256+x0)/n17*360-180;lat=np.degrees(np.arctan(np.sinh(np.pi*(1-2*((rows+.5)/256+y0)/n17))))
wx=2177.5-(lon-121.4965158)*m['KE'];wz=7577.7+(lat-25.1343073)*m['KN']
g=RG((s['z'],s['x']),s['h'],bounds_error=False,fill_value=None)(np.c_[np.clip(wz,s['z'][0],s['z'][-1]),np.clip(wx,s['x'][0],s['x'][-1])])
lab=C[rows,cols];med=nd.median(g,lab,range(1,nc+1));br=nd.mean(brown[rows,cols],lab,range(1,nc+1))>.3
size=sz[1:]
# 區塊與等高線的相鄰關係
E=set()
for dy,dx in((3,0),(-3,0),(0,3),(0,-3)):
    r2=np.clip(rows+dy,0,line.shape[0]-1);c2=np.clip(cols+dx,0,line.shape[1]-1);q=R[r2,c2];k=q>0
    E|=set(map(tuple,np.unique(np.c_[q[k],lab[k]],axis=0)))
E=sorted(E);reg={r:i for i,r in enumerate(sorted({r for r,_ in E}))}
N=nc;M=len(reg);B=np.flatnonzero(br);nb=len(B)
# 變數: k(線,10m) | r(區塊下界) | b(棕線/5) | d(絕對偏差) | v(違反)
o_r=N;o_b=o_r+M;o_d=o_b+nb;o_v=o_d+N;V=o_v+len(E)
F=np.zeros(V);F[o_d:o_v]=np.minimum(size,3000)/300;F[o_v:]=40
con=lil_matrix((2*len(E)+nb+2*N,V));lo=np.full(con.shape[0],-np.inf);hi=np.full(con.shape[0],np.inf);i=0
for e,(r,l) in enumerate(E):
    a,b=reg[r]+o_r,l-1
    con[i,b]=1;con[i,a]=-1;con[i,o_v+e]=1;lo[i]=0;i+=1
    con[i,b]=1;con[i,a]=-1;con[i,o_v+e]=-1;hi[i]=1;i+=1
for j,l in enumerate(B): con[i,l]=1;con[i,o_b+j]=-5;lo[i]=hi[i]=0;i+=1
for l in range(N):
    q=(med[l]-4)/10
    con[i,l]=1;con[i,o_d+l]=-1;hi[i]=q;i+=1;con[i,l]=1;con[i,o_d+l]=1;lo[i]=q;i+=1
integ=np.r_[np.ones(o_d),np.zeros(V-o_d)];lb=np.r_[np.full(o_r,0),np.full(M,-1),np.zeros(nb),np.zeros(V-o_d)]
res=milp(F,constraints=LinearConstraint(con.tocsr(),lo,hi),integrality=integ,bounds=Bounds(lb,np.inf),options=dict(time_limit=25,mip_rel_gap=.002))
print(res.message,'%.0fs'%(time.time()-t0));k=np.round(res.x[:N]).astype(int);v=res.x[o_v:]
print('違反相鄰關係',(v>.5).sum(),'/',len(E),'SRTM-等高線 中位',np.median(med-10*k),'分位',np.percentile(med-10*k,[5,25,75,95]).round(1))
big=np.argsort(size)[::-1][:12];print([(int(size[b]),bool(br[b]),int(k[b]*10),round(float(med[b]))) for b in big])
ok=(size[lab-1]>25)&(np.arange(len(rows))%4==0);h=10.*k[lab-1];gx,gz=np.arange(X0,X1+1,25),np.arange(Z0,Z1+1,25);mx,mz=np.meshgrid(gx,gz)
H=LinearNDInterpolator(np.c_[wx[ok],wz[ok]],h[ok])(mx,mz);n=np.isnan(H);H[n]=NearestNDInterpolator(np.c_[wx[ok],wz[ok]],h[ok])(mx[n],mz[n])
json.dump(dict(source='國土測繪中心 MOI_CONTOUR_2 等高線(線上 WMTS,2026-12-29),10 公尺等高線數化後線性內插,單位公尺標高',x=gx.tolist(),z=gz.tolist(),h=[[round(float(v),1) for v in r] for r in H]),open(os.path.dirname(os.path.abspath(__file__))+'/'+OUT_FILE,'w',encoding='utf-8'),ensure_ascii=False)
