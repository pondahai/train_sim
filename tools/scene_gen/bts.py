"""往新北投軌道的南段高架橋:奇岩站北端的分岔到北投站南端,含往淡水軌下坡段的橋面。

走向依 OSM;橋墩位置與橋面寬度是示意。先跑本程式,再跑 near.py。
"""
raise SystemExit('已由 via.py 取代:本程式依舊位置的軌道產生,不可再執行')
import sys,os,math;sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['tools','.']
import numpy as np
import scene_cli as cli
OUT='北投站南側高架.txt';Lx='沿線/';K='混凝土長面.jpg'
if not os.path.exists(OUT): open(OUT,'w').close()
scene,_=cli.parse('scene.txt');RT=cli.split_routes(scene)
def samp(r):
    o=[]
    for d,g in r:
        for t in np.arange(0,g.length,1.): p,f=g.get_position_orientation(t);o.append((*p,*f,d+t))
    return np.array(o)
S=[samp(r) for r in RT];B=S[3][S[3][:,2]<7242];M=S[0];a=np.hypot(M[:,0]-B[0,0],M[:,2]-B[0,2]).argmin();M=M[a:a+155]  # 支線、往淡水軌下坡段
O=[]
def beam(P,Q,w,h,tex,uv=None,ext=.3):                    # P、Q 為頂面兩端中心
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);L=np.linalg.norm(d);rx=math.atan2(d[1],H);c=(P+Q)/2-np.array([0,h,0])
    uv=uv or '%.2f 0 0 2 %.2f %.2f'%(len(O)%7/7,4*w/6,3*L/8);O.append('building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f %s%s %s'%(*c,math.degrees(rx),math.degrees(math.atan2(d[0],d[2])),w,L+ext,h,Lx,tex,uv))
def at(T,i,l,y): return (T[i,0]+l*T[i,4],T[i,1]+y,T[i,2]-l*T[i,3])   # l 正=左
def lat(T,i,U):                                          # U 軌相對 T 第 i 點的側移與高差
    v=U[:,[0,2]]-T[i,[0,2]];j=np.hypot(*v.T).argmin();return float(v[j]@np.array((T[i,4],-T[i,3]))),float(U[j,1]-T[i,1]),abs(float(v[j]@T[i,3:5]))
RAIL=lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/3.6)))
def para(T,i,j,l0,l1): beam(at(T,i,l0,.75),at(T,j,l1,.75),.2,1.75,'高架護欄.png',RAIL(j-i),.12)
ROAD=[]
for l,b in scene.buildings:
    if any(k in str(b[16]) for k in('道路','柏油','巷道','匝道')) and 1550<b[1]<2050 and 6700<b[3]<7300: ROAD.append((b[1],b[3],math.radians(b[5]),b[7]/2,b[8]/2))
ROAD=np.array(ROAD,float).reshape(-1,5)
def onroad(x,z,m=1.3): dx,dz=x-ROAD[:,0],z-ROAD[:,1];c,s=np.cos(ROAD[:,2]),np.sin(ROAD[:,2]);return bool(((np.abs(dx*c-dz*s)<ROAD[:,3]+m)&(np.abs(dx*s+dz*c)<ROAD[:,4]+m)).any())
def pier(T,i,l,w):
    for ds in(0,3,-3,6,-6,9,-9,12,-12):
        k=i+ds
        if not 1<k<len(T)-2: continue
        x,y,z=at(T,k,l,0)
        if onroad(x,z) or any((np.hypot(U[:,0]-x,U[:,2]-z)[U[:,1]<y-1.5]<3.6).any() for U in S[:2]): continue
        O.append('cylinder %.2f -.8 %.2f 0 0 0 1.1 %.2f'%(x,z,y-1.6+.8));beam(at(T,k-1,l,-1.),at(T,k+1,l,-1.),w,.9,K);return 1
    print('略過橋墩',i);return 0
# 往淡水軌:橋面隨坡度;與支線分開前共用橋面
for i in range(0,len(M)-1,6):
    j=min(i+6,len(M)-1);gi,gj=-lat(M,i,B)[0],-lat(M,j,B)[0]
    e0,e1=(max(-2.2,-gi/2) if gi<4.4 else -2.2),(max(-2.2,-gj/2) if gj<4.4 else -2.2);m0,m1=(2.2+e0)/2,(2.2+e1)/2   # 右緣到兩軌中線
    beam(at(M,i,m0,-.03),at(M,j,m1,-.03),2.2-min(e0,e1),1.,K);para(M,i,j,2.1,2.1)
    if gi>4.6: para(M,i,j,-2.1,-2.1)
n=sum(pier(M,i,0,3.6) for i in range(14,len(M),25))
# 支線
N=len(B)
for i in range(0,N-1,8):
    j=min(i+8,N-1);p=[]
    for q in(i,j):
        l,dy,al=lat(B,q,M);left=2.3
        if al<2 and 0<=l<4.6: left=max(l/2,.6)              # 與往淡水軌共用
        for U in(S[1],S[4]):
            u,dy,al=lat(B,q,U)
            if al<2 and 0<u<8.2 and abs(dy)<.9: left=max(left,u-1.9)          # 與北投站旁的軌道之間補滿橋面
        p.append(left)
    w0,w1=p;beam(at(B,i,(w0-2.3)/2,-.03),at(B,j,(w1-2.3)/2,-.03),max(w0,w1)+2.3,1.,K);para(B,i,j,-2.2,-2.2)
    if abs(w0-2.3)<.01 and abs(w1-2.3)<.01: para(B,i,j,2.2,2.2)
n+=sum(pier(B,i,0,3.8) for i in range(30,N-6,27))
for i in range(4,N-10,10):                               # 第三軌:外側
    f=lambda k,y:at(B,k,-1.42,y);beam(f(i,.34),f(i+10,.34),.19,.15,'第三軌護蓋.png','0 0 0 2 10 3',0);beam(f(i,.2),f(i+10,.2),.06,.14,'護蓋支腳.png','0 0 0 2 10 3',0)
key=lambda l:(l[0]!='b',l.split('沿線/')[1].split()[0] if '沿線/' in l else '')
O.sort(key=key);open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(['#北投站南側高架橋:往新北投軌道南段、往淡水軌下坡段(tools/scene_gen/bts.py 產生,世界座標子場景)','#線形: © OpenStreetMap contributors (ODbL);橋墩與橋寬為示意']+O)+'\n');print('物件',len(O),'橋墩',n)
s=open('scene.txt',encoding='utf-8',newline='').read();imp='import %s 25.063 121.5203\n'%OUT;k='import 新北投支線.txt 25.063 121.5203\n'
if imp not in s: assert k in s;open('scene.txt','w',encoding='utf-8',newline='').write(s.replace(k,k+imp))
