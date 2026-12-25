"""在路線上擺音源,產生 聲音_民權西路至淡水_校正.txt。音效由 tools/make_sounds.py 合成;位置大多為示意。"""
import builtins,math,os,re,sys
os.environ.setdefault('PYTHONIOENCODING','utf-8');sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['.']
import numpy as np
import scene_parser,web_export
OUT='聲音_民權西路至淡水_校正.txt';IMP='import %s 25.0657556 121.5181223'%OUT
raw=open('scene.txt',encoding='utf-8').read()
p_=sys.stdout;sys.stdout=open(os.devnull,'w',encoding='utf-8')
s=scene_parser.parse_scene_from_lines([l for l in raw.splitlines() if l!=IMP],'.','scene.txt',load_textures=False);S=web_export._export_stations(s)
sys.stdout=p_
P=[];d=0.
for g in s.track.segments:
    for o in np.arange(0,g.length,5.): q,f=g.get_position_orientation(o);P.append((d+o,*q,*f))
    d+=g.length
P=np.array(P);END=S[15]['distance'];assert S[15]['name']=='淡水站'
def at(m): return P[np.abs(P[:,0]-m).argmin()]
O=['#沿線音源(世界座標子場景),由 tools/scene_gen/snd.py 產生','#sound 檔名 x y z 半徑 音量 loop/once']
def put(f,m,side,up,r,v,mode='loop'):
    _,x,y,z,fx,fz=at(m);O.append('sound %s %.1f %.1f %.1f %g %g %s'%(f,x+fz*side,y+up,z-fx*side,r,v,mode))   # side 正=左
for t in S[:16]:
    m=t['distance'];O.append('#'+t['name'])
    for e in(-45,45): put('月台.wav',m+e,0,2.5,95,.55)
    put('到站鈴.wav',m-40,0,3,60,.9,'once')
near=lambda m:min(abs(m-t['distance']) for t in S[:16])
O.append('#地下段')
for m in np.arange(200,700,90):
    if at(m)[2]<-2: put('隧道.wav',m,0,2,120,.6)
O.append('#市區車流、郊外鳥鳴')
B=np.array([d[1:4] for _,d in s.buildings if '沿線' in str(d[16]) and d[9]>7]);T=np.array([d[1:4] for _,d in s.trees])
for m in np.arange(700,END,240):
    if near(m)<150: continue
    q=at(m);nb=(np.hypot(B[:,0]-q[1],B[:,2]-q[3])<130).sum();nt=(np.hypot(T[:,0]-q[1],T[:,2]-q[3])<130).sum()
    k=1 if (m//240)%2 else -1
    if nb>=8: put('車流.wav',m,28*k,-3 if q[2]>3 else 0,170,.45)
    elif nt>=6: put('鳥鳴.wav',m,18*k,4,170,.5)
O.append('#河水:基隆河與淡水河岸')
R=np.array([(d[1],d[3],d[7],d[8],math.radians(d[5])) for _,d in s.buildings if re.search('河水|河面|water',str(d[16]))]);last=-999
for m in np.arange(700,END,40):
    q=at(m);a,b=q[1]-R[:,0],q[3]-R[:,1];u=a*np.cos(R[:,4])-b*np.sin(R[:,4]);v=a*np.sin(R[:,4])+b*np.cos(R[:,4])
    g=np.hypot(np.maximum(np.abs(u)-R[:,2]/2,0),np.maximum(np.abs(v)-R[:,3]/2,0));j=g.argmin()
    if g[j]<90 and m-last>=200 and near(m)>120:
        cu,cv=np.clip(u[j],-R[j,2]/2,R[j,2]/2),np.clip(v[j],-R[j,3]/2,R[j,3]/2);c,n=math.cos(R[j,4]),math.sin(R[j,4])
        O.append('sound 河水.wav %.1f -1.0 %.1f 180 0.6 loop'%(R[j,0]+cu*c+cv*n,R[j,1]-cu*n+cv*c));last=m
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(O)+'\n')
if IMP not in raw:
    k='import 輕軌_紅樹林.txt 25.0657556 121.5181223';assert k in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+'\n'+IMP))
from collections import Counter;print(Counter(l.split()[1] for l in O if l.startswith('sound')))
