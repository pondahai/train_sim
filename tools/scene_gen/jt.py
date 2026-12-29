"""劍潭站:懸吊屋頂、島式月台、分成南北兩段的站房、劍潭路與站前鋪面。相對座標 x=左(西)、z=往士林、y=0 為軌面。

屋頂長寬、塔柱與鋼纜的配置讀自「捷運技術」第 53 期劍潭站屋頂懸吊系統論文的設計圖(圖小,塔柱尺寸約有 1 公尺誤差);
月台長度、出入口與道路位置取自 OpenStreetMap(© OpenStreetMap contributors,ODbL);外觀參考實景照片,貼圖全部由程式畫出。
樓梯、電扶梯、電梯的位置與站房內部是示意。參數 --tex 只重畫貼圖。改了之後要重跑 via.py、near.py。
"""
import sys,math;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
OUT='劍潭站.txt';T='textures/沿線/';rng=np.random.default_rng(15);FB='C:/Windows/Fonts/msjhbd.ttc'
F=lambda s:ImageFont.truetype(FB,s)
def noise(w,h,c,a,blur=0):
    n=rng.normal(0,1,(h,w))
    if blur: k=np.hypot(*np.meshgrid(np.fft.fftfreq(w),np.fft.fftfreq(h)));n=np.fft.ifft2(np.fft.fft2(n)*np.exp(-(k*blur)**2)).real;n/=n.std()
    return np.ones((h,w,3))*np.array(c,float)+(n*a)[...,None]
img=lambda a:Image.fromarray(np.clip(a,0,255).astype('uint8'))
def save(a,f): (a if isinstance(a,Image.Image) else img(a)).save(T+f)
def textures():
    a=noise(256,256,(158,188,166),4,20)                       # 屋面:淺綠金屬板,橫向是沿軌方向的板縫
    a[::32]*=.74;a[1::32]*=1.08;a[:,::128]*=.86;save(a,'劍潭_屋面.png')
    a=noise(64,64,(52,88,72),4);a[::16]*=.7;save(a,'劍潭_屋簷.png')
    a=noise(512,256,(226,218,200),2,40)                       # 天花板:整個拱寬 x 5.7 公尺,格狀淺凹
    a[:14]*=.86;a[-14:]*=.86
    for x in(150,346): a[14:242,x:x+16]*=.9;a[14:242,x+16:x+20]*=.78
    for x in(0,512-26): a[:,x:x+26]*=.93
    a[14:20]*=.8;a[236:242]*=1.04;save(a,'劍潭_天花板.png')
    save(noise(64,64,(196,187,170),2),'劍潭_肋梁.png')
    a=noise(256,256,(196,198,196),3);a[:,::16]*=.8;a[::128]*=.7;save(a,'劍潭_簷下板.png')
    a=noise(256,256,(142,141,136),6,30)+rng.normal(0,4,(256,256,1));a*=(1-np.clip(np.convolve(rng.normal(0,1,300),np.ones(9)/9,'same')[:256]*3,0,1)*.12)[None,:,None];a[::128]*=.85;save(a,'劍潭_塔柱.png')
    a=noise(128,128,(214,160,84),6,12);a[:6]*=.7;a[-6:]*=.7;save(a,'劍潭_索夾.png');save(noise(64,64,(206,164,88),4),'劍潭_柱頭.png')
    a=noise(128,64,(188,192,195),3)*(.78+.3*np.sin(np.linspace(0,math.pi*2,128))**2)[None,:,None];save(a,'劍潭_銀柱.png')
    a=noise(64,64,(176,180,182),3);a[::8]*=.45;a[1::8]*=.45;save(a,'劍潭_百葉.png');save(noise(64,64,(58,60,64),3),'劍潭_鋼纜.png')
    a=noise(256,256,(128,126,121),5)                          # 月台地磚 60 公分,一張 4x4
    for i in range(4):
        for j in range(4): a[i*64:i*64+64,j*64:j*64+64]*=rng.uniform(.95,1.05)
    a[::64]*=.7;a[:,::64]*=.7;save(a,'劍潭_月台磚.png')
    a=noise(256,256,(176,174,167),5)                          # 廣場鋪面 30 公分小磚
    for i in range(0,256,32):
        for j in range(0,256,32): a[i:i+32,j:j+32]*=rng.uniform(.94,1.05)
    a[::32]*=.8;a[:,::32]*=.8;save(a,'劍潭_鋪面.png')
    a=noise(256,192,(150,128,112),7);a[::64]*=.6;a[:,::128]*=.6;save(a,'劍潭_花崗石.png')
    # 站房立面:8.75 x 4.4 公尺,花格窗、石材基座、紅色橫梁
    g=img(noise(1024,512,(34,38,40),3));d=ImageDraw.Draw(g)
    for x in range(0,1024,512):
        for y0,y1 in((112,232),(258,404)):
            d.rectangle((x+30,y0,x+482,y1),fill=(48,58,60))
            for q in range(x+42,x+482,20): d.line((q,y0,q,y1),fill=(156,160,158),width=4)
            d.line((x+30,y0+30,x+482,y0+30),fill=(156,160,158),width=4);d.line((x+30,y1-26,x+482,y1-26),fill=(156,160,158),width=4)
            for q in range(x+70,x+470,110): d.rectangle((q,y0+22,q+46,y0+56),outline=(156,160,158),width=4)
        d.rectangle((x+30,232,x+482,258),fill=(150,146,138));d.rectangle((x,100,x+30,512),fill=(152,154,152));d.rectangle((x+482,100,x+512,512),fill=(152,154,152))
    d.rectangle((0,404,1024,512),fill=(178,158,142));[d.line((x,404,x,512),fill=(120,106,96),width=3) for x in range(0,1024,128)];d.line((0,458,1024,458),fill=(120,106,96),width=3)
    d.rectangle((0,0,1024,100),fill=(196,28,34));[d.line((x,0,x,100),fill=(140,20,26),width=3) for x in range(0,1024,170)];save(g,'劍潭_站房.png')
    g=Image.new('RGB',(1024,160),(200,28,34));d=ImageDraw.Draw(g);d.text((250,78),'劍潭站',font=F(84),fill='white',anchor='mm');d.text((560,86),'JIANTAN',font=F(50),fill='white',anchor='mm');save(g,'劍潭_門楣.png')
    for n in(1,2,3):
        g=Image.new('RGB',(160,160),(248,212,30));ImageDraw.Draw(g).text((80,78),str(n),font=F(124),fill=(24,24,24),anchor='mm');save(g,f'劍潭_出口{n}.png')
    for f,s,t in(('南','2','往 2 號出口'),('北','1·3','往 1、3 號出口')):
        g=Image.new('RGB',(1024,160),(40,42,46));d=ImageDraw.Draw(g);d.text((30,78),s,font=F(110),fill='white',anchor='lm');x=60+d.textlength(s,F(110));d.text((x,58),'出口',font=F(74),fill='white',anchor='lm');d.text((x+6,126),'EXIT',font=F(38),fill='white',anchor='lm')
        d.text((x+200,58),t,font=F(48),fill=(250,214,40),anchor='lm');d.line((930,110,930,40),fill='white',width=14);d.line((900,72,930,36,960,72),fill='white',width=14);save(g,f'劍潭_指標_{f}.png')
    # 站名帶:12 公尺一張
    g=img(noise(2048,104,(186,30,34),3));d=ImageDraw.Draw(g)
    for x in range(0,2048,256): d.line((x,0,x,104),fill=(132,18,22),width=4);d.ellipse((x+122,46,x+134,58),fill=(120,16,20))
    d.rectangle((420,6,1240,98),fill=(188,30,34));d.rounded_rectangle((440,14,520,90),14,fill='white');d.text((480,34),'R',font=F(34),fill=(30,30,30),anchor='mm');d.text((480,68),'15',font=F(34),fill=(30,30,30),anchor='mm')
    d.text((545,50),'劍潭',font=F(72),fill='white',anchor='lm');d.text((710,54),'JIANTAN',font=F(36),fill='white',anchor='lm');d.text((900,40),'(北藝中心)',font=F(42),fill='white',anchor='lm');d.text((904,80),"Taipei Performing Arts Center",font=F(18),fill='white',anchor='lm')
    save(g,'劍潭站看板單.png')
    # 劍潭路:四車道單向,9 公尺一節;斑馬線 1 公尺一節
    a=noise(512,256,(74,75,78),5)
    for x in(8,498): a[:,x:x+6]=(220,220,216)
    for x in(128,256,384): a[20:134,x-3:x+3]=(220,220,216)
    save(a,'道路_劍潭路.png');a=noise(128,64,(74,75,78),5);a[:30]=noise(128,30,(222,222,216),5);save(a,'道路_斑馬線.png')
textures()
if '--tex' in sys.argv: sys.exit()
O=[]
ONE='0 0 0 2 4 3'
rep=lambda a,b,ta,tb,u=0.,v=0.:'%.3f %.3f 0 2 %.3f %.3f'%(u,v,4*a/ta,3*b/tb)
tx=lambda t:t if '/' in t else f'沿線/{t}.png'
def B(x,y,z,w,d,h,tex,uv=ONE,rx=0,ry=0,rz=0): O.append('building %.2f %.3f %.2f %.2f %.2f %.2f %.2f %.2f %.3f %s %s'%(x,y,z,rx,ry,rz,w,d,h,tx(tex),uv))
def flat(x0,x1,z0,z1,y0,y1,tex,ta,tb): B((x0+x1)/2,y0,(z0+z1)/2,x1-x0,z1-z0,y1-y0,tex,rep(x1-x0,z1-z0,ta,tb))
def wall(x,z0,z1,y0,y1,th,tex,tl,tt): B(x,y0,(z0+z1)/2,th,z1-z0,y1-y0,tex,rep(z1-z0,y1-y0,tl,tt))
def cyl(x,y,z,r,h,tex,uv=ONE,rx=0,ry=0): O.append('cylinder %.2f %.2f %.2f %.2f %.2f 0 %g %.2f %s %s'%(x,y,z,rx,ry,r,h,tx(tex),uv))
def rod(P,Q,r,tex='劍潭_鋼纜'):                                   # 圓桿:P 到 Q
    u=np.subtract(Q,P).astype(float);L=np.linalg.norm(u);u/=L;cyl(*P,r,L,tex,ONE,-math.degrees(math.acos(u[1])),math.degrees(math.atan2(u[0],u[2])))
def post(P,Q,w,d,tex='劍潭_塔柱',ext=.0):                         # 方柱:P 到 Q,截面 w(橫向) x d(縱向)
    u=np.subtract(Q,P).astype(float);L=np.linalg.norm(u);u/=L;p=np.array(P,float)-u*ext
    B(*p,w,d,L+2*ext,tex,rep(max(w,d),L+2*ext,3,3,len(O)%7/7,len(O)%5/5),math.degrees(math.atan2(-u[2],u[1])),0,math.degrees(math.asin(u[0])))
def slope(x,P,Q,w,h,tex,uv=None,lift=0.):                        # 斜板,P、Q=(y,z) 為頂面兩端
    dy,dz=Q[0]-P[0],Q[1]-P[1];L=math.hypot(dy,dz);a=math.atan2(dy,abs(dz));s=1 if dz>0 else -1
    B(x,(P[0]+Q[0])/2-h*math.cos(a)+lift,(P[1]+Q[1])/2+h*math.sin(a)*s,w,L,h,tex,uv(L) if uv else rep(w if w>h else L,L if w>h else h,1.2,1.2),math.degrees(a),0 if s>0 else 180)
CX,ZC,G=7.13,78.,-6.65                                          # 兩軌中線、屋頂中心、地面
Y=lambda h:h-6.05                                               # 設計圖上的高度 → 軌面座標
PX0,PX1,PZ0,PZ1,PY=1.9,12.45,1.,155.,1.                         # 月台
# ---- 屋頂:中央圓拱 + 兩側斜簷,187.6 x 16 公尺
RL,RW=187.6,16.;R0,R1=ZC-RL/2,ZC+RL/2;AW,YS,YK,NS=4.83,4.98,6.25,8
arch=lambda x:YS+(YK-YS)*(1-((x-CX)/AW)**2)                     # 天花板底面
AX=np.linspace(CX-AW,CX+AW,NS+1)
def seg(xa,xb,ya,yb,zc,d,h,tex,uv): a=math.atan2(yb-ya,xb-xa);B((xa+xb)/2,(ya+yb)/2,zc,math.hypot(xb-xa,yb-ya)+.03,d,h,tex,uv,0,0,-math.degrees(a))
NB=RL/5.7
for k in range(NS):
    a,b=AX[k],AX[k+1];seg(a,b,arch(a),arch(b),ZC,RL-.4,.12,'劍潭_天花板','%.4f %.3f 0 2 %.4f %.2f'%(k/NS,.5,4/NS,3*NB))
    seg(a,b,arch(a)+.12,arch(b)+.12,ZC,RL,.3,'劍潭_屋面',rep(1.3,RL,4,4,k*.3%1))
EX=(CX-RW/2,CX+RW/2);YE=4.55                                    # 簷口
for s in(-1,1):
    xi,xo=CX+s*AW,CX+s*RW/2;q=[(xi,YS),(xo,YE)];q=q if s>0 else q[::-1];(xa,ya),(xb,yb)=q
    seg(xa,xb,ya,yb,ZC,RL-.4,.1,'劍潭_簷下板',rep(3.2,RL,3.2,4));seg(xa,xb,ya+.1,yb+.1,ZC,RL,.3,'劍潭_屋面',rep(3.2,RL,4,4,.4))
    wall(xo,R0-.05,R1+.05,YE-.06,YE+.46,.16,'劍潭_屋簷',2,2)
    wall(CX+s*(AW-.22),R0+.3,R1-.3,YS-.52,YS+.06,.14,'劍潭站看板單',12,.62)
    B(CX+s*(AW+.16),YS-.3,ZC,.24,RL-8,.09,'室內_燈條',rep(1,RL,1,4))
    for z in(R0,R1): seg(xa,xb,ya-.02,yb-.02,z,.16,.5,'劍潭_屋簷',ONE)
for z in(R0,R1):
    for k in range(NS): seg(AX[k],AX[k+1],arch(AX[k])-.02,arch(AX[k+1])-.02,z,.16,.52,'劍潭_屋簷',ONE)
HZ=[ZC+(i-12.5)*5.7 for i in range(26)]                         # 26 組吊索
for z in HZ+[R0+6,R1-6]:
    for k in range(NS): seg(AX[k],AX[k+1],arch(AX[k])-.17,arch(AX[k+1])-.17,z,.34,.2,'劍潭_肋梁',ONE)
YR=YK+.42
for s in(-1,1): B(CX+s*.95,YR-.1,ZC,.3,RL-6,.5,'劍潭_屋簷',rep(.3,RL,2,2))
B(CX,YR-.12,ZC,1.6,RL-6,.32,'劍潭_屋面',rep(1.6,RL,4,4))
# ---- 塔柱:門形,往外傾斜,上窄下寬
TOP=35.;RUN=15.5;HALF=87.5
LEG=[(-.6,7.),(2.4,5.9),(4.9,4.7),(7.6,4.3),(13.,3.5),(20.,2.55),(27.,1.75),(30.,1.45)]   # (高度, 柱中心離中線)
ANC=[]
for s in(-1,1):                                                 # -1 南塔、1 北塔
    z=lambda h:ZC+s*(HALF-RUN+RUN*h/TOP)
    dep=lambda h:3.4-.6*h/TOP
    for q in(-1,1):
        for (h0,l0),(h1,l1) in zip(LEG,LEG[1:]): post((CX+q*l0,Y(h0),z(h0)),(CX+q*l1,Y(h1),z(h1)),1.15,dep(h0),ext=.08)
    for h,t,w in((15.2,1.2,6.6),(23.8,.9,4.2)): B(CX,Y(h),z(h+t/2),w,2.6,t,'劍潭_塔柱',rep(w,t,3,3),math.degrees(math.atan2(-s*RUN,TOP)))
    zt=z(33.);nk=29.2                                           # 塔頂鞍座:上長下短
    post((CX,Y(nk),z(nk)),(CX,Y(34.4),z(34.4)),4.02,3.2)
    for v in(-1,1): post((CX,Y(30.2),z(30.2)),(CX,Y(34.1),z(34.1)+v*3.6),4.0,2.)
    B(CX,Y(33.7),z(34.4),4.1,10.2,1.3,'劍潭_塔柱',rep(10,1.3,3,3))
    # 背拉索與錨座
    for run,lat in((35.,2.9),(52.5,2.3)):
        za=ZC+s*(HALF+run);mid=CX if s>0 else CX+max(0,-za-35)*.055
        for q in(-1,1):
            A=(mid+q*lat,G+1.7,za);rod(A,(CX+q*1.1,Y(32.6),z(32.6)+s*1.5),.15)
            B(A[0],G-.1,za+s*.4,2.5,7.6,.75,'劍潭_塔柱',rep(7.6,.75,3,3));B(A[0],G-.9,za+s*.9,2.3,4.6,2.5,'劍潭_塔柱',rep(4.6,2.5,3,3),-s*32)
# ---- 主索、吊索、索夾
zs=HALF-1.;cab=lambda z:8.7+(Y(32.2)-8.7)*((z-ZC)/zs)**2
P=[ZC-zs]+HZ+[ZC+zs]
for q in(-1,1):
    for a,b in zip(P,P[1:]): rod((CX+q*.42,cab(a),a),(CX+q*.42,cab(b),b),.13)
    for z in HZ: cyl(CX+q*.3,YR,z,.05,cab(z)-YR,'劍潭_鋼纜')
for z in HZ:
    t=math.degrees(math.atan(2*(Y(32.2)-8.7)*(z-ZC)/zs**2));B(CX,cab(z)-.5,z,1.7,1.0,.85,'劍潭_索夾',ONE,t);B(CX,cab(z)+.3,z,2.1,1.25,.3,'劍潭_索夾',ONE,t)
# ---- 月台:中央留出樓梯與電扶梯開口
W0,W1=CX-2.2,CX+2.2;FL=G+.95;RUNW=(PY-FL)/math.tan(math.radians(30))
BK=((9.,1),(42.5,-1),(97.,1),(146.,-1))                          # (上端 z, 往下的方向)
HOLE=sorted(tuple(sorted((z,z+s*9.6))) for z,s in BK)
def deck(x0,x1,a,b): flat(x0,x1,a,b,-1.15,PY-.02,'劍潭_塔柱',3,3);flat(x0,x1,a,b,PY-.02,PY,'劍潭_月台磚',2.4,2.4)
deck(PX0,W0,PZ0,PZ1);deck(W1,PX1,PZ0,PZ1);p=PZ0
for a,b in HOLE+[(PZ1,PZ1)]:
    if b>p and a>p: deck(W0,W1,p,a)
    p=b
for x,k in((PX0,1),(PX1,-1)):
    B(x+k*.1,PY,ZC,.16,141.6,1.35,'月台門','0 0 0 2 48 3');B(x+k*.1,PY+1.35,ZC,.2,141.6,.07,'室內_紅',rep(1,140,4,4))
    B(x+k*.55,PY-.01,ZC,.1,PZ1-PZ0,.02,'劍潭_鋼纜');B(x+k*1.05,PY-.01,ZC,.3,PZ1-PZ0-2,.022,'月台警戒線',rep(.3,152,.3,.3))
    for a,b in((PZ0,ZC-70.8),(ZC+70.8,PZ1)): wall(x+k*.1,a,b,PY,PY+1.2,.05,'室內_玻璃欄板',2,1.2)
for z in(PZ0,PZ1): B(CX,PY,z,PX1-PX0,.05,1.2,'室內_玻璃欄板',rep(10.5,1.2,2,1.2));B(CX,PY+1.2,z,PX1-PX0,.12,.1,'劍潭_銀柱',ONE)
for z0,s in BK:
    z1=z0+s*RUNW;a,b=sorted((z0,z0+s*9.6))
    slope(CX-1.05,(PY,z0),(FL,z1),1.9,.3,'室內_樓梯階',lambda L:rep(1.9,L,1.9,2.6))
    slope(CX+1.1,(PY,z0),(FL,z1),1.,.16,'室內_電扶梯階',lambda L:rep(1,L,1,3.2));slope(CX+1.1,(PY,z0),(FL,z1),1.6,.6,'室內_不銹鋼',lambda L:rep(1.6,L,1.2,2.4),-.1)
    for x in(CX+.45,CX+1.75): slope(x,(PY,z0),(FL,z1),.14,.8,'室內_不銹鋼',None,.85);slope(x,(PY,z0),(FL,z1),.16,.09,'室內_黑膠',None,.94)
    slope(CX-2.05,(PY,z0),(FL,z1),.08,.07,'劍潭_銀柱',None,.95)
    for x in(W0,W1):                                            # 開口側牆與欄杆
        wall(x,a,b,-1.3,PY+.02,.14,'劍潭_花崗石',2.4,1.8);wall(x,a,b,PY,PY+1.,.06,'室內_玻璃欄板',2,1);B(x,PY+1.,(a+b)/2,.24,b-a+.2,.2,'劍潭_銀柱',ONE)
        ze=z0+s*RUNW/2;wall(x,min(z0,z1),max(z0,z1),FL,-1.15,.1,'劍潭_花崗石',2.4,1.8)
    ze=z0+s*9.6;B(CX,-1.2,ze,W1-W0,.14,PY+1.2,'劍潭_花崗石',rep(4.4,2.2,2.4,1.8));B(CX,PY,ze,W1-W0,.06,1.,'室內_玻璃欄板',rep(4.4,1,2,1));B(CX,PY+1.,ze,W1-W0+.2,.24,.2,'劍潭_銀柱',ONE)
    # 吊掛指示牌
    zg=z0-s*1.8;t='南' if z0<ZC else '北';B(CX,3.45,zg,3.3,.14,.52,f'劍潭_指標_{t}');B(CX,3.97,zg,3.5,.24,.16,'劍潭_銀柱',ONE)
    for x in(-1.2,1.2): B(CX+x,4.1,zg,.06,.06,arch(CX+x)-4.1,'劍潭_鋼纜')
for z in(29.,114.):                                             # 電梯
    B(CX,PY,z,2.3,2.4,2.3,'輕軌玻璃',rep(2.3,2.3,2.3,2.3));B(CX,PY+2.3,z,2.5,2.6,.5,'室內_不銹鋼')
    for q in(-1,1): B(CX,PY,z+q*1.22,1.5,.06,2.1,'室內_電梯門')
CL=[z for z in np.arange(ZC-7.5*8.75,ZC+7.6*8.75,8.75)]
for i,z in enumerate(CL):                                       # 兩排銀柱、金色翼形柱頭、V 形斜撐
    for q in(-1,1):
        x=CX+q*2.72;cyl(x,PY,z,.42,.24,'劍潭_花崗石');cyl(x,PY+.24,z,.35,2.35,'劍潭_銀柱');cyl(x,PY+2.59,z,.37,.45,'劍潭_百葉','0 0 0 2 4 3')
        for v in(-1,1): B(x+v*.4,PY+3.08,z,.95,.5,.26,'劍潭_柱頭',ONE,0,0,-v*20)
        B(x,PY+3.,z,.42,.52,.3,'劍潭_柱頭')
        if i%2==0:
            for v in(-1,1): xe=x-q*.35;rod((x,PY+3.25,z),(xe,arch(xe)+.02,z+v*1.15),.08,'劍潭_銀柱')
        else: B(x,PY+1.35,z+.37,.4,.03,.9,'出口牌','0 0 0 2 1.2 3')
for z in(23.5,58.,72.,86.,118.5,132.):                      # 座椅
    for q in(-1,1): B(CX+q*.36,PY+.4,z,.5,2.4,.08,'劍潭_花崗石',ONE);B(CX+q*.36,PY,z,.36,1.9,.4,'劍潭_花崗石',ONE)
for z in(51.,92.):                        # 車站資訊圖
    B(CX,1.9,z,1.9,.1,1.95,'劍潭_銀柱');[B(CX+q,PY,z,.1,.1,2.95,'劍潭_銀柱') for q in(-1.02,1.02)]
    for q in(-1,1): O.append('building %.2f 1.95 %.2f 0 0 0 1.8 .02 1.85 劍潭站告示牌.jpg 0 0 0 2 4 3'%(CX,z+q*.06))
for z in(55.,110.): cyl(CX,PY,z,.24,.85,'室內_不銹鋼')
# ---- 站房:劍潭路兩側各一段
HX0,HX1,HT=1.65,12.65,-1.2
H=((-32.,44.),(95.,178.));E3=(100.5,109.5)
for n,(a,b) in enumerate(H):
    flat(HX0,HX1,a,b,G-.1,FL,'劍潭_花崗石',2.4,1.8);flat(HX0+.2,HX1-.2,a+.3,b-.3,FL,FL+.02,'劍潭_月台磚',2.4,2.4)
    for lo,hi in((a,min(b,PZ0)),(max(a,PZ1),b)):               # 月台以外的站房頂
        if hi>lo: flat(HX0,HX1,lo,hi,HT,-.95,'劍潭_塔柱',3,3)
    for x in(HX0+.15,HX1-.15):
        for p,q in([(a,b)] if n==0 or x<CX else [(a,E3[0]),(E3[1],b)]): B(x,G,(p+q)/2,.3,q-p,HT-G,'劍潭_站房',rep(q-p,1,8.75,1))
    for x,s in((HX0,-1),(HX1,1)): B(x+s*.1,HT-1.,(a+b)/2,.36,b-a+.6,1.,'紅鋼',rep(b-a,1,4,4))
    inner,outer=(b,a) if n==0 else(a,b);B(CX,G,inner,HX1-HX0,.3,HT-G,'劍潭_站房',rep(11,1,8.75,1))
    s=-1 if n==0 else 1                                         # 端部出入口
    for x0,x1 in((HX0,HX0+2.6),(HX1-2.6,HX1)): B((x0+x1)/2,G,outer,x1-x0,.4,HT-G,'劍潭_花崗石',rep(2.6,5.4,2.4,1.8))
    B(CX,HT-1.25,outer+s*.12,HX1-HX0+.5,.5,1.25,'紅鋼',rep(11,1.2,4,4));B(CX,HT-1.05,outer+s*.4,5.4,.08,.85,'劍潭_門楣');B(CX+3.4,HT-1.2,outer+s*.5,1.05,.3,1.1,f'劍潭_出口{2-n}')
    flat(CX-3.4,CX+3.4,*sorted((outer,outer+s*2.)),G-.1,FL,'劍潭_花崗石',2.4,1.8)
    for i in range(6): d=.34;B(CX,G-.1,outer+s*(2.+d*(i+.5)),6.8,d,.1+.95-.158*(i+1),'劍潭_鋪面',rep(6.8,.34,2.4,2.4))
    for x in(-3.4,0,3.4): slope(CX+x,(FL,outer+s*2.),(G+.05,outer+s*4.),.07,.07,'劍潭_銀柱',None,.95);[B(CX+x,yy,outer+s*zz,.07,.07,.95,'劍潭_銀柱') for yy,zz in((FL,2.),(G,4.))]
    for q in range(4): B(CX-2.4+q*1.6,FL,outer-s*9.,.26,1.7,1.05,'室內_閘門')
# 3 號出口:往西側伸出
xa,xb=HX1,18.;m=sum(E3)/2
flat(xa,xb,*E3,G-.1,FL,'劍潭_鋪面',2.4,2.4);flat(xa-.2,xb+.2,E3[0]-.3,E3[1]+.3,HT-.35,HT-.05,'劍潭_塔柱',3,3)
for z in E3: B((xa+xb)/2,G,z,xb-xa,.3,HT-.3-G,'劍潭_站房',rep(xb-xa,1,8.75,1));B((xa+xb)/2,HT-1.15,z,xb-xa+.4,.5,1.,'紅鋼',rep(5,1,4,4))
B(xb+.1,HT-1.3,m,.4,E3[1]-E3[0]+.5,1.15,'紅鋼',rep(9,1.1,4,4));B(xb+.34,HT-1.15,m,.06,5.4,.85,'劍潭_門楣');B(xb+.42,HT-1.25,E3[0]+.9,.3,1.05,1.05,'劍潭_出口3')
for z in(E3[0]+.4,E3[1]-.4): B(xb-.2,G,z,.6,.6,HT-.4-G,'室內_不銹鋼')
for i in range(6): d=.34;B(xb+d*(i+.5),G-.1,m,d,7.4,.1+.95-.158*(i+1),'劍潭_鋪面',rep(.34,7.4,2.4,2.4))
# ---- 站外:鋪面、劍潭路、斑馬線(路面檔名含「道路」,via.py 會自動避開)
GT=G+.12
for a,b in((-66,-36),(-36,-5),(-5,22),(22,49.5),(88.5,115),(115,146),(146,177),(177,206)): flat(-21.5,26.5 if b<60 else 21.5,a,b,G-.3,GT,'劍潭_鋪面',2.4,2.4)
flat(-21.5,26.5,65.4,70.6,G-.2,G+.14,'劍潭_鋪面',2.4,2.4)
def road(xm,zm,L,w,ry): B(xm,G-.2,zm,w,L,.24,'道路_劍潭路',rep(1,L,1,9),0,ry)
for z,w in((79.,16.),(58.,14.)):
    road(-7.,z,70.,w,90);road(33.5,z-.6,14.,w,90+4)
    d=(107,-31);n=math.hypot(*d);ry=math.degrees(math.atan2(d[0],d[1]))
    for i in range(3): t=(i+.5)/3;road(38.5+d[0]*t,z-1.2+d[1]*t,n/3+.5,w,ry)
for x in(20.6,-17.):
    for z,w in((79.,16.),(58.,14.)): B(x,G-.14,z,4.,w-.6,.2,'道路_斑馬線',rep(1,w-.6,1,1))
for x in(-9,23):                                                # 行人號誌、路燈
    for z in(48.5,89.5): cyl(x,GT,z,.07,3.2,'劍潭_鋼纜');B(x,GT+2.3,z,.32,.28,.75,'號誌')
for z in list(range(-58,45,17))+list(range(100,200,17)):
    for x in(-20,25): cyl(x,GT,z,.08,6.6,'劍潭_銀柱');B(x+(.7 if x<0 else -.7),GT+6.5,z,1.6,.3,.12,'劍潭_銀柱')
for z in list(range(-50,40,17))+list(range(112,200,17)):
    for x in(-17.5,): O.append('tree %.1f %.2f %.1f 6.5 沿線/樹_闊葉.png'%(x,GT,z))
key=lambda l:(l.split()[0],next((w for w in l.split() if w.endswith(('.png','.jpg'))),''))
O.sort(key=key)
HEAD=open(OUT,encoding='utf-8-sig').read().split('\n')[0] if open(OUT,encoding='utf-8-sig').read(8).startswith('#EDITOR') else ''
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(([HEAD.rstrip('\r')] if HEAD else [])+['#劍潭站(tools/scene_gen/jt.py 產生):懸吊屋頂、月台、站房、劍潭路','#相對座標:原點=前一個軌道指令起點;橋面與橋墩由 高架橋_民權西路至北投_校正.txt 提供']+O)+'\n');print('物件',len(O))
