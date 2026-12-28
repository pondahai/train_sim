"""圓山飯店:產生獨立子場景 圓山飯店.txt(主樓、門廊、平台、後棟)、圓山飯店牌樓.txt 與貼圖 textures/沿線/飯店_*.png。

原點都在建物中心的地面,+z 是正面(朝基隆河)。平面大小依 OSM 主樓輪廓(屋簷外緣約 110 公尺寬),高度依正面照片比例估算
(平台到屋脊約 61 公尺;常見的 87 公尺推測從山下算起)。要先跑 ys.py,平台高度與方位兩邊用同一組數字。
"""
import math,os,sys;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
T='textures/沿線/';S='沿線/飯店_';rng=np.random.default_rng(5)
COL=dict(紅=(176,34,30),白=(226,224,214),金=(226,164,52),石=(170,166,156),綠=(48,122,104),深紅=(110,26,24),暗=(52,34,32),草=(108,140,70),花=(196,72,120),鋪面=(178,174,166),灌=(70,100,48),葫蘆=(236,196,40))
K=list(COL)
def tex():
    im=Image.new('RGB',(256,256));d=ImageDraw.Draw(im)
    for i,c in enumerate(COL.values()): d.rectangle((i%4*64,i//4*64,i%4*64+63,i//4*64+63),fill=c)
    im.save(T+'飯店_色票.png')
    # 屋面:四面共用的瓦壟(十字展開圖每面取一格)
    x=np.arange(2048);r=.80+.30*np.abs(np.sin(np.pi*x/8));a=np.array((222,160,52.))*r[None,:,None]*np.ones((768,1,1));a[::12]*=.88;a+=rng.normal(0,4,(768,2048,1));Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+'飯店_屋面.png')
    # 斗栱簷底:每格一面、18 組
    g=Image.new('RGB',(2048,768),(150,28,28));d=ImageDraw.Draw(g)
    for k in range(3):
        y=k*256
        for i in range(72):
            c=i*2048/72+14
            for j,(w,q) in enumerate(((3,(40,96,84)),(6,(214,206,184)),(8,(48,122,104)),(10,(214,206,184)),(12,(52,84,130)))): d.rectangle((c-w,y+206-j*38,c+w,y+230-j*38),fill=q)
        d.rectangle((0,y,2047,y+16),fill=(206,150,50));d.rectangle((0,y+240,2047,y+255),fill=(48,122,104))
    g.save(T+'飯店_斗栱.png')
    # 立面一格:一間寬、一層高;上緣彩繪樑、暗色陽台、白欄杆
    g=Image.new('RGB',(256,128),(58,38,36));d=ImageDraw.Draw(g)
    d.rectangle((26,30,230,92),fill=(74,60,54));[d.rectangle((q,34,q+42,90),fill=(38,42,46)) for q in(34,84,132,182)]
    d.rectangle((0,0,255,15),fill=(168,32,28));[d.rectangle((q,3,q+15,12),fill=(56,130,110)) for q in range(6,256,28)];d.rectangle((0,15,255,19),fill=(214,196,150))
    d.rectangle((0,88,255,127),fill=(216,212,200));[d.rectangle((q,96,q+13,113),fill=(120,60,52)) for q in range(7,256,22)];d.rectangle((0,120,255,127),fill=(168,32,28))
    d.rectangle((0,0,7,127),fill=(168,32,28));d.rectangle((248,0,255,127),fill=(168,32,28));g.save(T+'飯店_立面.png')
    g=Image.new('RGB',(128,64),(222,220,210));d=ImageDraw.Draw(g);d.rectangle((14,18,113,30),fill=(120,112,104));d.rectangle((14,38,113,46),fill=(150,142,132));d.rectangle((0,0,9,63),fill=(238,236,228));g.save(T+'飯店_白欄杆.png')
    g=Image.new('RGB',(256,64),(44,112,100));d=ImageDraw.Draw(g)
    for q in range(0,256,64): d.rectangle((q+5,10,q+58,53),outline=(220,200,140),width=3);d.polygon([(q+32,16),(q+50,32),(q+32,48),(q+14,32)],fill=(60,96,150),outline=(224,206,150))
    d.rectangle((0,0,255,4),fill=(206,150,50));d.rectangle((0,59,255,63),fill=(170,40,36));g.save(T+'飯店_額枋.png')
    # 牌匾:正反面都看得到;其他面取邊框色
    def plate(fn,text,bg,fg,w,h):
        g=Image.new('RGB',(w,h),(206,150,50));d=ImageDraw.Draw(g);d.rectangle((10,10,w-11,h-11),fill=bg);f=ImageFont.truetype('C:/Windows/Fonts/kaiu.ttf',int(h*.62));q=d.textbbox((0,0),text,font=f);d.text(((w-q[2]-q[0])/2,(h-q[3]-q[1])/2),text,font=f,fill=fg);g.save(T+fn)
    plate('飯店_匾.png','圓山大飯店',(24,96,78),(240,206,90),512,128);plate('飯店_門廊匾.png','圓山大飯店',(150,28,26),(240,206,90),512,96)
tex()
if '--tex' in sys.argv: sys.exit()
def c_(n): i=K.index(n);return '%s色票.png %.3f %.3f 0 2 0.001 0.001'%(S,(i%4+.5)/4,1-(i//4+.5)/4)
class Out(list):
    def box(s,x,y,z,w,d,h,t,rx=0,ry=0,rz=0): s.append('building %.2f %.3f %.2f %.2f %.2f %.2f %.2f %.2f %.3f %s'%(x,y,z,rx,ry,rz,w,d,h,c_(t) if t in COL else S+t))
    def cyl(s,x,y,z,r,h,t): i=K.index(t);s.append('cylinder %.2f %.2f %.2f 0 0 0 %.2f %.2f %s色票.png %.3f %.3f 0 0 1000 1000'%(x,y,z,r,h,S,(i%4+.5)/4,1-(i//4+.5)/4))
    def roof(s,x,y,z,bw,bl,tw,tl,h,t='屋面',ry=0): s.append('flexroof %.2f %.2f %.2f 0 %.1f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s%s.png'%(x,y,z,ry,bw,bl,tw,tl,h,S,t))
    def ramp(s,x,y0,z0,y1,z1,w,h,t):
        L=math.hypot(z1-z0,y1-y0);a=math.atan2(y1-y0,z1-z0);s.box(x,(y0+y1)/2-h*math.cos(a),(z0+z1)/2+h*math.sin(a),w,L,h,t,math.degrees(a))
    def tip(s,x,y,z,w,l,up,L=7.):
        """四個翹角:從屋簷角往內斜接到屋面的脊"""
        for i in(-1,1):
            for j in(-1,1): s.box(x+i*(w/2-L*.33),y+up*.35,z+j*(l/2-L*.33),.55,L,.5,'金',math.degrees(math.atan2(up*.55,L)),math.degrees(math.atan2(i,j)))
    def save(s,fn,title):
        key=lambda l:(l.split()[0],next(w for w in l.split() if w.endswith('.png')))
        open(fn,'w',encoding='utf-8',newline='').write('\n'.join(['#%s(獨立子場景,原點在中心地面,+z 是正面),由 tools/scene_gen/fd.py 產生'%title,'#平面依 OSM(© OpenStreetMap contributors,ODbL),高度依照片比例估算']+sorted(s,key=key))+'\n');print(fn,len(s))
o=Out()
# 平台與石基座
o.box(0,-3,15,112,94,3.05,'鋪面');o.box(0,0,0,99,50.5,1.2,'石')
for z in(-32,): o.box(0,.05,z,112,.3,1.1,'白欄杆.png 0 0 0 2 180 3')
for x in(-56,56): o.box(x,.05,-8,.3,48,1.1,'白欄杆.png 0 0 0 2 80 3')
# 主樓:一樓內縮,以上每層陽台;正背面 14 間、側面 7 間
BW,BD,Y0,Y1,N=92.5,44.,6.4,37.,9
o.box(0,1.2,0,BW-5,BD-5,Y0-1.2,'暗')
o.box(0,Y0-.9,0,BW+.6,BD+.6,.9,'額枋.png 0 0 0 2 48 3')
o.box(0,Y0,0,BW,BD-.02,Y1-Y0,'立面.png 0 0 0 2 %d %d'%(4*14,3*N));o.box(0,Y0+.01,0,BW+.06,BD-.6,Y1-Y0-.02,'立面.png 0 0 0 2 %d %d'%(4*7,3*N))
for i in range(15):
    for z in(-1,1): o.cyl(-BW/2+i*BW/14,1.2,z*(BD/2+.35),.55,Y1-1.2,'紅')
for i in range(1,7):
    for x in(-1,1): o.cyl(x*(BW/2+.35),1.2,-BD/2+i*BD/7,.55,Y1-1.2,'紅')
# 下層簷:斗栱外挑、兩段屋面
o.roof(0,Y1,0,BW+1.2,BD+1.2,106,57.6,3.6,'斗栱');o.box(0,Y1+3.6,0,109.6,61.2,.55,'額枋.png 0 0 0 2 100 3')
o.roof(0,Y1+4.15,0,110,61.6,101,52.6,1.5);o.roof(0,Y1+5.65,0,101,52.6,91,42.6,2.3);o.tip(0,Y1+4.2,0,110,61.6,2.6,9)
o.box(0,Y1+7.6,0,93,44.6,.5,'白')
for z in(-22,22): o.box(0,Y1+8.1,z,92.6,.3,1.2,'白欄杆.png 0 0 0 2 180 3')
for x in(-46.2,46.2): o.box(x,Y1+8.1,0,.3,44,1.2,'白欄杆.png 0 0 0 2 88 3')
# 上層:紅牆、斗栱、歇山頂
o.box(0,Y1+7.9,0,86,37.5,3.4,'深紅');o.roof(0,Y1+9.6,0,86.4,38,98,49.6,2.7,'斗栱');o.box(0,Y1+12.3,0,101,52.6,.5,'額枋.png 0 0 0 2 92 3')
R=Y1+12.8;o.roof(0,R,0,101.4,53,93,43.6,1.4);o.roof(0,R+1.4,0,93,43.6,84,31,2.9);o.tip(0,R+.05,0,101.4,53,2.6,9)
o.roof(0,R+4.3,0,84,31,84,14,4.1);o.roof(0,R+8.4,0,84,14,84,1.2,2.6)
for x in(-42.1,42.1): o.append('flexroof %.2f %.2f 0 0 0 0 0.5 27 0.5 1 6.1 0 0 %s斗栱.png'%(x,R+4.7,S))
o.box(0,R+10.9,0,85,1.3,1.3,'金')
for x in(-42,42): o.box(x,R+11.4,0,1.6,1.5,2.2,'金')
# 門廊:兩層金瓦簷、紅柱、匾
for i in range(7):
    for z in(29.,47.): o.cyl(-21+i*7,.05,z,.5,7.4,'紅')
o.box(0,.05,38,44,20,.35,'石');o.box(0,6.3,37.6,44.4,20.6,1.2,'額枋.png 0 0 0 2 24 3')
o.roof(0,7.5,37,50,26.5,43,20,1.7);o.box(0,9.,36,42,19,1.9,'深紅');o.box(0,8.9,45.8,17,.3,1.9,'門廊匾.png 0 0.02 0 2 4 2.9');o.roof(0,10.7,36,47.5,24.5,41,14,1.7);o.roof(0,12.4,36,41,14,38,.8,2.);o.box(0,14.3,36,38.6,.8,.7,'金')
o.tip(0,7.5,37,50,26.5,1.2,4);o.tip(0,10.7,36,47.5,24.5,1.2,4)
# 前方兩條白石坡道(長約 80 公尺)、中央花圃
GR=lambda z:float(np.interp(z,[62,140,171],[0,-9.,-12.]))
for x in(-10,10):
    o.ramp(x,.55,60,GR(140)+.45,140,11.5,.8,'白')
    for q in(-6,6): o.ramp(x+q,1.55,60,GR(140)+1.45,140,.35,1.1,'白欄杆.png 0 0 0 2 160 3')
for i in range(7):
    z=68+i*10.5;y=GR(z);o.box(0,y-1.2,z,6.4,8.6,1.5,'草');o.box(0,y-1.,z,4.6,2.2,1.9,'花' if i%2==0 else '灌')
    for x in(-21,21): o.box(x,y-1.2,z,5.5,8.,1.8,'灌' if i%2 else '花')
# 後棟:紅牆金瓦,中間一棟、兩翼
for x,z,w,d,h,ry in((-14,-66,34,22,11,0),(26,-72,22,46,10,0),(-46,-70,18,34,8,0)):
    o.box(x,.05,z,w,d,h,'立面.png 0 0 0 2 %d 9'%(4*max(2,round(w/7))),0,ry);o.box(x,h,z,w+1.5,d+1.5,.5,'額枋.png 0 0 0 2 24 3')
    if w>d: o.roof(x,h+.5,z,w+5,d+5,w*.8,1,5.4)
    else: o.roof(x,h+.5,z,w+5,d+5,1,d*.8,5.4)
o.save('圓山飯店.txt','圓山飯店')
# 牌樓:四柱三間五樓
g=Out()
for x,h in((-13.2,7.),(-6.6,7.),(6.6,7.),(13.2,7.)): g.cyl(x,2.2,0,.62,h,'紅');g.box(x,-3,0,2.1,2.6,5.2,'石')
g.box(0,8.2,0,30.,1.5,2.2,'額枋.png 0 0 0 2 20 3')
for x,w,y,h,p in((0,9.4,10.4,5.6,8.2),(-9.9,7.2,10.4,3.4,4.6),(9.9,7.2,10.4,3.4,4.6)):
    g.box(x,y,0,w,1.3,h,'額枋.png 0 0 0 2 8 3')
    if x==0:
        for q in(-1,1): g.box(0,y+1.3,q*.75,p,.12,2.9,'匾.png 0 0 0 2 4 3')
    g.roof(x,y+h-.9,0,w+.4,1.7,w+2.2,3.6,1.,'斗栱');g.roof(x,y+h+.1,0,w+3.,4.6,w+.8,2.2,.8);g.roof(x,y+h+.9,0,w+.8,2.2,w,.4,1.1);g.box(x,y+h+1.9,0,w+.4,.5,.5,'金');g.tip(x,y+h+.1,0,w+3,4.6,.9,2.2)
for x in(-15.2,-5.4,5.4,15.2): g.box(x,10.2,0,2.4,1.2,1.4,'額枋.png 0 0 0 2 4 3');g.roof(x,11.6,0,4.2,3.8,3.,.4,1.4)
g.save('圓山飯店牌樓.txt','圓山飯店牌樓')
NEW=['#圓山飯店(tools/scene_gen/fd.py;位置、高度要和 ys.py 的 HC、PLAT 相同,角度是 360-HT)','import 圓山飯店.txt -824.5 24.2 1428 201.8','import 圓山飯店牌樓.txt -764.3 10.2 1255.5 201.8']
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';A='import 地形_劍潭山.txt 25.0657556 121.5181223';assert A in raw,'先跑 ys.py'
L=[l for l in raw.split(NL) if not l.startswith(('import 圓山飯店','#圓山飯店('))];i=L.index(A);L[i+1:i+1]=NEW;open('scene.txt','w',encoding='utf-8',newline='').write(NL.join(L))
