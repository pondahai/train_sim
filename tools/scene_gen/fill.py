import sys,os,math,zlib,re
SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools',os.getcwd()]
import numpy as np, scene_cli as cli
from retex import *
src=open(SP+'/gen_line.py',encoding='utf-8').read();i=src.index('def emit(');exec(src[i:src.index('for b_ in sorted(B')])
s,_=cli.parse('scene.txt')
S=np.array([(d+t,*p,*f) for d,g in cli.segments_with_distance(s) for t in np.arange(0,g.length,4.) for p,f in [g.get_position_orientation(t)]]);N=S[S[:,0]<8926]
F={}
def line(l):
    l=str(l);f,n=l.rsplit(':',1) if ':' in l else ('scene.txt',l)
    if f not in F: F[f]=open(f,encoding='utf-8').read().split('\n')
    return F[f][int(n)-1]
def cor(x,z,w,d,ry,e=0):
    r=math.radians(ry);w,d=w/2+e,d/2+e
    return np.array([(x+a*math.cos(r)+q*math.sin(r),z-a*math.sin(r)+q*math.cos(r)) for a,q in((-w,-d),(-w,d),(w,d),(w,-d))])
def sat(A,B):
    for P in(A,B):
        for i in range(4):
            e=P[(i+1)%4]-P[i];n=np.array([-e[1],e[0]]);a,b=A@n,B@n
            if a.max()<=b.min() or b.max()<=a.min(): return False
    return True
OB=[]
for l,b in s.buildings:
    x,y,z,w,d,h=[float(b[i]) for i in(1,2,3,7,8,9)]
    t=line(l)
    if y+h<1.2 and not re.search('道路|柏油|河水',t) or y>25: continue
    OB.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,float(b[5]))))
OX=np.array([o[:3] for o in OB])
HL=[(float(h[1]),float(h[3]),float(h[4])) for l,h in s.hills];TR=np.array([(float(t[1]),float(t[3])) for l,t in s.trees])
CY=[(float(c[1]),float(c[3]),float(c[7])) for l,c in s.cylinders]
new=[]
def ok(x,z,w,d,ry):
    A=cor(x,z,w,d,ry,1);R=math.hypot(w,d)/2+1
    for k in np.where(np.hypot(OX[:,0]-x,OX[:,1]-z)<OX[:,2]+R)[0]:
        if sat(A,OB[k][3]): return False
    if any(sat(A,q) for q in new_c): return False
    r=math.radians(ry);c_,s_=math.cos(r),math.sin(r)
    def lo(X,Z): u=X-x;v=Z-z;return u*c_-v*s_,u*s_+v*c_
    u,v=lo(S[:,1],S[:,3])
    if ((abs(u)<w/2+7)&(abs(v)<d/2+4)).any(): return False
    u,v=lo(TR[:,0],TR[:,1])
    if ((abs(u)<w/2+1.5)&(abs(v)<d/2+1.5)).any(): return False
    for hx,hz,hr in HL+CY:
        u,v=lo(hx,hz)
        if math.hypot(max(abs(u)-w/2,0),max(abs(v)-d/2,0))<hr*.8: return False
    return True
new_c=[]
def add(x,z,w,d,ry,n):
    for k in(1,.85,.7):
        if ok(x,z,w*k,d*k,ry): new.append((x,z,w*k,d*k,ry,n));new_c.append(cor(x,z,w*k,d*k,ry));return True
    return False
def near(x,z): i=np.hypot(N[:,1]-x,N[:,3]-z).argmin();return N[i]
# 圓山~劍潭:底圖輪廓(像素中心、垂直軌道寬、沿軌道長、樓層)
M=[(222,1625,58,58,4),(200,1690,34,44,3),(168,1730,40,40,3),(300,1378,44,62,5),(238,1360,56,62,5),(283,1455,46,62,5),(218,1440,66,60,4),(248,1525,48,62,5),(182,1505,62,60,4),
(490,1035,46,50,5),(440,1010,50,50,4),(385,985,50,50,4),(520,945,56,40,5),(455,915,60,44,4),(395,890,50,44,4),(590,770,60,30,4),(500,745,90,30,4),(585,870,36,60,4),
(630,695,46,40,6),(570,690,50,50,5),(510,670,50,50,5),(655,585,44,80,7),(668,498,44,54,6),(612,500,40,60,5),(610,430,40,50,5),(600,585,44,60,5),
(715,380,42,46,6),(722,330,42,40,5),(727,285,42,36,5),(735,225,42,30,5),(750,130,46,36,6),(655,290,44,60,5),(660,350,40,50,5),
(600,992,34,86,4),(625,1090,34,90,4),(578,1110,34,90,4),(715,1060,60,50,3),(700,640,16,20,2)]
q=0
for px,py,w,d,n in M:
    x,z=60-px*.64,2450-py*.64;t=near(x,z);q+=add(x,z,w*.64,d*.64,math.degrees(math.atan2(t[4],t[5])),n)
print('底圖',q,'/',len(M))
def occ(side):
    h=np.zeros(len(N),bool);BX=[o for o in OB]
    return h
# 其他空缺:沿線一排
q=0;import random;rng=random.Random(5)
for side,a,b in((1,2495,2670),(1,5210,5304),(1,6168,6278),(1,7363,7463),(1,8606,8681),(1,8756,8861),(-1,2665,3117),(-1,3202,3256),(-1,3391,3555),(-1,4462,4487),(-1,5827,5869),(-1,6039,6068),(-1,6555,6591),(-1,6952,7041),(-1,7291,7331),(-1,8756,8786),(1,1303,1609),(1,1830,2286)):
    m=a+8
    while m<b:
        t=N[min(np.searchsorted(N[:,0],m),len(N)-1)];ry=math.degrees(math.atan2(t[4],t[5]));done=False
        for off in((30,36,42,48,55) if side>0 else (20,26,32,40,48,56)):
            for d in(24,16):
                w=rng.choice((13,15,17))
                if add(t[1]+side*off*t[5],t[3]-side*off*t[4],w,d,ry,rng.choice((3,4,4,5,5,6))): done=True;break
            if done: break
        q+=done;m+=(d+3) if done else 8
print('補空缺',q)
E={}
p='沿線_劍潭至北投.txt';t=rd(p);k='#唭哩岸山、奇岩山坡\r\n';assert t.count(k)==1
o=['#沿線補空缺(圓山~劍潭依底圖輪廓,樓層為估計;其餘為示意)']
for x,z,w,d,ry,n in new: o+=emit(x,z,w,d,ry-180,n,'map')
wr(p,t.replace(k,'\r\n'.join(o)+'\r\n'+k))
