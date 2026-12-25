"""民權西路站:地下一樓島式月台與正上方的地面層大廳。相對座標 x=左、z=行進方向、y=0 為軌面。

配置依維基百科(紅線大廳在地面層、月台在地下一樓、半高月台門、大廳無柱由鋼桁架撐起屋頂),
外觀參考實景照片;貼圖全部由程式畫出,閘門與電扶梯的數量和位置是示意。橘線月台沒有做。
"""
import os,sys,math;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
OUT='民權西路站.txt';T='textures/沿線/';rng=np.random.default_rng(5);FB='C:/Windows/Fonts/msjhbd.ttc'
def noise(w,h,c,a): return np.ones((h,w,3))*np.array(c,float)+rng.normal(0,a,(h,w,1))
def save(a,f): (a if isinstance(a,Image.Image) else Image.fromarray(np.clip(a,0,255).astype('uint8'))).save(T+f)
F=lambda s:ImageFont.truetype(FB,s)
def sign(f,items,w=1024,bg=(18,18,20)):
    g=Image.new('RGB',(w,160),bg);d=ImageDraw.Draw(g);x=26
    for k,v in items:
        if k=='line': d.rounded_rectangle((x,34,x+92,126),14,fill=v[1]);d.text((x+46,80),v[0],font=F(66),fill=(255,255,255),anchor='mm');x+=112
        elif k=='t': d.text((x,20),v[0],font=F(66),fill=v[2] if len(v)>2 else (255,255,255));d.text((x+3,102),v[1],font=F(32),fill=v[2] if len(v)>2 else (255,255,255));x+=max(d.textlength(v[0],F(66)),d.textlength(v[1],F(32)))+34
        elif k=='y': d.text((x,80),v,font=F(96),fill=(250,214,40),anchor='lm');x+=d.textlength(v,F(96))+34
        elif k=='a':                                 # 箭頭:角度 0=上
            a=math.radians(v);R=lambda p,q:(x+48+p*math.cos(a)-q*math.sin(a),80+p*math.sin(a)+q*math.cos(a))
            d.line([R(0,42),R(0,-34)],fill=(255,255,255),width=14);d.line([R(-32,-6),R(0,-40),R(32,-6)],fill=(255,255,255),width=14,joint='curve');x+=120
    save(g,f)
def textures():
    a=noise(256,256,(150,148,143),5)                 # 60 公分地磚,一張 4x4
    for i in range(4):
        for j in range(4): a[i*64:i*64+64,j*64:j*64+64]*=rng.uniform(.94,1.05)
    a[::64]*=.62;a[:,::64]*=.62;a[1::64]*=.8;a[:,1::64]*=.8;save(a,'室內_地磚.png')
    a=noise(256,64,(226,176,54),5)
    for x in range(8,256,16): a[8:56,x:x+7]*=.8
    save(a,'室內_導盲磚.png')
    g=Image.fromarray(noise(512,512,(222,221,215),2).astype('uint8'));d=ImageDraw.Draw(g)   # 摺面天花板,6.5 公尺一張
    d.polygon([(0,0),(256,256),(0,512)],fill=(206,205,199));d.polygon([(512,0),(256,256),(512,512)],fill=(212,211,205))
    for t in range(0,513,64): d.line((t,0,t,512),fill=(178,177,171));d.line((0,t,512,t),fill=(178,177,171))
    for q in((0,0,512,512),(512,0,0,512)): d.line(q,fill=(120,119,115),width=3)
    d.rectangle((60,236,120,250),fill=(70,70,70));d.rectangle((392,236,452,250),fill=(70,70,70));save(g,'室內_天花板.png')
    save(noise(64,64,(44,44,46),4),'室內_暗色.png');a=noise(256,32,(255,255,255),0);a[:,::64]=(150,150,150);a[:,1::64]=(190,190,190);save(a,'室內_燈條.png')
    a=noise(256,256,(236,238,240),2);a[126:129]*=.72;a[:,126:128]*=.8;a[:,60:84]=255;save(a,'室內_白柱.png')
    a=noise(128,128,(158,162,165),3)+rng.normal(0,5,(1,128,1));a[:,62:65]*=.78;save(a,'室內_不銹鋼.png')
    save(noise(64,64,(196,26,38),3),'室內_紅.png');save(noise(64,64,(24,24,26),3),'室內_黑膠.png')
    a=noise(128,256,(92,94,96),4)                    # 電扶梯踏階:8 階
    for y in range(0,256,32): a[y:y+3]=(236,196,40);a[y+3:y+9]*=.45;a[y+9:y+32,::6]*=.72
    save(a,'室內_電扶梯階.png')
    a=noise(128,256,(168,164,156),4)
    for y in range(0,256,32): a[y:y+4]=(208,176,60);a[y+4:y+13]*=.6
    save(a,'室內_樓梯階.png')
    g=Image.new('RGBA',(256,128),(0,0,0,0));d=ImageDraw.Draw(g)   # 玻璃欄板:桌面版不支援半透明,用細網點
    for y in range(128):
        for x in range((y%4)//2*2,256,4): d.point((x,y),fill=(176,204,206,255))
    for x in(0,127,250): d.rectangle((x,0,x+5,127),fill=(150,154,157,255))
    d.rectangle((0,118,255,127),fill=(150,154,157,255));save(g,'室內_玻璃欄板.png')
    a=noise(512,256,(178,164,152),7)                 # 石材牆
    a[::128]*=.6;a[:,::128]*=.6;save(a,'室內_石材.png');a=noise(512,256,(228,229,226),3);a[::128]*=.75;a[:,::128]*=.8;save(a,'室內_白牆.png')
    a=noise(512,256,(128,128,124),4);a[:,::128]*=.5;a[::128]*=.6;a[222:]*=.55;save(a,'室內_軌道牆.png')
    g=Image.new('RGBA',(512,128),(0,0,0,0));d=ImageDraw.Draw(g);c=(58,66,66,255)   # 桁架
    d.rectangle((0,0,511,11),fill=c);d.rectangle((0,116,511,127),fill=c)
    for x in range(0,512,128): d.line((x,122,x+64,6),fill=c,width=8);d.line((x+64,6,x+128,122),fill=c,width=8)
    save(g,'室內_桁架.png')
    g=Image.new('RGBA',(256,64),(0,0,0,0));d=ImageDraw.Draw(g);d.polygon([(0,63),(128,0),(255,63)],fill=(214,220,216,255));d.line([(0,63),(128,1),(255,63)],fill=(110,118,116,255),width=4);save(g,'室內_山牆.png')
    g=Image.fromarray(noise(512,256,(222,232,224),2).astype('uint8'));d=ImageDraw.Draw(g)
    for x in range(0,513,128): d.line((x,0,x,256),fill=(120,130,126),width=6);d.line((x,0,x+128,256),fill=(150,160,154),width=3);d.line((x+128,0,x,256),fill=(150,160,154),width=3)
    d.line((0,1,512,1),fill=(110,120,116),width=6);save(g,'室內_天窗.png')
    g=Image.fromarray(noise(192,128,(156,160,163),3).astype('uint8'));d=ImageDraw.Draw(g);d.rectangle((6,8,186,22),fill=(70,74,78));d.rectangle((14,40,70,100),fill=(236,200,40));d.ellipse((30,52,54,76),fill=(30,30,30));d.rectangle((110,44,176,60),fill=(40,170,90));save(g,'室內_閘門.png')
    g=Image.new('RGB',(256,256),(206,208,206));d=ImageDraw.Draw(g);d.rectangle((0,0,256,44),fill=(30,86,156));d.text((128,22),'售票/加值',font=F(28),fill=(255,255,255),anchor='mm');d.rectangle((30,64,170,150),fill=(26,60,96));d.rectangle((40,74,160,140),fill=(120,190,220));d.rectangle((186,70,230,120),fill=(60,62,64));d.rectangle((40,176,216,214),fill=(80,82,84));save(g,'室內_售票機.png')
    g=Image.new('RGB',(512,256),(196,192,180));d=ImageDraw.Draw(g)
    for x in(10,178,346): d.rectangle((x,46,x+156,176),fill=(66,88,98));d.line((x+20,170,x+90,52),fill=(120,146,156),width=8)
    d.rectangle((0,0,512,34),fill=(150,154,156));d.text((256,17),'旅客詢問處 Information',font=F(24),fill=(20,20,20),anchor='mm');d.rectangle((0,184,512,196),fill=(120,122,124));save(g,'室內_詢問處.png')
    g=Image.new('RGB',(256,320),(158,162,165));d=ImageDraw.Draw(g);d.rectangle((24,60,232,320),fill=(196,200,203));d.line((128,60,128,320),fill=(60,62,64),width=5);d.rectangle((66,10,190,48),fill=(20,40,110));d.text((128,29),'電梯 Lift',font=F(24),fill=(255,255,255),anchor='mm');save(g,'室內_電梯門.png')
    # 燈箱(自繪沿線風景)
    for n,(t,sk,gd) in enumerate((('淡水夕照',((250,176,90),(238,110,80)),(44,70,104)),('關渡大橋',((150,200,236),(214,234,244)),(60,120,126)),('紅樹林',((176,216,210),(236,240,214)),(50,104,58)),('北投溫泉',((206,220,232),(240,236,226)),(112,140,96)))):
        g=Image.new('RGB',(512,256));d=ImageDraw.Draw(g)
        for y in range(256): k=y/255;d.line((0,y,512,y),fill=tuple(int(sk[0][i]*(1-k)+sk[1][i]*k) for i in range(3)))
        d.polygon([(0,170),(90,120),(190,160),(300,96),(420,150),(512,124),(512,256),(0,256)],fill=tuple(int(v*.8+40) for v in gd));d.rectangle((0,190,512,256),fill=gd)
        if n==0: d.ellipse((340,110,400,170),fill=(255,236,170))
        if n==1: d.arc((60,100,300,280),180,360,fill=(200,40,40),width=9);d.arc((220,70,480,290),180,360,fill=(200,40,40),width=9);d.rectangle((0,186,512,194),fill=(200,40,40))
        if n==2: [d.ellipse((x,160+y,x+60,210+y),fill=(40+y,96+y,50)) for x,y in((10,0),(70,14),(150,4),(330,10),(400,0),(450,16))]
        if n==3: [d.ellipse((x,60,x+50,180),fill=(246,248,250)) for x in(120,160,205,250)]
        d.text((26,18),t,font=F(46),fill=(255,255,255),stroke_width=3,stroke_fill=(50,50,60));save(g,f'室內_燈箱{n+1}.png')
    R,O_=(206,30,44),(240,140,20)
    sign('室內_指標_出口.png',[('a',0),('y','1·2·3·4'),('t',('出口','Exit',(250,214,40))),('t',('大廳','Concourse'))])
    sign('室內_指標_轉乘.png',[('a',180),('line',('O',O_)),('t',('中和新蘆線','Zhonghe-Xinlu Line')),('y','5-10')])
    sign('室內_指標_淡水.png',[('y','1'),('line',('R',R)),('t',('淡水 北投','Tamsui / Beitou')),('a',-90)])
    sign('室內_指標_象山.png',[('y','2'),('line',('R',R)),('t',('象山 大安','Xiangshan / Daan')),('a',90)])
    sign('室內_指標_月台.png',[('a',0),('line',('R',R)),('t',('淡水信義線','Tamsui-Xinyi Line')),('t',('往月台','To Platforms'))])
    for n,(t,e) in enumerate((('民權西路','Minquan W. Rd.'),('錦西街','Jinxi St.'),('南廣場','South Plaza'),('天祥路','Tianxiang Rd.'))): sign(f'室內_出口{n+1}.png',[('y',str(n+1)),('t',('出口','Exit',(250,214,40))),('t',(t,e)),('a',0)])
    g=Image.new('RGB',(1024,160),(12,12,12));d=ImageDraw.Draw(g);d.text((30,46),'往淡水',font=F(62),fill=(255,150,30));d.text((300,46),'列車即將進站',font=F(62),fill=(255,150,30));d.text((840,46),'1:30',font=F(62),fill=(90,230,110));save(g,'室內_列車資訊.png')
    g=Image.new('RGB',(1024,96),(196,26,38));d=ImageDraw.Draw(g);d.text((300,48),'民權西路',font=F(58),fill=(255,255,255),anchor='mm');d.text((640,50),'MINQUAN W. RD.',font=F(40),fill=(255,255,255),anchor='mm');save(g,'室內_民權西路站看板單.png')
textures()
O=[]
rep=lambda a,b,ta,tb,u=0.:'%.2f 0 0 2 %.3f %.3f'%(u,4*a/ta,3*b/tb)
ONE='0 0 0 2 4 3'
def B(x,y,z,w,h,d,tex,uv=ONE,rx=0,ry=0): O.append('building %.2f %.3f %.2f %.2f %g 0 %.2f %.2f %.3f 沿線/室內_%s.png %s'%(x,y,z,rx,ry,w,d,h,tex,uv))
def wall(x,z0,z1,y0,y1,th,tex,tl,th_): B(x,y0,(z0+z1)/2,th,y1-y0,z1-z0,tex,rep(z1-z0,y1-y0,tl,th_))
def flat(x0,x1,z0,z1,y0,y1,tex,ta,tb): B((x0+x1)/2,y0,(z0+z1)/2,x1-x0,y1-y0,z1-z0,tex,rep(x1-x0,z1-z0,ta,tb))
def cyl(x,y,z,r,h,tex): O.append('cylinder %.2f %.2f %.2f 0 0 0 %g %.2f 沿線/室內_%s.png 0 0 0 1 4 %.2f'%(x,y,z,r,h,tex,max(1,h/2)))
def slope(x,P,Q,w,h,tex,uv=None,lift=0.):                # P、Q=(y,z) 為頂面兩端
    dy,dz=Q[0]-P[0],Q[1]-P[1];L=math.hypot(dy,dz);a=math.atan2(dy,abs(dz));s=1 if dz>0 else -1
    cy,cz=(P[0]+Q[0])/2-h*math.cos(a)+lift,(P[1]+Q[1])/2+h*math.sin(a)*s
    B(x,cy,cz,w,h,L,tex,uv(L) if uv else rep(w if w>h else L,L if w>h else h,1.2,1.2),math.degrees(a),0 if s>0 else 180)
XL,XR,XC=1.9,14.9,8.4;Z0,Z1=-14.,186.;PY,CE,FL=1.,5.,6.7;TX2=16.8   # 月台兩緣、端點、月台面、天花板、大廳地面
HZ0,HZ1,HX0,HX1=5.,178.,-4.2,21.2                               # 大廳範圍
# 右側軌道自 z=119 起向左彎(由 scene.txt 的路線量得),月台右緣跟著軌道
X2=lambda z:float(np.interp(z,[119,159,167,212],[16.8,16.28,16.13,14.35]));xr=lambda z:X2(z)-1.9
SEG=[(-14,30),(30,75),(75,119),(119,141),(141,163),(163,171),(171,186)]
def edge(k,o,a,b,y0,y1,w,tex,tl=4,tw=4,uv=None):            # 沿月台邊緣的長條;o=離邊緣往月台內的距離
    if k>0: B(XL+o,y0,(a+b)/2,w,y1-y0,b-a,tex,uv(b-a) if uv else (rep(w,b-a,tw,tl) if w>y1-y0 else rep(b-a,y1-y0,tl,tw)));return
    for p,q in SEG:
        p,q=max(p,a),min(q,b)
        if q-p<.5: continue
        x0,x1=xr(p)-o,xr(q)-o;L=math.hypot(q-p,x1-x0)+.02
        B((x0+x1)/2,y0,(p+q)/2,w,y1-y0,L,tex,uv(L) if uv else (rep(w,L,tw,tl) if w>y1-y0 else rep(L,y1-y0,tl,tw)),0,math.degrees(math.atan2(x1-x0,q-p)))
# ---- 軌道層
flat(-2.8,20,-60,200,-1,0,'暗色',4,4)
flat(XL,12.9,Z0,Z1,0,PY,'地磚',2.4,2.4);edge(-1,1.1,Z0,Z1,0,PY-.006,2.2,'地磚',2.4,2.4)
B(XC,0,-37.5,XR-XL,5.2,45,'軌道牆',rep(45,5,8,5));B(7.4,0,193.2,10.8,5.2,14.4,'軌道牆',rep(14,5,8,5))
for x in(-2.8,20): wall(x,-60,200 if x<0 else 205,0,5.5,1,'軌道牆',8,5.5)
B(XC,0,-60.3,24,5.5,.6,'暗色')
for tx,e in((0,0.),(TX2,6.4)):                          # 起點以南的軌道(只有外觀)
    O.append('building %.2f .075 %.2f 0 0 0 2.6 %.2f .05 沿線/直結道床.png 0 0 0 2 4 %.2f'%(tx,(e-60)/2,e+60,3*(e+60)/2.8))
    for s in(-.75,.75): B(tx+s,.1,(e-60)/2,.08,.15,e+60,'不銹鋼',ONE)
for x0,x1 in((-2.8,XL),(XR,20)): flat(x0,x1,-60,205,CE,CE+.3,'暗色',4,4)
for z in range(-50,200,14):                             # 軌道牆燈箱與站名帶
    n=(z//14)%4+1
    for x,s in((-2.24,1),(19.44,-1)):
        if Z0<z<Z1-4: B(x,1.5,z,.1,1.9,3.8,f'燈箱{n}')
for x in(-2.24,19.44):
    wall(x,Z0,Z1,3.7,4.3,.08,'紅',4,4)
    for z in range(0,184,14): B(x*.996+(.05 if x<0 else -.0),3.72,z,.1,.56,6,'民權西路站看板單')
# 對向軌道出站後的隧道:接到主場景轉彎段的左牆(z=283 起)
T2=[(14.35,-6.70,212),(13.79,-6.48,220),(12.99,-6.25,228),(11.95,-6.03,236),(10.66,-5.80,244),(9.11,-5.58,252),(7.32,-5.36,260),(5.29,-5.13,267),(3.02,-4.91,275),(.5,-4.68,283),(-2.25,-4.46,290),(-5.22,-4.24,298),(-8.44,-4.01,305),(-11.89,-3.79,312)]
T2=[(15.,-6.7,195)]+T2
for (x0,y0,z0),(x1,y1,z1) in zip(T2,T2[1:]):
    L=math.hypot(x1-x0,z1-z0);ry=math.degrees(math.atan2(x1-x0,z1-z0));rx=math.degrees(math.atan2(y1-y0,L));nx,nz=(z1-z0)/L,-(x1-x0)/L;xm,zm,ym=(x0+x1)/2,(z0+z1)/2,(y0+y1)/2+6.7
    B(xm,ym-1.03,zm,6.9,1,L+.7,'軌道牆',rep(6.9,L,6,8),rx,ry);B(xm,ym+5.1,zm,7.6,.8,L+1,'暗色',rep(7,L,4,4),rx,ry)
    B(xm+3.4*nx,ym-1,zm+3.4*nz,.5,6.6,L+.6,'軌道牆',rep(L,6.6,8,6.6),0,ry)
    if 200<z0<300: B(xm-3.*nx,ym-1,zm-3.*nz,.4,6.6,L+.4,'軌道牆',rep(L,6.6,8,6.6),0,ry)
# ---- 電扶梯組:(起點 z, 方向)
BK=((44,1),(84,-1),(112,1),(142,-1));RUN=9.9;WX0,WX1=5.5,11.3
WL=[]
for z0,s in BK:
    z1=z0+s*RUN;a,b=sorted((z0+s*3.1,z1+s*.1));WL.append((a,b))
    for k in(-1,1):                                    # 兩側電扶梯
        x=XC+k*1.95
        slope(x,(PY,z0),(FL,z1),1.,.16,'電扶梯階',lambda L:rep(1,L,1,3.2));slope(x,(PY,z0),(FL,z1),1.5,.7,'不銹鋼',lambda L:rep(1.5,L,1.2,2.4),-.1)
        for q in(-.62,.62):
            slope(x+q,(PY,z0),(FL,z1),.16,.3,'不銹鋼',None,.2);slope(x+q,(PY,z0),(FL,z1),.04,.75,'玻璃欄板',lambda L:rep(L,1,2,1),.92);slope(x+q,(PY,z0),(FL,z1),.12,.09,'黑膠',None,1.0)
            for y,ze,t in((PY,z0,-s),(FL,z1,s)): zc=ze+t*.65;B(x+q,y,zc,.16,.2,1.3,'不銹鋼');B(x+q,y+.2,zc,.04,.72,1.3,'玻璃欄板');B(x+q,y+.92,zc,.12,.09,1.4,'黑膠');B(x+q,y+.2,ze+t*1.33,.12,.72,.08,'黑膠')
        for y,ze,t in((PY,z0,-s),(FL,z1,s)): B(x,y,ze+t*.7,1.,.02,1.4,'不銹鋼')
    slope(XC,(PY,z0),(FL,z1),2.2,.3,'樓梯階',lambda L:rep(2.2,L,2.2,2.6));slope(XC,(PY,z0),(FL,z1),.08,.06,'不銹鋼',None,.95)
    for zz in(a,b):                                    # 開口下緣的紅色封板
        B(XC,4.25,zz,WX1-WX0+.2,.78,.12,'紅')
    for x in(WX0,WX1): wall(x,a,b,4.25,5.03,.12,'紅',4,4);wall(x,a-.05,b+.05,FL,FL+1.,.05,'玻璃欄板',2,1);wall(x,a-.05,b+.05,FL+1,FL+1.1,.12,'不銹鋼',2,1)
    zc=a if s>0 else b;B(XC,FL,zc,WX1-WX0,1.,.05,'玻璃欄板',rep(5.8,1,2,1));B(XC,FL+1,zc,WX1-WX0+.1,.1,.12,'不銹鋼')
    B(XC,3.55,a+.1 if s>0 else b-.1,3.4,.53,.14,'指標_出口');B(XC,FL+3.1,z1+s*1.5,3.6,.56,.14,'指標_月台')
EL=(94.8,98.2)                                          # 電梯
ZS=[];p=HZ0
for a,b in sorted(WL+[EL]): ZS.append((p,a));p=b
ZS.append((p,HZ1))
for x0,x1,zz in((HX0,WX0,[(HZ0,HZ1)]),(WX1,HX1,[(HZ0,HZ1)]),(WX0,WX1,ZS)):
    for a,b in zz: flat(x0,x1,a,b,CE+.32,FL,'地磚',2.4,2.4)
for x0,x1,zz in((XL,WX0,[(-60,205)]),(WX1,XR,[(-60,205)]),(WX0,WX1,[(-60,ZS[0][1])]+ZS[1:-1]+[(ZS[-1][0],205)])):
    for a,b in zz: flat(x0,x1,a,b,CE,CE+.3,'天花板',6.5,6.5)
for x in(6.95,9.85):                                    # 電梯井兩側補板
    pass
B(XC,PY,96.5,2.8,CE-PY,3.4,'白牆',rep(3,4,4,4));B(XC,FL,96.5,2.8,3.4,3.4,'石材',rep(3,3.4,4,4));B(XC,FL+3.4,96.5,3.2,.25,3.8,'不銹鋼')
for y in(PY,FL):
    for z in(94.76,98.24): B(XC,y,z,1.7,2.4,.06,'電梯門')
for x in((WX0+XC-1.4)/2,(WX1+XC+1.4)/2): flat(x-.76,x+.76,EL[0],EL[1],CE,FL,'地磚',2.4,2.4)
# ---- 月台設備
for x,k in((XL,1),(XR,-1)):
    edge(k,.1,30,171,PY,PY+1.35,.14,'__門',uv=lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/10))))
    for a,b in((Z0,30),(171,Z1)): edge(k,.1,a,b,PY,PY+1.2,.06,'玻璃欄板',2,1.2)
    edge(k,.1,30,171,PY+1.35,PY+1.42,.2,'紅');edge(k,.55,Z0,Z1,PY-.01,PY+.012,.12,'導盲磚',1,.4);edge(k,1.5,Z0+2,Z1-2,PY-.01,PY+.014,.3,'導盲磚',1.2,.3)
    edge(k,.35,Z0,Z1,4.15,4.75,.14,'紅');edge(k,.35,Z0,Z1,4.75,5.02,.1,'暗色');edge(k,.35,Z0,Z1,4.05,4.15,.34,'燈條',uv=lambda L:'0 0 0 2 4 %d'%(3*max(1,round(L/4))))
    for z in range(8,180,18): edge(k,.35,max(z-2.75,119.1) if z==116 else z-2.75,z+2.75 if z!=116 else 124.6,4.19,4.71,.17,'民權西路站看板單',uv=lambda L:ONE)
    if k<0: x=XR-.5
    for z in(28,70,106,150): B(x+k*2.2,3.3,z,3.2,.5,.14,'指標_淡水' if k>0 else '指標_象山');[B(x+k*2.2+q,3.8,z,.05,1.2,.05,'不銹鋼') for q in(-1.2,1.2)]
    for z in(62,128): B(x+k*2.2,3.3,z,2.6,.42,.2,'列車資訊');[B(x+k*2.2+q,3.7,z,.05,1.3,.05,'不銹鋼') for q in(-1.,1.)]
for x in(4.6,12.2): B(x,CE-.06,86,.28,.07,196,'燈條','0 0 0 2 4 %d'%(3*50))
for z in(-8,6,20,34,63.5,103.5,127,152,166,179):
    cyl(XC,PY,z,.62,CE-PY,'白柱');cyl(XC,PY,z,.66,.28,'不銹鋼');cyl(XC,CE-.3,z,.66,.3,'不銹鋼')
    for k in(-1,1): B(XC+k*.66,2.6,z,.04,.38,1.,'民權西路站看板單')
for z in(0,13,27,58.5,108.5,159,172.5):                 # 座椅、垃圾桶
    for k in(-1,1): B(XC+k*.45,PY+.42,z,.5,.07,2.4,'不銹鋼');B(XC+k*.45,PY,z-.9,.4,.42,.08,'不銹鋼');B(XC+k*.45,PY,z+.9,.4,.42,.08,'不銹鋼')
for z in(9.5,155.5): cyl(XC,PY,z,.24,.85,'不銹鋼')
for z,k in((23.5,1),(149,-1)): B(XC,3.3,z,3.4,.53,.14,'指標_轉乘');[B(XC+q,3.8,z,.05,1.2,.05,'不銹鋼') for q in(-1.3,1.3)]
for z in(3,106,163): O.append('building %.2f 1.9 %.2f 0 90 0 .1 2 1.5 民權西路站告示牌.png'%(XC,z));[B(XC+q,PY,z,.08,2.5,.08,'不銹鋼') for q in(-1.05,1.05)]
for z,t in((Z0-.95,1),(Z1+.05,-1)):                     # 兩端機房門與燈箱
    for x in(4.2,12.6): B(x,PY,z+1 if t>0 else z,1.2,2.2,.1,'不銹鋼')
    B(XC,1.7,z+1 if t>0 else z,3.8,1.9,.1,'燈箱1' if t>0 else '燈箱2')
# ---- 地面層大廳
W0,W1,W2=FL,FL+3.2,FL+5.8
for x in(HX0,HX1):
    for a,b in((HZ0,60),(68,HZ1)): wall(x,a,b,W0,W1,.4,'石材',5,3)
    wall(x,HZ0,HZ1,W1,W2,.4,'白牆',6,3);k=1 if x<0 else -1
    B(x+k*.24,W0+2.5,64,.08,.62,4.,'出口4' if x<0 else '出口2')
    for z in(18,28,76,86,106,118,130,142,164): B(x+k*.24,W0+.8,z,.08,1.7,3.4,f'燈箱{(z//2)%4+1}')
    for z in(40,42,44): B(x+k*.65,W0,z,.8,1.9,1.3,'售票機')
    for z in range(12,176,12): cyl(x+k*.5,W0,z,.32,W1-W0,'白柱')
for z,n,t in((HZ0,3,1),(HZ1,1,-1)):                      # 南北端大門
    B(XC,W1,z,HX1-HX0+.4,W2-W1,.4,'白牆',rep(25,2.6,6,3));B(XC,W1-.75,z+t*.3,5,.78,.1,f'出口{n}')
    for x in(-3.4,20.2): B(x,W0,z,1.8,W1-W0,.4,'石材',rep(1.8,3,5,3))
    for i in range(7): x=-2.2+i*(21.2/6);cyl(x,W0,z,.34,W1-W0,'白柱')
    for i in range(6):
        if i%2==0: x=-2.2+(i+.5)*(21.2/6);B(x,W0,z,2.8,2.4,.06,'玻璃欄板',rep(2.8,2.4,1.4,2.4))
        B(-2.2+(i+.5)*(21.2/6),W0+2.4,z,2.9,.16,.14,'不銹鋼')
for z,t in((34.,1),(158.,-1)):                          # 閘門列與詢問處
    B(XC,W0,z,4.6,2.9,4.,'詢問處');B(XC,W0+2.9,z,5.,.3,4.4,'不銹鋼')
    for x0,x1 in((-3.6,5.6),(11.2,20.4)):
        n=int((x1-x0)/.98)
        for i in range(n+1):
            x=x0+(x1-x0)*i/n;B(x,W0,z,.26,1.05,1.7,'閘門')
            if i<n: [B(x+q,W0+.45,z,.24,.5,.05,'紅') for q in(.26,.72)]
    for x in(1,15.8): B(x,W0+3.1,z-t*1.6,3.6,.56,.14,'指標_月台');[B(x+q,W0+3.6,z-t*1.6,.05,2.4,.05,'不銹鋼') for q in(-1.3,1.3)]
NB=12;P=(HZ1-HZ0)/NB
for i in range(NB):                                     # 鋸齒採光屋頂
    a=HZ0+i*P;m=a+P/2;RY=W2+1.7
    for p,q in(((RY,a),(RY+2.7,m)),((RY,a+P),(RY+2.7,m))): slope(XC,p,q,HX1-HX0+.6,.12,'天窗',lambda L:rep(26,L,8,L))
    for x in(HX0,HX1): B(x,RY-.1,m,.1,2.75,P,'山牆')
    for z in(a,m): B(XC,W2,z,HX1-HX0,1.6,.1,'桁架',rep(25.4,1.6,6.4,1.6))
    for x in(0.,5.6,11.2,16.8): cyl(x,W2-.75,m,.26,.4,'黑膠');cyl(x,W2-.78,m,.22,.04,'燈條');B(x,W2-.35,m,.05,.5,.05,'黑膠')
for x in(HX0+.3,0,4.2,8.4,12.6,16.8,HX1-.3): B(x,W2,(HZ0+HZ1)/2,.1,1.6,HZ1-HZ0,'桁架',rep(HZ1-HZ0,1.6,6.4,1.6))
# ---- 地面
for x0,x1,a,b in((-34,HX0,-80,205),(HX1,50,-80,205),(HX0,HX1,-80,HZ0),(HX0,HX1,HZ1,205)): O.append('building %.2f %.2f %.2f 0 0 0 %.2f %.2f 1 沿線/市區地面.png %s'%((x0+x1)/2,FL-1.04,(a+b)/2,x1-x0,b-a,rep(x1-x0,b-a,16,16)))
O=[l.replace('沿線/室內___門.png','沿線/月台門.png') for l in O]
key=lambda l:(l.split()[0],l.split('沿線/')[1].split('.')[0] if '沿線/' in l else '')
O=sorted(O,key=lambda l:('市區地面' not in l,'暗色' in l and 0,key(l)))
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(['#民權西路站:地下一樓月台與地面層大廳(tools/scene_gen/mq.py 產生)','#相對座標:原點=第一個軌道指令起點']+O)+'\n');print('物件',len(O))
# ---- 換掉 scene.txt 內舊的車站段落
s=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in s else '\n'
if 'import '+OUT not in s:
    a=s.index('#月台'+NL,s.index('#民權西路站'+NL));b=s.index('#出站'+NL,a);old=s[a:b]
    keep=[l for l in old.split(NL) if l.startswith(('building 20 0 255','building 6.5 0 215'))];assert len(keep)==2
    s=s[:a]+'import '+OUT+NL+NL.join(keep)+NL+s[b:];open('scene.txt','w',encoding='utf-8',newline='').write(s)
