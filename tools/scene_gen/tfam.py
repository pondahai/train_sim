"""臺北市立美術館:產生獨立子場景 臺北市立美術館.txt 與 textures/沿線/北美館_*.png,並匯入 scene.txt。

原點在建物中央的廣場地面,+z 是正門(北,朝基隆河),+x 是西(中山北路)。
平面:箱體位置量自國土測繪中心正射影像(2024),已扣除屋頂的傾斜位移,並與 OSM 輪廓核對。
高度:由正面照片(Wikimedia Commons,只作參考)反推相機求得,誤差約半公尺;以正門平台為 0,屋頂 16.0,
上層箱體底 10.5,下層箱體 5.8 到 11.4。內院樓板、東側與南側附屬部分、玻璃廊底、樹、路燈、旗幟是示意。
yh.py 已略過這棟的 OSM 輪廓,改由這裡負責。參數 --tex 只重畫貼圖。
"""
import math,sys;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
T='textures/沿線/';S='沿線/北美館_';NAME='臺北市立美術館.txt'
ORG=(-655,685);TURN=13.8                       # 世界座標與匯入角度(= 360 - ry)
WX,EX,NZ,SZ=62,-85,75,-66                      # 場地範圍;東段(x<-40)北緣縮到 55,避開新生北路
F=0.9                                          # 正門平台高出廣場
COL=dict(白=(236,235,228),屋頂=(122,112,108),暗=(46,48,52),石=(186,180,166),黑=(34,35,38),綠籬=(74,106,48),草=(104,136,66),淺黃=(226,220,186),灰=(168,166,160),紅=(200,40,34),鋁=(150,152,150))
K=list(COL);rng=np.random.default_rng(1983)
def textures():
    im=Image.new('RGB',(256,256));d=ImageDraw.Draw(im)
    for i,c in enumerate(COL.values()): d.rectangle((i%4*64,i//4*64,i%4*64+63,i//4*64+63),fill=c)
    im.save(T+'北美館_色票.png')
    def windows(fn,w,h,n,glass,bar,rows=(),t=5):   # 深色玻璃與直框
        a=np.ones((h,w,3))*np.array(glass,float);a*=np.linspace(1.35,.8,h)[:,None,None];a+=rng.normal(0,2,(h,w,1));g=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(g)
        for i in range(n+1): x=i*(w-1)/n;d.rectangle((x-t/2,0,x+t/2,h),fill=bar)
        for y in (0,h-1,*[r*h for r in rows]): d.rectangle((0,y-t/2,w,y+t/2),fill=bar)
        g.save(T+fn)
    windows('北美館_箱窗.png',256,160,3,(44,52,74),(120,122,126))
    windows('北美館_大窗.png',512,192,7,(50,58,62),(176,176,170),(.55,))
    windows('北美館_正門.png',512,256,8,(40,48,48),(140,128,104),(.36,.7),6)
    # 玻璃廊:一格 2 公尺寬、1.9 公尺高,後面隱約有斜撐
    a=Image.new('RGB',(256,192),(104,150,142));d=ImageDraw.Draw(a)
    d.line((0,190,128,0),fill=(132,172,164),width=12);d.line((128,0,256,190),fill=(132,172,164),width=12)
    for i in range(5): d.line((i*64,0,i*64,191),fill=(58,92,88),width=4)
    for j in range(4): d.line((0,j*64,255,j*64),fill=(58,92,88),width=4)
    a.save(T+'北美館_玻璃廊.png')
    a=Image.new('RGBA',(256,64),(0,0,0,0));d=ImageDraw.Draw(a);d.rectangle((0,0,255,9),fill=(206,206,200,255));d.rectangle((0,56,255,63),fill=(206,206,200,255))
    for i in range(0,256,16): d.rectangle((i,0,i+4,63),fill=(206,206,200,255))
    a.save(T+'北美館_欄杆.png')
    g=Image.new('RGB',(1024,192),COL['白']);d=ImageDraw.Draw(g)
    for text,y,size,font in(('臺北市立美術館',4,118,'msjhbd.ttc'),('TAIPEI FINE ARTS MUSEUM',134,46,'arialbd.ttf')):
        f=ImageFont.truetype('C:/Windows/Fonts/'+font,size);q=d.textbbox((0,0),text,font=f);t=Image.new('L',(q[2]-q[0],q[3]-q[1]));ImageDraw.Draw(t).text((-q[0],-q[1]),text,font=f,fill=255);t=t.resize((960,t.height));g.paste((92,90,86),(32,y+4),t)
    g.save(T+'北美館_館名.png')
    g=Image.new('RGB',(128,256),(196,66,84));d=ImageDraw.Draw(g);d.rectangle((0,0,60,255),fill=(214,222,236));d.ellipse((8,70,52,150),fill=(70,96,170));[d.rectangle((86,30+i*26,102,46+i*26),fill=(246,232,226)) for i in range(7)];g.save(T+'北美館_旗.png')
    ground()
def ground():
    """場地畫成一張圖:石板廣場、草地、車道與停車格"""
    k=16;W,H=(WX-EX)*k,(NZ-SZ)*k;g=Image.new('RGB',(W,H),(128,136,130));d=ImageDraw.Draw(g)
    R=lambda x0,x1,z0,z1,c:d.rectangle(((WX-x0)*k,(NZ-z1)*k,(WX-x1)*k-1,(NZ-z0)*k-1),fill=c)
    for i in range(0,W,k):                                     # 一公尺石板,深淺不一
        for j in range(0,H,k): v=int(rng.integers(-11,12));d.rectangle((i,j,i+k-2,j+k-2),fill=(126+v,136+v,130+v))
    G=(96,126,62);A=(84,84,88)
    R(62,52,SZ,NZ,G);R(34,-1,-52,-36,G);R(62,-50,SZ,-61,G);R(-51,-65,-14,34,G)
    R(-65,-82,-58,55,A);R(-50,-82,-58,-37,A);R(-82,EX,SZ,55,G);R(-51,-65,-37,-34,A)
    for z in range(-10,32,3): R(-65,-69.5,z,z+.14,(226,226,220))
    for z in range(-34,50,6): R(-75.6,-75.8,z,z+3,(226,226,220))
    a=np.array(g).astype(float);a+=rng.normal(0,5,a.shape[:2])[...,None];g=Image.fromarray(np.clip(a,0,255).astype('uint8'))
    c=(WX+40)*k;g.crop((0,0,c,H)).resize((1632,2256)).save(T+'北美館_地面西.jpg',quality=88);g.crop((c,(NZ-55)*k,W,H)).resize((720,1936)).save(T+'北美館_地面東.jpg',quality=88)
O=[]
def c_(n): i=K.index(n);return '%s色票.png %.3f %.3f 0 2 0.001 0.001'%(S,(i%4+.5)/4,1-(i//4+.5)/4)
def pic(n,u=1,v=1): return '%s%s 0 0 0 2 %g %g'%(S,n,4*u,3*v)
def box(x0,x1,z0,z1,y0,y1,t,ry=0): O.append('building %.2f %.3f %.2f 0 %.1f 0 %.2f %.2f %.3f %s'%((x0+x1)/2,y0,(z0+z1)/2,ry,abs(x1-x0),abs(z1-z0),y1-y0,c_(t) if t in COL else t))
def slab(x0,x1,z0,z1,y,lift=0): box(min(x0,x1)+.45,max(x0,x1)-.45,min(z0,z1)+.45,max(z0,z1)-.45,y-.1,y+.05+lift,'屋頂')
def tube(ax,c0,c1,a0,a1,y0,y1,ends,lift=0):
    """箱形長條:ax 是長軸;ends 列出開口的一端(-1、1),開口內縮成窗框、玻璃與欄杆"""
    R=1.7;P=lambda p0,p1,q0,q1,b,t,t_:box(p0,p1,q0,q1,b,t,t_) if ax=='z' else box(q0,q1,p0,p1,b,t,t_)
    P(c0,c1,a0+(R if -1 in ends else 0),a1-(R if 1 in ends else 0),y0,y1,'白')
    for e in ends:
        tip=a1 if e>0 else a0;q=(tip-e*R,tip)
        P(c0,c1,*q,y0,y0+.6,'白');P(c0,c1,*q,y1-.75,y1,'白');P(c0,c0+.6,*q,y0+.6,y1-.75,'白');P(c1-.6,c1,*q,y0+.6,y1-.75,'白')
        P(c0+.6,c1-.6,tip-e*R,tip-e*(R-.06),y0+.6,y1-.75,pic('箱窗.png'))
        P(c0+.6,c1-.6,tip-e*.42,tip-e*.38,y0+.6,y0+1.65,pic('欄杆.png',2))
    s=(c0,c1,a0,a1) if ax=='z' else (a0,a1,c0,c1);slab(*s,y1,lift)
def build():
    U0,U1,L0,L1=F+10.5,F+16.,F+5.8,F+11.4
    # 主體底部與內院
    box(23.7,-44.2,15,-36.4,0,L0,'白');slab(23.7,-44.2,15,-36.4,L0)
    # 上層:三條南北向、兩條東西向,像井字一樣交疊
    for c0,c1,a0,a1,e,s in((15.6,23.8,-42,31,(-1,1),(-35,25)),(-14.7,-6.7,-37.5,15.2,(-1,),(-31,15)),(-44.3,-36.4,-45,31,(-1,1),(-35,25))):
        tube('z',c0,c1,a0,a1,U0,U1,e);box(c0,c1,*s,0,U0,'白')
    for c0,c1 in((.7,8.5),(-29.5,-22)): tube('x',c0,c1,-52,31.3,U0,U1,(-1,1),.03);box(-44.2,23.7,c0,c1,0,U0,'白')
    # 下層:錯開半格,往外伸出
    tube('x',15.5,23.5,15.7,28.2,L0,L1,(1,));tube('x',15.5,23.5,-48.5,-36.5,L0,L1,(-1,))
    tube('x',-15.6,-6.7,-48.5,35,L0,L1,(-1,1))
    tube('z',1,9,-39.8,.8,L0,L1,(-1,),.03);tube('z',-30,-21,-41.6,.8,L0,L1,(-1,),.03)
    for x0,x1 in((1,15.7),(-36.5,-21)): box(x0,x1,-36.4,-29.4,L0,L1,'白');slab(x0,x1,-36.4,-29.4,L1,.05)
    box(-21,1,-36.4,-35.9,L0,F+7.4,'白')
    # 正門大廳與懸挑
    H=F+16.1;box(9,-29.2,15,52.5,0,H,'白');slab(9,-29.2,15,52.5,H,.04)
    box(5,-24.7,52.4,56.3,F+9.3,F+15.8,'白');slab(5,-24.7,52.4,56.3,F+15.8)
    box(-1.6,-18.6,52.45,52.6,F,F+8.6,pic('正門.png'))
    for x0,x1 in((8.95,9.06),(-29.26,-29.15)): box(x0,x1,30.6,47.8,F+3.8,F+9.4,pic('大窗.png'))
    box(9,9.03,44.8,52.1,F+11.45,F+12.8,pic('館名.png'))
    # 屋頂設備、內院頂棚
    box(6.2,15.5,-21.5,-10.2,L0,F+17,'淺黃');box(-14.8,-22,-21.9,-5,L0,L1,'灰')
    for x,z,w,d in((-3,52,3.4,1.6),(19,-31,2.2,3),(-11,-33,3.5,2),(-41,26,3,3),(-8,-12,3,2.4),(-11,-17,2.4,3)): box(x-w/2,x+w/2,z-d/2,z+d/2,F+16,F+17.5,'灰')
    # 外牆落水管
    for x,s in((23.8,1),(-44.3,-1)):
        for z in(24.5,14.8,-3,-12,-18.5): box(x,x+s*.3,z-.15,z+.15,L1,U1-.5,'鋁');box(x,x+s*.5,z-.4,z+.4,U1-.9,U1+.1,'白')
    # 正門平台與台階
    for i in range(3): box(16+i*.45,-36-i*.45,52,66+i*.45,0,F-i*.3,'石')
    # 西側花台與綠籬
    box(9,14.6,24,50,0,2.1,'白');box(9.4,14.2,24.4,49.6,2,3.6,'綠籬');box(23.8,29.6,1,31,0,1.9,'白');box(24.2,29.2,1.4,30.6,1.8,2.7,'綠籬')
    for x,z,w,d in((19.5,63,2.2,9),(33,52,2.2,13),(46,36,2.4,11)): box(x-w/2,x+w/2,z-d/2,z+d/2,0,1.05,'黑')
    # 西南側玻璃廊:L 形,離地;北端是落地的入口
    c,s=math.cos(math.radians(4.9)),math.sin(math.radians(4.9))
    def leg(x,z,w,d,y0,y1,t,ry=-4.9): box(x-w/2,x+w/2,z-d/2,z+d/2,y0,y1,t,ry)
    g=lambda L:pic('玻璃廊.png',max(1,round(L/8)))
    leg(40.6,-32,8,58,2.7,8.3,g(58));leg(40.6,-32,8.1,58.1,2.4,2.7,'灰');leg(38.2,2,7.6,11,0,6.2,g(11));leg(28,-57.6,33,8,2.72,8.27,g(33));leg(28,-57.6,33.1,8.1,2.42,2.71,'灰')
    leg(20,-58.3,13,7,0,2.42,'白')
    for i in range(7): z=-8-i*8.5;x=40.6-(z+32)*s;[box(x+q-.15,x+q+.15,z-.15,z+.15,0,2.4,'鋁') for q in(-3,3)]
    # 南側平台、東側附屬建物與矮牆
    box(-1,-43.8,-49.5,-36.4,0,3.1,'暗');box(-.6,-44.2,-50,-36.4,3.1,4.2,'白');slab(-.6,-44.2,-50,-36.4,4.2);box(-.6,-44.2,-50.2,-49.6,0,1.1,'白')
    box(-52,-62,-35.8,-15,0,5.2,'灰');slab(-52,-62,-35.8,-15,5.2);box(-44.3,-52,-29,-22.5,0,U0,'白')
    for x0,x1,z0,z1 in((-51,-51.4,5,36),(-60,-60.4,5,36),(-51,-60.4,35.6,36),(-51,-60.4,17,17.4),(-51,-60.4,5,5.4)): box(x0,x1,z0,z1,0,1.3,'白')
    # 燈柱、旗幟、紅色雕塑
    for i,z in enumerate((45,37,29,21,12,2)):
        box(32.92,33.08,z-.08,z+.08,0,5.2,'黑');box(32.75,33.25,z-.25,z+.25,5.1,5.6,'白')
        box(32.97,33.03,z+.15,z+1.75,1.7,4.6,pic('旗.png'))
    for x,z,h,ry in((-37,63,3.2,20),(-39,61,2,-35),(-36,60,1.3,60)): box(x-.5,x+.5,z-1.5,z+1.5,0,h,'紅',ry)
    # 場地
    O.append('building %.2f -1.000 %.2f 0 0 0 %.2f %.2f 1.000 %s地面西.jpg 0 0 0 2 4 3'%((WX-40)/2,(NZ+SZ)/2,WX+40,NZ-SZ,S))
    O.append('building %.2f -1.000 %.2f 0 0 0 %.2f %.2f 1.000 %s地面東.jpg 0 0 0 2 4 3'%((EX-40)/2,(55+SZ)/2,-40-EX,55-SZ,S))
    # 樹:中山北路側兩排、西南草地、南緣、東北角(位置依航照的樹冠範圍,大小示意)
    P=[(59,z+rng.uniform(-1.5,1.5)) for z in range(-62,74,8)]+[(54,z+rng.uniform(-1.5,1.5)) for z in range(-58,60,9)]
    P+=[(28,-43),(21,-48),(14,-43),(9,-49),(3,-44),(26,-51),(16,-52)]+[(x,-63.5+rng.uniform(-1,1)) for x in range(6,-48,-7)]+[(x,z) for x,z in((-53,40),(-58,46),(-62,38),(-50,50),(-57,28))]+[(-83,z) for z in range(-60,52,9)]
    for x,z in P: O.append('tree %.1f -0.10 %.1f %.1f 沿線/%s.png'%(x,z,rng.uniform(7.5,10.5),'樹_闊葉' if rng.random()<.7 else '樹_平原淺'))
textures()
if '--tex' in sys.argv: sys.exit()
build()
O.sort(key=lambda l:(l.split()[0],next((w for w in l.split() if w.endswith(('.png','.jpg'))),'')))
open(NAME,'w',encoding='utf-8',newline='').write('\n'.join(['#臺北市立美術館(獨立子場景,原點在建物中央的廣場地面,+z 是正門),由 tools/scene_gen/tfam.py 產生','#平面依正射影像與 OSM(© OpenStreetMap contributors,ODbL),高度由照片反推,細部是示意']+O)+'\n')
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';A='import 房屋_圓山站.txt 25.0657556 121.5181223'
L=[l for l in raw.split(NL) if not l.startswith(('#臺北市立美術館(','import '+NAME))];i=L.index(A)
L[i+1:i+1]=['#臺北市立美術館(tools/scene_gen/tfam.py;位置與角度要和 ORG、TURN 相同)','import %s %g 0 %g %g'%(NAME,*ORG,TURN)];new=NL.join(L)
if new!=raw: open('scene.txt','w',encoding='utf-8',newline='').write(new)
print(NAME,len(O))
