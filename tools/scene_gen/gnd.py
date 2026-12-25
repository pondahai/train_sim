"""軌道枕木、第三軌護蓋、軌旁草地與樹木。先跑 lay.py、rds.py、hs.py、sta.py 再跑這支。"""
exec(open(__file__.replace('gnd.py','sc.py'),encoding='utf-8').read())
import scene_cli as cli,renderer
from PIL import Image
OUT='軌旁_北投至淡水.txt';rng=np.random.default_rng(11);T='textures/沿線/'
def noise(c,a,n=256): return np.ones((n,n,3))*np.array(c)+rng.normal(0,a,(n,n,1))
def save(a,f): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+f)
def textures():
    a=noise((140,128,116),17)                       # 道碴+混凝土枕木:一張 4 根,間距 0.7 公尺
    for y in range(0,256,64): a[y+20:y+44,12:244]=noise((178,170,158),6)[:24,:232];a[y+44:y+48,12:244]*=.72
    save(a,'道碴枕木.png')
    k=np.fft.fftfreq(256);kk=np.hypot(*np.meshgrid(k,k));b=np.zeros((256,256,3))+np.array((104,122,62.))
    for s,w in((.012,24),(.05,12)):                 # 可無縫接續的大小斑塊
        q=np.fft.ifft2(np.fft.fft2(rng.normal(0,1,(256,256)))*np.exp(-(kk/s)**2)).real;b+=(q/q.std())[...,None]*np.array((w,w*.55,w*.45))*.8
    save(b+rng.normal(0,9,(256,256,1)),'草地.png')
    c=np.asarray(Image.open(T+'樹冠.png').resize((512,512))).astype(float);save(c*np.array((.95,.98,.95)),'水筆仔樹冠.png')
    save(b*np.array((1.02,.82,1.28))*.9+rng.normal(0,6,(256,256,1)),'泥灘.png')
textures()
open(OUT,'a').close()
import re;raw=open('scene.txt',encoding='utf-8').read();old=open(OUT,encoding='utf-8').read();open(OUT,'w').close()
try: scene,_=cli.parse('scene.txt')
except BaseException: open(OUT,'w',encoding='utf-8').write(old);raise
B=np.array([d[1:10] for _,d in scene.buildings],float);B=B[(B[:,2]>7400)]
ground=np.abs(B[:,1]+B[:,8]+.4)<.02;top=B[:,1]+B[:,8]
flat=(np.abs(B[:,3])<20)&(np.abs(B[:,5])<20)
OB=B[~ground&(top>-.36)&flat&(B[:,1]<3)];GR=[l.split() for l in open('沿線_北投至淡水.txt',encoding='utf-8') if l.startswith('building')]
GRN=np.array([[float(v) for v in(t[1],t[3],t[7],t[8])] for t in GR if '草地' in t[10]]);WTR=np.array([[float(v) for v in(t[1],t[3],t[7],t[8])] for t in GR if '河水' in t[10]])
def hit(P,m=0.):
    P=np.asarray(P,float).reshape(-1,2);r=np.zeros(len(P),bool);c,s=np.cos(np.radians(OB[:,4])),np.sin(np.radians(OB[:,4]))
    for i,p in enumerate(P):
        a,b=p[0]-OB[:,0],p[1]-OB[:,2];r[i]=((np.abs(a*c-b*s)<OB[:,6]/2+m)&(np.abs(a*s+b*c)<OB[:,7]/2+m)).any()
    return r
inr=lambda p,R,m=0:bool(((np.abs(R[:,0]-p[0])<R[:,2]/2+m)&(np.abs(R[:,1]-p[1])<R[:,3]/2+m)).any())
def at(w,s,lat=0.):
    f=F[w];i=min(max(np.searchsorted(f[:,6],s,'right')-1,0),len(f)-1);h=f[i,3];r=s-f[i,6];return np.array((f[i,0]+math.cos(h)*r+lat*math.sin(h),f[i,2]+math.sin(h)*r-lat*math.cos(h))),f[i,1]+f[i,4]/1000*r
def slab(w,a,b,lat,wd,y,h,tex,uv):
    (p,y0),(q,y1)=at(w,a,lat),at(w,b,lat);L=math.hypot(*(q-p));m=(p+q)/2
    O.append('building %.2f %.3f %.2f %.2f %.2f 0 %g %.2f %g 沿線/%s %s'%(m[0],(y0+y1)/2+y,m[1],math.degrees(math.atan2(y1-y0,L)),math.degrees(math.atan2(q[0]-p[0],q[1]-p[1])),wd,L+.06,h,tex,uv(L)))
def pieces(w,a,b):
    """依彎曲程度切段:弧線偏離弦線不超過 4 公分"""
    f=F[w];s=a
    while s<b-.5:
        i=min(np.searchsorted(f[:,6],s),len(f)-1);n=48.
        while n>6:
            j=min(np.searchsorted(f[:,6],min(s+n,b)),len(f)-1);dh=abs(f[j,3]-f[i,3]);dg=np.ptp(f[i:j+1,4])
            if dh*n/8<.04 and dg<.5: break
            n-=3
        e=min(s+n,b);yield s,e;s=e
O=['#軌旁(世界座標子場景):枕木、第三軌護蓋、軌旁草地、樹木與水筆仔'];END={w:F[w][-1,6] for w in F}
for w,sgn in(('out',1),('in',-1)):
    O.append('#枕木與第三軌護蓋:'+w);oth=F['in' if w=='out' else 'out']
    for a,b in pieces(w,0,END[w]):
        if max(at(w,a)[1],at(w,b)[1])<1.6: slab(w,a,b,0,2.6,.075,.05,'道碴枕木.png',lambda L:'0 0 0 2 4 %.2f'%(3*L/2.8))
        p=at(w,(a+b)/2)[0];d=np.hypot(oth[:,0]-p[0],oth[:,2]-p[1]);j=d.argmin()
        if a<420: continue                          # 北投站北側兩線交叉處略過
        l=(oth[j,0]-p[0])*math.sin(at_h:=F[w][min(np.searchsorted(F[w][:,6],(a+b)/2),len(F[w])-1),3])-(oth[j,2]-p[1])*math.cos(at_h)
        slab(w,a,b,math.copysign(1.42,l),.2,.12,.2,'素面.png',lambda L:'0 0 0 2 1 1')
n1=len(O);O.append('#軌旁草地')
for w,sd in(('out',1),('in',-1)):
    f=F[w];oth=F['in' if w=='out' else 'out']
    for a in np.arange(320,END[w]-12,12):
        q,y=at(w,a+6)
        if y>1.6: continue
        j=np.hypot(oth[:,0]-q[0],oth[:,2]-q[1]).argmin();h=f[min(np.searchsorted(f[:,6],a+6),len(f)-1),3];l=(oth[j,0]-q[0])*math.sin(h)-(oth[j,2]-q[1])*math.cos(h);sg=-math.copysign(1,l)
        if inr(at(w,a+6,sg*5)[0],GRN) and inr(at(w,a,sg*5)[0],GRN) and inr(at(w,a+12,sg*5)[0],GRN): continue
        for wd in(7.,4.5,2.5):
            if not hit([at(w,a+u,sg*(2.1+v*wd))[0] for u in(0,3,6,9,12) for v in(.3,.65,1)],.1).any():
                p,r=at(w,a,sg*(2.1+wd/2))[0],at(w,a+12,sg*(2.1+wd/2))[0];m=(p+r)/2
                O.append('building %.2f -.55 %.2f 0 %.2f 0 %g %.1f .2 沿線/草地.png %.1f %.1f 0 2 %.2f %.2f'%(m[0],m[1],math.degrees(math.atan2(r[0]-p[0],r[1]-p[1])),wd,math.hypot(*(r-p))+.4,rng.random(),rng.random(),wd*.24,2.2));break
n2=len(O);O.append('#樹木')
trk=np.vstack([F['out'],F['in']])[:,[0,2]];C=[]
for w in('out','in'):
    for s in np.arange(330,END[w]-20,7):
        if rng.random()<.55:
            for sd in(-1,1): C.append((*at(w,s+rng.uniform(-3,3),sd*rng.uniform(7.5,15))[0],rng.uniform(4.5,8.5)))
# 紅樹林分三層:靠陸側幾排單棵水筆仔、中間連片的低矮樹冠、最外緣泥灘
MG=[];CP=[]
for r,h0,st in((42,4.6,40),(24,3.6,21)):            # 先鋪大塊,再用小塊補邊
    for s in np.arange(4250,9000,st):
        for lat in np.arange(24,270,st):
            p=at('out',s+rng.uniform(-3,3),lat+rng.uniform(-3,3))[0]
            if inr(p,GRN) and inr(p,WTR,240 if 5830<s<7440 else 62): CP.append((*p,h0*rng.uniform(.88,1.15),r))  # 竹圍到紅樹林之間是保護區,整片都是
def far(P,d): return np.array([np.hypot(*(trk-p[:2]).T).min()>d for p in P])
HL=np.array([d[1:6] for _,d in scene.hills],float)  # x, 底, z, 半徑, 高
def onhill(p): d=np.hypot(HL[:,0]-p[0],HL[:,2]-p[1]);return bool(((d<HL[:,3])&(HL[:,1]+HL[:,4]*.5*(np.cos(np.pi*np.minimum(d/HL[:,3],1))+1)>-.5)).any())
KP=[];off_=~hit([p[:2] for p in CP],24)
for p,k,hh in zip(CP,off_,hit([p[:2] for p in CP],16)):
    x,z,h,r=p;d=np.hypot(*(trk-(x,z)).T).min()
    if onhill(p) or d<r*.72+7 or (hh if r<30 else not k): continue
    if r<30 and any(math.hypot(x-a,z-b)<(33 if q>30 else 17) for a,b,_,q in KP): continue
    KP.append(p)
kp=np.array(KP)
for x,z,h,r in KP:                                   # 樹冠邊緣種單棵
    for a in np.arange(0,6.28,.5):
        u=(x+math.cos(a)*r*.72,z+math.sin(a)*r*.72)
        if (np.hypot(kp[:,0]-u[0],kp[:,1]-u[1])<kp[:,3]*.8).sum()<2 and rng.random()<.6: MG.append((*u,rng.uniform(3.2,4.8)))
O.append('#紅樹林樹冠')
for x,z,h,r in KP: O.append('hill %.1f -1.2 %.1f %d %.1f 沿線/水筆仔樹冠.png %.2f %.2f %.2f %.2f'%(x,z,r,h,r/9,r/9,rng.random(),rng.random()))
print('樹冠',len(KP),'單棵',len(MG))
O.append('#泥灘')
CG={(int(a//50),int(b//50)) for x,z,w_,d_ in GRN for a in np.arange(x-w_/2+25,x+w_/2,50) for b in np.arange(z-d_/2+25,z+d_/2,50)}
CW={(int(a//50),int(b//50)) for x,z,w_,d_ in WTR for a in np.arange(x-w_/2+25,x+w_/2,50) for b in np.arange(z-d_/2+25,z+d_/2,50)}
for a,b in sorted(CG):
    for u,v in((1,0),(-1,0),(0,1),(0,-1)):
        if (a+u,b+v) in CW: wd=rng.uniform(7,13);O.append('building %g -2.3 %g 0 0 0 %.1f %.1f %.2f 沿線/泥灘.png 0 0 0 2 %d %d'%(a*50+25+u*(25+wd/2),b*50+25+v*(25+wd/2),wd if u else 50,wd if v else 50,rng.uniform(1.05,1.15),4 if u else 16,3 if v else 12))
O.append('#樹')
for P,m,tx in((C,2.2,'樹_闊葉.png'),(MG,1.5,'樹_水筆仔.png')):
    ok=far(P,6.8)&~hit([p[:2] for p in P],m)
    ok&=np.array([not(9560<rel(p[:2])[0]<9860 and abs(rel(p[:2])[1])<45) for p in P])
    ok&=np.array([not inr(p,WTR) and not onhill(p) for p in P])
    for p,k in zip(P,ok):
        if k: O.append('tree %.1f -.45 %.1f %.1f 沿線/%s'%(*p,tx))
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print('枕木護蓋',n1,'草地',n2-n1,'樹',len(O)-n2)
if OUT not in raw:
    k='import 沿線_北投至淡水.txt 25.063 121.5203';assert k in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+'\nimport %s 25.063 121.5203'%OUT))
