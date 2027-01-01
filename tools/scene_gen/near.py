"""軌道近兩側:高架直結道床、第三軌護蓋、電纜架、隔音板、電纜溝、圍籬、灌木與高架下綠帶。

外觀依實景照片整理,貼圖全部由程式畫出。最後才跑:會依 scene.txt 目前的物件避讓。
"""
import sys,os,math;sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['tools','.']
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import scene_cli as cli
from track import TRACK_WIDTH
OUT='近軌_民權西路至淡水_校正.txt';T='textures/沿線/';rng=np.random.default_rng(23)
STN=[100, 1120, 2632, 3726, 4834, 5703, 6303, 7572, 8391, 9155, 10764, 12198, 13075, 15183, 17107, 19223]  # 月台中央里程
WALL=((9566,10126),(10796,11466),(14266,14916))       # 藍黃隔音牆的路段(示意)
# 北投到關渡依車窗影片核對(2024 年平原側、2026 年靠山側),里程為往淡水軌,起訖約有數十公尺誤差:
# 列出的路段是藍黃隔音牆,其餘沒有圍籬,只有低矮雜草
HTD=(17150,18862)                                      # 紅樹林到淡水的圍籬、牆與樹由 htd.py 產生,這裡不放
SEEN=(9750,13050);SEEN_WALL=(((9914,11134),(11224,13050)),((12208,13050),))  # 往淡水軌外側(靠山)、往象山軌外側(平原)
# ---- 貼圖
def noise(w,h,c,a,blur=0):
    n=rng.normal(0,1,(h,w))
    if blur:
        k=np.hypot(*np.meshgrid(np.fft.fftfreq(w),np.fft.fftfreq(h)));n=np.fft.ifft2(np.fft.fft2(n)*np.exp(-(k*blur)**2)).real;n/=n.std()
    return np.ones((h,w,3))*np.array(c,float)+(n*a)[...,None]
KEEP=('道碴.png','道碴枕木.png','高架護欄.png')          # 已換成 CC0 素材做的圖,重跑時不覆蓋;仍照算,後面的亂數順序才不會變
def save(a,f):
    if f not in KEEP: Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+f)
def textures():
    # 直結道床:寬 2.6 公尺、長 2.8 公尺(4 組扣件)
    a=noise(256,256,(98,74,61),8,22)+rng.normal(0,6,(256,256,1));px=256/2.6
    a[:,:18]*=1.25;a[:,-18:]*=1.25;a[:,108:148]*=.62
    for r in(-1,1):
        x=128+r*TRACK_WIDTH/2*px;l,h=int(x-19),int(x+19);a[:,l:h]=a[:,l:h]*.8+np.array((142,118,102))*.28;a[:,l-3:l]*=.5;a[:,h:h+3]*=.5
        for y in range(0,256,64): a[y+24:y+40,int(x-13):int(x+13)]=(46,36,32);a[y+29:y+35,int(x-17):int(x+17)]=(74,52,42)
    save(a,'直結道床.png')
    a=noise(256,256,(112,97,86),20)                   # 道碴+混凝土枕木:一張 4 根,間距 0.7 公尺
    a=a*.75+noise(256,256,(112,97,86),14,9)*.25
    for y in range(0,256,64):
        a[y+20:y+44,12:244]=noise(232,24,(142,134,123),8);a[y+44:y+48,12:244]*=.6
        a[y+18:y+46,96:160]=a[y+18:y+46,96:160]*.45+noise(64,28,(104,90,80),20)*.55  # 中央被道碴半埋
    for r in(-1,1):
        x=128+r*TRACK_WIDTH/2*px;a[:,int(x-14):int(x+14)]*=np.array((.8,.7,.64))
        for y in range(0,256,64): a[y+27:y+37,int(x-12):int(x+12)]=(66,50,42)
    save(a,'道碴枕木.png')
    save(noise(256,256,(108,96,87),21),'道碴.png')
    a=noise(256,64,(214,213,206),5,30);a[-9:]*=.8;a[:,:3]*=.6;save(a,'第三軌護蓋.png')
    g=Image.new('RGBA',(256,32),(70,62,56,0));d=ImageDraw.Draw(g)
    for x in(20,148): d.rectangle((x,0,x+11,31),fill=(84,74,66,255))
    g.save(T+'護蓋支腳.png')
    # 電纜架:4 公尺一節,支架加三條電纜
    g=Image.new('RGBA',(512,64),(0,0,0,0));d=ImageDraw.Draw(g)
    for y,w,c in((10,9,(38,38,40)),(27,11,(52,50,50)),(46,9,(34,34,36))): d.rectangle((0,y,511,y+w),fill=c+(255,));d.line((0,y+1,511,y+1),fill=tuple(v+38 for v in c)+(255,),width=2)
    for x in range(20,512,128): d.rectangle((x,0,x+12,63),fill=(66,64,62,255))
    g.save(T+'電纜架.png')
    # 高架護欄:4 公尺一張,含接縫與雨痕
    a=noise(512,256,(126,121,113),7,40)+rng.normal(0,5,(256,512,1));s=np.convolve(rng.normal(0,1,600),np.ones(9)/9,'same')[:512]*3
    a*=(1-np.clip(s,0,1)[None,:]*np.linspace(.34,.04,256)[:,None])[...,None];a[:14]*=1.12
    for x in(0,256): a[:,x:x+4]*=.45
    save(a,'高架護欄.png')
    # 金屬隔音板:4 公尺一張
    a=noise(512,128,(121,126,129),4,30)
    for x in range(0,512,128): a[:,x:x+7]=(176,179,179);a[:,x+7:x+10]*=.6
    a[:9]=(188,191,190);a[60:65]=(166,169,169);save(a,'金屬隔音板.png')
    a=noise(256,256,(112,110,104),6,20)+rng.normal(0,6,(256,256,1));a[::64]*=.45;a[1::64]*=.6
    for y in range(24,256,64): a[y:y+12,60:84]*=.6;a[y:y+12,172:196]*=.6
    save(a,'電纜溝蓋.png')
    # 鏽色鐵柵:4 公尺一張
    g=Image.new('RGBA',(512,256),(86,58,44,0));d=ImageDraw.Draw(g)
    for x in range(4,512,16): c=int(rng.integers(-14,14));d.rectangle((x,8,x+5,255),fill=(92+c,64+c,50+c,255))
    for y in(26,206): d.rectangle((0,y,511,y+9),fill=(78,54,43,255))
    for x in(0,256): d.rectangle((x,0,x+13,255),fill=(70,50,42,255))
    g.save(T+'鐵柵.png')
    # 藍黃隔音牆:4 公尺一張
    a=np.zeros((256,512,3))
    for y0,y1,c in((0,26,(44,84,146)),(26,96,(72,128,176)),(96,160,(132,172,184)),(160,226,(206,194,142)),(226,256,(168,164,150))): a[y0:y1]=noise(512,y1-y0,c,4)
    a[:,::16]*=.88
    for x in range(0,512,128): a[26:226,x:x+6]=(78,86,94)
    save(a,'隔音牆_藍黃.png')
    # 灌木帶:8 公尺一張,上緣不規則
    g=Image.new('RGBA',(1024,256),(52,78,34,0));d=ImageDraw.Draw(g)
    top=[60+34*math.sin(x/1024*2*math.pi*3+1)+24*math.sin(x/1024*2*math.pi*7) for x in range(1024)]
    for i in range(9000):
        x=int(rng.integers(0,1024));t=max(10,top[x]);y=t+(256-t)*rng.random()**.8;r=rng.uniform(4,10);k=.62+.5*(1-(y-t)/(256-t))+rng.uniform(-.16,.16)
        c=np.array((86,116,52) if rng.random()<.8 else (120,132,62))*k
        for o in(-1024,0,1024): d.ellipse((x+o-r,y-r*.6,x+o+r,y+r*.6),fill=tuple(int(v) for v in c)+(255,))
    g.save(T+'灌木帶.png')
    # 市區地面:16 公尺一張,柏油與地磚
    a=noise(512,512,(134,132,126),7,60)+rng.normal(0,6,(512,512,1))
    a[:,320:]=noise(192,512,(150,143,132),6,40)+rng.normal(0,4,(512,192,1));a[::16,320:]*=.88;a[:,320::16]*=.88;a[:,316:322]=(170,168,160)
    for x,y,w,h in((40,60,130,90),(180,300,110,150),(20,400,90,70)): a[y:y+h,x:x+w]*=.9
    save(a,'市區地面.png')
    a=np.ones((128,64,3))*np.array((34,36,38.));g=Image.fromarray(a.astype('uint8'));d=ImageDraw.Draw(g)
    d.ellipse((14,14,50,50),fill=(96,40,26));d.ellipse((14,62,50,98),fill=(40,226,120));d.rectangle((10,106,54,126),fill=(214,140,40));g.save(T+'號誌.png')
textures()
if '--tex' in sys.argv: sys.exit()
# ---- 場景與避讓
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n'
imp=f'import {OUT} 25.0657556 121.5181223'
old=open(OUT,encoding='utf-8',newline='').read() if os.path.exists(OUT) else ''
open(OUT,'w').close()
try: scene,_=cli.parse('scene.txt')
except BaseException: open(OUT,'w',encoding='utf-8',newline='').write(old);raise
def samp(r):
    o=[]
    for d,g in r:
        for t in np.arange(0,g.length,1.):
            p,f=g.get_position_orientation(t);o.append((*p,f[0],f[1],d+t))
    return np.array(o)
RT=[samp(r) for r in cli.split_routes(scene)]
EX=list(RT)
for r in cli.split_routes(scene):
    for d,g in r:
        for b in g.visual_branches:
            P=np.array(b['points'],float);k=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,[0,2]],axis=0).T))];t=np.r_[np.arange(0,k[-1]-.05,1.),k[-1]];EX.append(np.column_stack([np.interp(t,k,P[:,i]) for i in range(3)]+[t*0]*3))
BX=np.array([[*b[1:4],math.radians(b[5]),*b[7:10]] for _,b in scene.buildings if abs(b[4])<20 and abs(b[6])<20],float)
BG=np.array(['市區地面' in str(b[16]) for _,b in scene.buildings if abs(b[4])<20 and abs(b[6])<20]) # 裁成小塊的市區地面也算地面
CY=np.array([[*c[1:4],c[7],c[8]] for _,c in scene.cylinders if abs(c[4])<20 and abs(c[6])<20],float)
HL=np.array([h[1:6] for _,h in scene.hills if h[0]=='hill'],float)
C=20.;GD={}
def reg(key,x,z,rx,rz):
    for i in range(int((x-rx)//C),int((x+rx)//C)+1):
        for j in range(int((z-rz)//C),int((z+rz)//C)+1): GD.setdefault((key,i,j),[]).append(reg.n)
for reg.n,(x,y,z,a,w,d,h) in enumerate(BX): c,s=abs(math.cos(a)),abs(math.sin(a));reg('b',x,z,(w*c+d*s)/2+1,(w*s+d*c)/2+1)
for reg.n,q in enumerate(CY): reg('c',q[0],q[2],q[3]+1,q[3]+1)
for reg.n,q in enumerate(HL): reg('h',q[0],q[2],q[3],q[3])
TR=[]
for k,e in enumerate(EX):
    for i in range(len(e)): TR.append((e[i,0],e[i,1],e[i,2],k))
TR=np.array(TR)
for reg.n,q in enumerate(TR): reg('t',q[0],q[2],0,0)
key=lambda k,p:(k,int(p[0]//C),int(p[1]//C))
def inside(p,m=0.,gnd=False):
    i=GD.get(key('b',p))
    if not i: return BX[:0]
    if gnd: i=[k for k in i if k<len(BG) and BG[k] or BX[k,4]*BX[k,5]>1500]
    b=BX[i];dx,dz=p[0]-b[:,0],p[1]-b[:,2];c,s=np.cos(b[:,3]),np.sin(b[:,3]);return b[(np.abs(dx*c-dz*s)<b[:,4]/2+m)&(np.abs(dx*s+dz*c)<b[:,5]/2+m)]
def hit(p,lo,hi,m=0.,big=0.,cyl=True):
    b=inside(p,m)
    if ((b[:,1]<hi)&(b[:,1]+b[:,6]>lo)&(b[:,4]*b[:,5]>=big)).any(): return True
    i=GD.get(key('c',p)) if cyl else None
    if i: c=CY[i];return bool(((np.hypot(c[:,0]-p[0],c[:,2]-p[1])<c[:,3]+m)&(c[:,1]<hi)&(c[:,1]+c[:,4]>lo)).any())
    return False
def ground(p):                                       # 大片地面的頂
    b=inside(p,0.,True);t=b[:,1]+b[:,6];t=t[t<2];return t.max() if len(t) else None
def hillh(p):
    i=GD.get(key('h',p))
    if not i: return -99
    h=HL[i];d=np.hypot(h[:,0]-p[0],h[:,2]-p[1]);k=d<h[:,3];return (h[k,1]+h[k,4]*.5*(np.cos(np.pi*d[k]/h[k,3])+1)).max() if k.any() else -99
def tdist(p,y=None,skip=-1):
    r=99.;i0,j0=int(p[0]//C),int(p[1]//C)
    for i in(-1,0,1):
        for j in(-1,0,1):
            n=GD.get(('t',i0+i,j0+j))
            if n:
                q=TR[n];q=q[q[:,3]!=skip]
                if y is not None: q=q[np.abs(q[:,1]-y)<2.5]
                if len(q): r=min(r,np.hypot(q[:,0]-p[0],q[:,2]-p[1]).min())
    return r
def at(w,s,lat=0.):
    f=RT[w];q=min(max(s,0),len(f)-1.001);i=int(np.searchsorted(f[:,5],s,'right')-1);i=min(max(i,0),len(f)-2);u=min(max((s-f[i,5])/max(f[i+1,5]-f[i,5],.01),0),1);p=f[i]+(f[i+1]-f[i])*u
    return np.array((p[0]+lat*p[4],p[2]-lat*p[3])),p[1]
def pieces(w,a,b,mx=48.):
    f=RT[w];hd=np.unwrap(np.arctan2(f[:,4],f[:,3]));s=a
    while s<b-1:
        i=min(np.searchsorted(f[:,5],s),len(f)-1);n=mx
        while n>6:
            j=min(np.searchsorted(f[:,5],min(s+n,b)),len(f)-1);m=(i+j)//2
            if np.ptp(hd[i:j+1])*n/8<.05 and np.abs(f[i:j+1,1]-np.linspace(f[i,1],f[j,1],j-i+1)).max()<.02: break
            n-=3
        e=min(s+n,b);yield s,e;s=e
O=['#近軌(世界座標子場景):高架直結道床、第三軌護蓋、電纜架、隔音板、電纜溝、圍籬、灌木、綠帶','#由 tools/scene_gen/near.py 產生']
def slab(w,a,b,lat,wd,y,h,tex,uv,abs_y=None):
    (p,y0),(q,y1)=at(w,a,lat),at(w,b,lat);L=math.hypot(*(q-p));m=(p+q)/2
    if abs_y is not None: y0=y1=abs_y
    O.append('building %.2f %.3f %.2f %.2f %.2f 0 %g %.2f %g 沿線/%s %s'%(m[0],(y0+y1)/2+y,m[1],math.degrees(math.atan2(y1-y0,L)),math.degrees(math.atan2(q[0]-p[0],q[1]-p[1])),wd,L+.05,h,tex,uv(L)))
def clear(w,a,b,lats,lo,hi,m=0.,big=0.,cyl=True):
    for s in np.linspace(a+.3,b-.3,max(2,int((b-a)/4)+1)):
        for l in lats:
            p,y=at(w,s,l)
            if hit(p,y+lo,y+hi,m,big,cyl): return False
    return True
def road(w,a,b,lat,wd,tex):                          # 取代空照圖底板上的道路
    for s in np.arange(a,b,20.):
        g=ground(at(w,s+10,lat)[0])
        if g is None: continue
        slab(w,s,s+20.2,lat,wd,-.2,.24,tex,lambda L:'0 0 0 2 4 %.2f'%(3*L/9),g);p=at(w,s+10,lat);q=at(w,s+11,lat)[0]-p[0];BX_add.append((p[0][0],g-.2,p[0][1],math.radians(90-math.degrees(math.atan2(q[1],q[0]))),wd,20.2,.24))
BX_add=[]
O.append('#圓山站旁道路(示意)');road(0,1129,1380,-13,8,'道路.png')
n0=len(BX);BX=np.vstack([BX,BX_add])
for i,(x,y,z,a,w_,d,h) in enumerate(BX_add): reg.n=n0+i;reg('b',x,z,11,11)
cnt={};add=lambda k:cnt.__setitem__(k,cnt.get(k,0)+1)
def side(w,s):                                       # 另一條軌道在左(+1)或右(-1),與間距
    p,_=at(w,s);o=RT[1-w];f=RT[w][min(int(np.searchsorted(RT[w][:,5],s)),len(RT[w])-1)];j=np.hypot(o[:,0]-p[0],o[:,2]-p[1]).argmin();l=(o[j,0]-p[0])*f[4]-(o[j,2]-p[1])*f[3];return (1 if l>0 else -1),abs(l),o[j,1]
for w in(0,1):
    END=RT[w][-1,5];O.append('#軌道 %d'%(w+1))
    for a,b in pieces(w,0,END):
        mid=(a+b)/2;p,y=at(w,mid);sg,gap,oy=side(w,mid);grade=y<1.6 and mid>9266
        slept=False
        q=inside(p);slept=(np.abs(q[:,4]-2.6)<.01).any() and (np.abs(q[:,6]-.05)<.01).any() and ((np.abs(q[:,1]-y)<.6)&(np.abs(q[:,6]-.05)<.01)).any()
        if not slept: slab(w,a,b,0,2.6,.075,.05,'直結道床.png',lambda L:'0 0 0 2 4 %.2f'%(3*L/2.8));add('直結道床')
        # 第三軌:高架在外側,平面在內側;遇月台或岔軌換邊
        for sd in((sg,-sg) if grade else(-sg,sg)):
            if clear(w,a,b,(1.36*sd,1.5*sd),.2,.33) and min(tdist(at(w,s,1.42*sd)[0],y,w) for s in(a,mid,b))>1.5:
                u=rng.random();slab(w,a,b,1.42*sd,.2,.19,.15,'第三軌護蓋.png',lambda L:'%.2f 0 0 2 %.2f 3'%(u,L));slab(w,a,b,1.42*sd,.05,.06,.14,'護蓋支腳.png',lambda L:'%.2f 0 0 2 %.2f 3'%(u,L));add('第三軌');break
    # 高架護欄內側電纜架、外側金屬隔音板
    for a,b in pieces(w,900,END,24.):
        mid=(a+b)/2;p,y=at(w,mid);sg,gap,oy=side(w,mid)
        if y<3: continue
        par=[sd for sd in(-1,1) if all(hit(at(w,s,2.1*sd)[0],y+.25,y+.5) for s in(a+.5,mid,b-.5))]
        for sd in par:
            if clear(w,a,b,(1.88*sd,),.36,.62): slab(w,a,b,1.9*sd,.12,.3,.32,'電纜架.png',lambda L:'%.2f 0 0 2 %.2f 3'%(rng.random(),L));add('電纜架')
        nst=min(abs(mid-t) for t in STN)
        if -sg in par and nst>130 and math.sin(mid/310.)>-.1 and clear(w,a,b,(-sg*2.1,),1.,1.5): slab(w,a,b,-sg*2.1,.06,.62,.75,'金屬隔音板.png',lambda L:'0 0 0 2 %.2f 3'%L);add('隔音板')
    # 平面段:兩軌間道碴與電纜溝、外側圍籬
    for a,b in pieces(w,9516,END,24.):
        mid=(a+b)/2;p,y=at(w,mid);sg,gap,oy=side(w,mid)
        if y>1.2: continue
        if w==0 and 3.3<gap<7 and abs(oy-y)<.35 and abs(side(w,a)[1]-gap)<.4 and abs(side(w,b)[1]-gap)<.4 and clear(w,a,b,(sg*gap/2,),.25,2.,.2):
            slab(w,a,b,sg*gap/2,gap-2.5,-.5,.52,'道碴.png',lambda L:'%.2f 0 0 2 %.2f %.2f'%(rng.random(),max(1,gap-2.5)*2,1.5*L));slab(w,a,b,sg*gap/2,.6,-.2,.3,'電纜溝蓋.png',lambda L:'0 0 0 2 4 %.2f'%(3*L/3));add('電纜溝')
        sd=-sg;g=ground(at(w,mid,sd*3.6)[0])
        if g is None or g-y>.8: continue               # 地下段不放
        m0=mid if w==0 else RT[0][np.hypot(RT[0][:,0]-p[0],RT[0][:,2]-p[1]).argmin(),5];seen=SEEN[0]<m0<SEEN[1]
        if HTD[0]<m0<HTD[1]: continue
        blk=any(abs((m0 if seen else mid)-t)<100 for t in STN);bare=seen and not any(u<m0<v for u,v in SEEN_WALL[w])
        if bare:                                      # 沒有圍籬的路段
            for lat in(3.2,4.4):
                if blk or rng.random()>.6 or any(hit(at(w,s,sd*lat)[0],g+.08,g+1.,.25) or tdist(at(w,s,sd*lat)[0])<2.6 for s in np.linspace(a,b,5)): continue
                slab(w,a,b,sd*lat,.05,-.05,rng.uniform(.3,.6),'灌木帶.png',lambda L:'%.2f 0 0 2 %.2f 3'%(rng.random(),L/2),g);add('雜草')
            continue
        for lat in(3.5,2.9):
            P=[at(w,s,sd*lat)[0] for s in np.linspace(a,b,7)]
            if blk or any(hit(q,g+.25,g+2.,.25) or hillh(q)>g+.4 or tdist(q)<lat-.5 for q in P): continue
            wall=seen or sd<0 and any(u<mid<v for u,v in WALL)
            slab(w,a,b,sd*lat,.12 if wall else .04,0,2.4 if wall else 1.7,'隔音牆_藍黃.png' if wall else '鐵柵.png',lambda L:'0 0 0 2 %.2f 3'%L,g);add('隔音牆' if wall else '鐵柵')
            for off,hh in((.7,1.5),(1.7,2.1)):
                if not any(hit(at(w,s,sd*(lat+off))[0],g+.08,g+2.,.3) or tdist(at(w,s,sd*(lat+off))[0])<3 for s in(a,mid,b)): slab(w,a,b,sd*(lat+off),.05,-.05,hh*rng.uniform(.85,1.15),'灌木帶.png',lambda L:'%.2f 0 0 2 %.2f 3'%(rng.random(),L/2),g);add('灌木')
            break
    # 高架下綠帶、灌木與樹
    n=0
    for a in np.arange(1200,END-12,12.):
        b=a+12;mid=a+6;p,y=at(w,mid);sg,gap,oy=side(w,mid);sd=-sg;g=ground(at(w,mid,sd*3)[0])
        if g is None or y-g<3.2 or any(abs(mid-t)<90 for t in STN): continue
        if HTD[0]<RT[0][np.hypot(RT[0][:,0]-p[0],RT[0][:,2]-p[1]).argmin(),5]<HTD[1]: continue
        for wd in(11.,8.,5.5,3.5):
            P=[at(w,s,sd*l)[0] for s in np.linspace(a,b,5) for l in np.linspace(.3,wd,5)]
            if any(hit(q,g+.03,g+2.5,.2,12.,False) or hillh(q)>g or ground(q)!=g for q in P): continue
            n+=1;slab(w,a-.1,b+.1,sd*wd/2,wd,-.2,.25+.01*(n%2)+.005*w,'草地.png',lambda L:'%.2f %.2f 0 2 %.2f 2.2'%(rng.random(),rng.random(),wd*.24),g);add('綠帶')
            for l in((1.2,3.4) if wd<8 else(1.2,4.,wd-1)):
                if rng.random()<.75: slab(w,a,b,sd*l,.05,-.05,rng.uniform(.9,1.7),'灌木帶.png',lambda L:'%.2f 0 0 2 %.2f 3'%(rng.random(),L/2),g);add('灌木')
            if wd>=8 and rng.random()<.7:
                q=at(w,mid+rng.uniform(-4,4),sd*(wd-1.4))[0]
                if tdist(q)>5.6 and not hit(q,g+.2,g+6,1.6): O.append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png'%(q[0],g,q[1],rng.uniform(5.5,8.5)));add('樹')
            break
        if w==0 and 3.5<gap<14 and abs(oy-y)<1:
            q=[at(w,s,sg*l)[0] for s in(a,mid,b) for l in np.linspace(.3,gap-.3,4)]
            if not any(hit(t,g+.03,g+2.5,.2,12.,False) or ground(t)!=g for t in q): slab(w,a-.1,b+.1,sg*gap/2,gap,-.2,.24+.01*(n%2),'草地.png',lambda L:'%.2f 0 0 2 %.2f 2.2'%(rng.random(),gap*.24),g);add('綠帶')
    # 號誌與機箱
    for t in STN[1:-1]:
        for s in(t+96,t-96):
            sg=side(w,s)[0]
            for sd in(sg,-sg):
                p,y=at(w,s,sd*1.86)
                if not hit(p,y+.1,y+1.,.1) and tdist(p,y,w)>1.8: slab(w,s-.12,s+.12,sd*1.86,.24,0,.85,'號誌.png',lambda L:'0 0 0 2 4 3');add('號誌');break
    for s in np.arange(9766,END-200,230.):
        sg=side(w,s)[0];p,y=at(w,s,-sg*2.75);g=ground(p)
        if g is not None and y<1.2 and not hit(p,g+.2,g+1.4,.3): slab(w,s-.5,s+.5,-sg*2.75,.45,0,1.15,'素面.png',lambda L:'0 0 0 2 2 2',g);add('機箱')
# 岔軌與支線的道床
O.append('#岔軌與支線')
for ne,e in enumerate(EX[2:]):
    g=np.gradient(e[:,[0,2]],axis=0);g/=np.maximum(np.hypot(*g.T),1e-6)[:,None];s=np.r_[0,np.cumsum(np.hypot(*np.diff(e[:,[0,2]],axis=0).T))];RT.append(np.column_stack([e[:,:3],g,s]));w=len(RT)-1
    for a,b in pieces(w,0,s[-1],12. if len(e)<200 else 48.):
        p,y=at(w,(a+b)/2);q=inside(p)
        q=q[(np.abs(q[:,1]-y)<.6)&(np.abs(q[:,6]-.05)<.01)]       # 與別的道床完全重合才略過;剛岔開的地方兩片會部分重疊
        if (np.abs((p[0]-q[:,0])*np.cos(q[:,3])-(p[1]-q[:,2])*np.sin(q[:,3]))<.12).any(): continue
        slab(w,a,b,0,2.6,.068-.006*(ne%2 if len(e)<200 else 0),.05,'道碴枕木.png' if y<1.6 else '直結道床.png',lambda L:'0 0 0 2 4 %.2f'%(3*L/2.8));add('支線道床')
# 同貼圖排在一起:相鄰物件互相接觸,交錯排列會讓桌面版無法合併繪製
HD=O[:2];BY={}
for l in O[2:]:
    if l[0]!='#': BY.setdefault(l.split('沿線/')[1].split('.png')[0],[]).append(l)
O=HD+[x for k in sorted(BY,key=lambda k:k not in('草地','道碴','道路','道路_四線')) for x in ['#'+k]+BY[k]]
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print(cnt,'共',len(O)-4)
if imp not in raw:
    k='import 軌旁_北投至淡水.txt 25.0657556 121.5181223';assert k in raw;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+NL+imp))
