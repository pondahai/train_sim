"""劍潭福正宮(劍潭山登山口旁的土地公廟):產生獨立子場景 福正宮.txt 與貼圖 textures/沿線/福正宮_*.png。

原點在拜亭中心的人行道面,+z 是正面(朝中山北路)。平面大小依 OSM 輪廓(正面約 13 公尺、深約 13 公尺),
高度依正面照片比例估算;後殿、供桌、擋土牆與彩繪內容是示意。廟埕整平與略過原本的房屋在 ys.py(TEMPLE)。
先跑 ys.py、fd.py,再跑本程式;參數 --tex 只重畫貼圖。
"""
import math,sys;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
T='textures/沿線/';S='沿線/福正宮_';rng=np.random.default_rng(23)
COL=dict(紅=(190,30,28),金=(236,182,34),石=(128,132,124),深紅=(116,24,24),暗=(44,32,30),綠=(86,146,104),白=(224,220,206),粉=(226,150,120),藍=(58,96,168),簷底=(150,26,24),淺石=(166,166,156),膚=(224,178,142))
K=list(COL)
font=lambda n:ImageFont.truetype('C:/Windows/Fonts/kaiu.ttf',n)
def text(d,cx,cy,t,n,fill):
    f=font(n);q=d.textbbox((0,0),t,font=f);d.text((cx-(q[0]+q[2])/2,cy-(q[1]+q[3])/2),t,font=f,fill=fill,stroke_width=max(1,n//40),stroke_fill=fill)
def cloud(d,cx,cy,r,c,e):
    """團花:一圈小圓加中心"""
    for k in range(8): a=k*math.pi/4;d.ellipse((cx+r*.6*math.cos(a)-r*.38,cy+r*.6*math.sin(a)-r*.38,cx+r*.6*math.cos(a)+r*.38,cy+r*.6*math.sin(a)+r*.38),fill=c,outline=e,width=2)
    d.ellipse((cx-r*.4,cy-r*.4,cx+r*.4,cy+r*.4),fill=e)
def dragon(d,x0,x1,y,amp,w,c,n=2.):
    """波浪狀的龍身、鱗背與龍頭"""
    P=[(x0+(x1-x0)*t,y+amp*math.sin(t*n*2*math.pi)) for t in np.linspace(0,1,70)]
    for i,(px,py) in enumerate(P):
        r=w*(.45+.55*min(1,i/25))
        if i%4==0: d.polygon([(px-r*.6,py-r*.7),(px,py-r*1.9),(px+r*.6,py-r*.7)],fill=(210,60,40))
        d.ellipse((px-r,py-r,px+r,py+r),fill=c)
    px,py=P[-1];d.ellipse((px-w*1.6,py-w*1.7,px+w*1.6,py+w*1.3),fill=c);d.ellipse((px-w*.2,py-w*.9,px+w*.5,py-w*.2),fill=(20,20,20));d.line((px,py-w*1.4,px-w*2,py-w*2.6),fill=(236,226,200),width=max(2,int(w*.4)))
def people(d,x0,x1,y,n):
    for x in np.linspace(x0,x1,n):
        c=[(90,120,170),(190,90,80),(90,150,120),(200,160,90)][rng.integers(4)];h=rng.uniform(.8,1.1)*34
        d.polygon([(x-9,y),(x+9,y),(x+4,y-h),(x-4,y-h)],fill=c);d.ellipse((x-5,y-h-10,x+5,y-h),fill=(228,186,152))
def tex():
    im=Image.new('RGB',(256,256));d=ImageDraw.Draw(im)
    for i,c in enumerate(COL.values()): d.rectangle((i%4*64,i//4*64,i%4*64+63,i//4*64+63),fill=c)
    im.save(T+'福正宮_色票.png')
    # 琉璃瓦:每面取一格,直向瓦壟
    x=np.arange(1024);a=np.array((240,180,30.))*(.72+.36*np.abs(np.sin(np.pi*x/8)))[None,:,None]*np.ones((384,1,1));a[::14]*=.8;a+=rng.normal(0,4,(384,1024,1));Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+'福正宮_屋面.png')
    # 正面匾額:上緣彩繪、紅底金字(由右至左)、兩側金龍
    g=Image.new('RGB',(1024,360),(150,34,28));d=ImageDraw.Draw(g)
    d.rectangle((0,0,1023,92),fill=(44,76,130))
    for q in range(40,1024,118): cloud(d,q,46,34,(206,150,70),(150,40,34))
    d.rectangle((340,18,684,74),fill=(120,30,28),outline=(230,190,90),width=5);dragon(d,370,640,48,9,7,(232,186,80))
    d.rectangle((0,92,1023,100),fill=(214,164,70));d.rectangle((0,344,1023,359),fill=(214,164,70));d.rectangle((0,0,1023,6),fill=(214,164,70))
    for q in(0,1012): d.rectangle((q,0,q+11,359),fill=(214,164,70))
    for q,s in((512-215,'宮'),(512,'正'),(512+215,'福')): text(d,q,238,s,122,(244,210,120))
    for q,s in((512-105,'潭'),(512+105,'劍')): text(d,q,132,s,46,(240,232,210))
    for q in(90,934):
        P=[(q+26*math.sin(t*2.4*math.pi),130+t*185) for t in np.linspace(0,1,60)]
        for px,py in P: d.ellipse((px-9,py-9,px+9,py+9),fill=(226,184,84))
        d.ellipse((P[0][0]-20,P[0][1]-14,P[0][0]+20,P[0][1]+16),fill=(236,196,96))
    g.save(T+'福正宮_匾.png')
    # 匾下與兩側的彩繪樑
    g=Image.new('RGB',(1024,150),(70,130,130));d=ImageDraw.Draw(g)
    for q in(80,944): cloud(d,q,75,54,(60,70,170),(232,210,150))
    d.rounded_rectangle((170,10,854,140),40,fill=(214,110,130));d.rounded_rectangle((192,20,832,130),30,fill=(214,222,226))
    d.polygon([(200,96),(330,60),(420,92),(560,54),(700,90),(824,66),(824,126),(200,126)],fill=(176,196,190));people(d,230,800,118,26)
    d.rectangle((0,0,1023,7),fill=(222,176,80));d.rectangle((0,142,1023,149),fill=(222,176,80));g.save(T+'福正宮_中樑.png')
    g=Image.new('RGB',(512,150),(58,92,140));d=ImageDraw.Draw(g)
    for a,b,c in((6,100,(150,196,196)),(108,160,(226,214,190)),(352,404,(226,214,190)),(412,506,(196,206,150))): d.rectangle((a,12,b,138),fill=c,outline=(222,176,80),width=4)
    for q in(53,459): cloud(d,q,70,28,(214,92,110),(240,220,150));d.rectangle((q-14,98,q+14,128),fill=(60,90,160))
    people(d,134,134,130,1);people(d,378,378,130,1)
    d.rounded_rectangle((172,14,340,136),34,fill=(206,96,84));d.rounded_rectangle((186,24,326,126),26,fill=(222,224,214));people(d,215,300,118,4)
    d.rectangle((0,0,511,7),fill=(222,176,80));d.rectangle((0,142,511,149),fill=(222,176,80));g.save(T+'福正宮_側樑.png')
    # 柱上對聯(示意字樣只取照片中可辨的兩句)
    for k,s in enumerate(('正神裕豐歲澤被萬方','正氣保安')):
        g=Image.new('RGB',(64,512),(196,28,26));d=ImageDraw.Draw(g);d.rectangle((0,0,63,40),fill=(70,120,150));d.rectangle((0,470,63,511),fill=(70,120,150));d.rectangle((0,40,63,46),fill=(232,186,70));d.rectangle((0,464,63,470),fill=(232,186,70))
        for i,c in enumerate(s): text(d,32,46+(i+.5)*418/len(s),c,42,(248,206,80))
        g.save(T+'福正宮_聯%d.png'%(k+1))
    # 屋脊剪黏雙龍(去背);上下留透明邊
    g=Image.new('RGBA',(512,160),(0,0,0,0));d=ImageDraw.Draw(g)
    for q in range(20,500,34): d.ellipse((q-18,112,q+22,152),fill=[(60,110,190,255),(230,226,214,255),(70,150,110,255)][q//34%3])
    dragon(d,50,440,92,22,15,(236,176,60,255));g.save(T+'福正宮_剪黏.png')
    g=Image.new('RGB',(64,64),(86,146,104));d=ImageDraw.Draw(g);[d.line((q,0,q,63),fill=(190,206,160),width=2) for q in range(0,64,6)];g.save(T+'福正宮_綠頂.png')
    # 燈籠、石碑字、供桌、內牆
    g=Image.new('RGB',(256,128),(206,44,30));d=ImageDraw.Draw(g)
    for q in range(0,256,16): d.line((q,0,q,127),fill=(176,30,24),width=2)
    d.rectangle((0,0,255,12),fill=(30,24,22));d.rectangle((0,115,255,127),fill=(226,176,60));g.save(T+'福正宮_燈籠.png')
    a=np.ones((256,128,3))*np.array((134,138,126.))+rng.normal(0,14,(256,128,1));g=Image.fromarray(np.clip(a,0,255).astype('uint8'));g.save(T+'福正宮_石.png');d=ImageDraw.Draw(g)
    for i,c in enumerate('福正宮'): text(d,64,50+i*76,c,66,(196,32,28))
    g.save(T+'福正宮_石碑.png')
    g=Image.new('RGB',(256,96),(130,26,22));d=ImageDraw.Draw(g);d.rectangle((0,0,255,14),fill=(70,34,26));d.rectangle((14,24,241,84),fill=(170,40,30),outline=(224,176,70),width=4);dragon(d,40,206,56,10,7,(230,184,76));g.save(T+'福正宮_供桌.png')
    g=Image.new('RGB',(512,256),(70,26,24));d=ImageDraw.Draw(g)
    d.rectangle((150,30,362,240),fill=(40,22,20),outline=(220,170,64),width=8)
    for q in range(3): d.ellipse((196+q*48,120,220+q*48,146),fill=(226,180,140));d.polygon([(188+q*48,206),(228+q*48,206),(218+q*48,144),(198+q*48,144)],fill=[(190,60,40),(220,170,50),(60,100,160)][q])
    d.rectangle((160,206,352,232),fill=(190,140,50));text(d,256,68,'福德正神',44,(238,196,90))
    for q in(60,452): d.rectangle((q-26,30,q+26,240),fill=(150,34,28),outline=(220,170,64),width=4)
    g.save(T+'福正宮_神龕.png')
tex()
if '--tex' in sys.argv: sys.exit()
def c_(n): i=K.index(n);return '%s色票.png %.3f %.3f 0 2 0.001 0.001'%(S,(i%4+.5)/4,1-(i//4+.5)/4)
ONE=' 0 0 0 2 4 3'                                         # 每面剛好一張
O=[]
def box(x,y,z,w,d,h,t,rx=0,ry=0): O.append('building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.3f %s'%(x,y,z,rx,ry,w,d,h,c_(t) if t in COL else t if t.startswith('沿線/') else S+t))
def cyl(x,y,z,r,h,t): i=K.index(t);O.append('cylinder %.2f %.2f %.2f 0 0 0 %.2f %.2f %s色票.png %.3f %.3f 0 0 1000 1000'%(x,y,z,r,h,S,(i%4+.5)/4,1-(i//4+.5)/4))
def roof(x,y,z,bw,bl,tw,tl,h,t='屋面',ox=0,oz=0): O.append('flexroof %.2f %.2f %.2f 0 0 0 %.2f %.2f %.2f %.2f %.2f %.2f %.2f %s%s.png'%(x,y,z,bw,bl,tw,tl,h,ox,oz,S,t))
def eave(x,y,z,w,l): box(x,y-.16,z,w,l,.17,'簷底')          # 紅色簷底
def tip(x,y,z,sx,sz,L=.9):
    """翹角:沿屋角 45 度往外翹起"""
    box(x-sx*L*.22,y+.12,z-sz*L*.22,.16,L,.16,'金',24,math.degrees(math.atan2(sx,sz)))
def horn(x,y,z): box(x,y,z,.2,.3,.42,'金');box(x,y+.38,z,.14,.44,.2,'金')
F=.12;H1=2.75;H2=3.5                                       # 地坪、柱頂、簷口
# 地坪與後方擋土牆
box(4,-.5,-2.6,28,15.4,.55,'沿線/廣場磚.png 0 0 0 2 28 15');box(0,-.3,-.6,12.6,10.4,.3+F,'淺石')

for a,b in((-10,-3.1),(4.,18)): box((a+b)/2,-.5,-7.7,b-a,.4,1.9,'沿線/混凝土長面.jpg 0 0 0 2 %.2f 0.7'%((b-a)/1.5));box((a+b)/2,1.4,-7.7,b-a,.55,.12,'淺石')
# 拜亭:前排四柱、兩側各兩柱
for x,z in((-4.95,3.85),(-2.75,3.85),(2.75,3.85),(4.95,3.85),(-4.95,.2),(4.95,.2),(-4.95,-3.6),(4.95,-3.6)):
    box(x,F,z,.62,.62,.28,'石');cyl(x,F+.28,z,.2,H1-F-.6,'紅');roof(x,H1-.34,z,.42,.42,.66,.66,.34,'綠頂')
for x,k in((-4.95,1),(4.95,1),(-2.75,2),(2.75,2)): box(x,F+.36,4.06,.27,.03,1.85,'聯%d.png'%k+ONE)
# 樑與天花
box(0,H1,3.95,5.6,.34,.8,'中樑.png'+ONE)
for s in(-1,1):
    box(s*4.05,H1,3.93,2.5,.3,.8,'側樑.png'+ONE)
    for z in(1.9,-1.9): box(s*5.15,H1,z,.3,3.8,.8,'側樑.png'+ONE)
box(0,H1+.55,-.1,10.2,7.8,.22,'深紅')
# 兩側屋面(內側垂直,靠正面中央的匾牆)與中段屋面
for s in(-1,1):
    eave(s*4.72,H2+.05,-.05,3.94,9.6);roof(s*4.72,H2,-.05,3.94,9.6,2.5,7.0,.88,ox=-s*.72)
    tip(s*6.69,H2,4.75,s,1);tip(s*6.69,H2,-4.85,s,-1);horn(s*5.4,H2+.8,3.3)
    box(s*4.05,H2+.86,3.35,2.6,.05,.8,'剪黏.png'+ONE)
eave(0,H2+.05,-.6,5.5,8.5);roof(0,H2,-.6,5.5,8.5,5.5,6.5,.88)
# 匾牆與上層屋頂
box(0,H1+.8,3.95,5.5,.5,1.95,'匾.png'+ONE)
eave(0,5.5,3.95,7.1,2.3);roof(0,5.48,3.95,7.3,2.5,5.6,.3,.86);box(0,6.3,3.95,5.6,.24,.14,'金')
for s in(-1,1): horn(s*2.8,6.3,3.95);tip(s*3.65,5.48,5.2,s,1);tip(s*3.65,5.48,2.7,s,-1)
for x,h,a,b in((-.62,.62,'粉','綠'),(0,.74,'紅','金'),(.62,.6,'藍','紅')):              # 福祿壽三仙
    cyl(x,6.42,3.95,.19,h,a);cyl(x,6.42+h*.35,3.95,.21,.12,b);O.append('sphere %.2f %.2f 3.95 0 0 0 0.13 %s色票.png %.3f %.3f 0 0 1000 1000'%(x,6.42+h+.08,S,(K.index('膚')%4+.5)/4,1-(K.index('膚')//4+.5)/4))
# 後殿:實牆、神龕、屋頂
box(.45,0,-6.6,7.,4.6,4.1,'深紅');box(.45,F,-4.27,6.4,.06,2.6,'神龕.png'+ONE)
eave(.45,4.15,-6.6,8.,5.6);roof(.45,4.1,-6.6,8.2,5.8,6.8,.4,1.5);box(.45,5.55,-6.6,6.9,.3,.25,'金')
for s in(-1,1): horn(.45+s*3.4,5.7,-6.6);tip(.45+s*4.1,4.1,-3.7,s,1)
# 陳設:供桌、香爐、燈籠、石獅、刻字巨石
box(0,F,-2.4,2.6,.9,.95,'供桌.png'+ONE);box(-3.6,F,-.6,.8,2.4,.95,'供桌.png'+ONE)
cyl(1.5,F,3.1,.18,.5,'石');cyl(1.5,F+.45,3.1,.42,.5,'石');box(1.5,F+.95,3.1,.2,.2,.3,'金')
for x in(-1.75,0,1.75): O.append('sphere %.2f 2.36 4.05 0 0 0 0.3 %s燈籠.png'%(x,S));cyl(x,1.9,4.05,.03,.2,'金')
for z in(1.6,-.6):
    for x in(-3.6,-1.8,0,1.8,3.6): O.append('sphere %.2f 2.5 %.2f 0 0 0 0.19 %s燈籠.png'%(x,z,S))
for s in(-1,1):
    x=s*2.62;z=4.95;box(x,0,z,.78,.95,.14,'石');box(x,.14,z,.62,.8,.5,'石.png'+ONE);roof(x,.64,z-.12,.5,.72,.4,.4,.5,'石')
    # 石獅:捲毛(一圈小球)、頭、口鼻、前腳
    for q,y,w,r in[(x+.25*math.cos(a),1.32+.25*math.sin(a),z-.02,.15) for a in np.arange(0,6.2,.785)]+[(x,1.32,z+.05,.27)]: O.append('sphere %.2f %.2f %.2f 0 0 0 %.2f %s石.png'%(q,y,w,r,S))
    box(x,1.14,z+.3,.3,.24,.2,'石');box(x,1.2,z+.33,.24,.2,.04,'暗')
    for q in(-.17,.17): box(x+q,.64,z+.26,.15,.18,.5,'石')
    box(x,1.02,z+.36,.34,.06,.12,'紅')
roof(6.9,.3,4.3,1.7,.95,.75,.4,2.75,'石');box(6.87,.95,4.66,.72,.05,1.75,'石碑.png'+ONE,-5.7)
for k in range(9): a=k*2*math.pi/9;O.append('sphere %.2f %.2f %.2f 0 0 0 %.2f %s石.png'%(6.9+1.05*math.cos(a),.18,4.3+.75*math.sin(a),rng.uniform(.26,.38),S))
key=lambda l:(l.split()[0],next(w for w in l.split() if w.endswith(('.png','.jpg'))))
open('福正宮.txt','w',encoding='utf-8',newline='').write('\n'.join(['#劍潭福正宮(獨立子場景,原點在拜亭中心的人行道面,+z 是正面),由 tools/scene_gen/fz.py 產生','#平面依 OSM(© OpenStreetMap contributors,ODbL),高度依照片比例估算,後殿與陳設是示意']+sorted(O,key=key))+'\n');print('福正宮.txt',len(O))
NEW=['#劍潭福正宮(tools/scene_gen/fz.py;廟埕整平在 ys.py 的 TEMPLE)','import 福正宮.txt -642.7 0.95 1621 270']
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n'
L=[l for l in raw.split(NL) if not l.startswith(('import 福正宮','#劍潭福正宮('))];i=next(i for i,l in enumerate(L) if l.startswith('import 圓山飯店牌樓.txt'));L[i+1:i+1]=NEW;open('scene.txt','w',encoding='utf-8',newline='').write(NL.join(L))
