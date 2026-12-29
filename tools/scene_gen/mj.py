"""明治橋(1933 年的第二代,戰後改名中山橋,2002–2003 年拆除):產生 明治橋.txt(獨立場景)與 textures/沿線/明治橋_*.png。

全長 120 公尺、寬 17 公尺(車道 10、人行道各 3.5)、上承式開腹鋼筋混凝土拱橋、花崗石欄杆、兩側各一對燈塔:依維基百科「中山橋 (臺北市)」條目。
一大兩小三個拱、小柱、托座、燈塔與橋頭燈座的樣子和比例依老照片(只作參考,貼圖自己畫);各拱跨距、拱高、橋面高度是估計。
位置沿現在的中山橋(OSM);引道、橋頭的自行車道穿越孔與車輛是示意,配合場景現有的地面與河岸。
參數 --tex 只重畫貼圖。河岸在 kl.py,橋軸附近的蘆葦與路燈由 kl.py 的 MJ 讓開;ORG、中線改了兩邊要一起改。
"""
import math,os,sys;sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter
T='textures/沿線/';L='沿線/';rng=np.random.default_rng(1933)
def textures():
    def stone(n,m,base,s=5): return np.ones((n,m,3))*np.array(base,float)+rng.normal(0,s,(n,m,1))+(gaussian_filter(rng.normal(0,1,(n,m)),18,mode='wrap')*110)[...,None]
    def save(a,f): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+f)
    a=stone(256,256,(188,183,170))                                           # 花崗石:四皮、錯縫
    for k in range(4):
        a[k*64:k*64+3]-=38
        for x in((0,128) if k%2 else (64,192)): a[k*64:k*64+64,x:x+3]-=34
    save(a,'明治橋_石.png');save(stone(256,256,(178,174,162),4),'明治橋_混凝土.png')
    a=stone(128,128,(74,104,92),7);save(a,'明治橋_青銅.png')
    a=stone(256,512,(86,86,88),5);k=512/10                                    # 車道 10 公尺寬、9 公尺一節,中央雙黃線
    for x in(4.85,5.15): a[:,int((x-.05)*k):int((x+.05)*k)]=(214,176,60)
    for x in(2.5,7.5): a[:114,int((x-.05)*k):int((x+.05)*k)]=(222,222,214)
    for x in(.15,9.85): a[:,int((x-.05)*k):int((x+.05)*k)]=(222,222,214)
    save(a,'明治橋_路面.png')
    # 小拱:一格 2.3 公尺,上緣實心、下面是拱形開口
    a=stone(160,368,(178,174,162),4);yy,xx=np.mgrid[0:160,0:368];al=np.where(((xx-184)/144)**2+((160-yy)/118)**2<1,0,255);save(np.dstack([a,al]),'明治橋_小拱.png')
    # 欄杆:一格 2.3 公尺,石柱加欄杆小柱
    a=stone(120,368,(190,185,172),4);al=np.zeros((120,368));al[:,:44]=al[:,-1:]=255
    for x in range(62,350,38): al[:,x:x+20]=255
    for i in range(120): al[i,44:]=np.where(i<8 or i>111,255,al[i,44:])
    save(np.dstack([a,al]),'明治橋_欄杆.png')
    # 燈室:青銅窗格,透出燈光
    a=np.ones((128,128,3))*np.array((244,226,170.));a[:14]=a[-14:]=a[:,:14]=a[:,-14:]=(62,88,78)
    for v in(42,82): a[:,v:v+6]=(62,88,78)
    a[60:66]=(62,88,78);save(a,'明治橋_燈室.png')
if '--tex' in sys.argv or not os.path.exists(T+'明治橋_石.png'): textures()
if '--tex' in sys.argv: sys.exit()
ORG=np.array((-695.06,922.41));D=np.array((-.82978394,.55808477));N=np.array((D[1],-D[0]))      # 橋中心、往北岸的方向、橫向
Y=5.6;WATER=-2.05;HALF=60.                                                     # 橋面高度;半長
M,PW,SD_=23.,5.5,17.                                                          # 大拱半跨、河中橋墩厚、小拱跨距
ZT=M+PW/2;ZA=M+PW+SD_                                                         # 燈塔(橋墩中心)、橋台
STONE,CON,BR='明治橋_石.png','明治橋_混凝土.png','明治橋_青銅.png'
O=[];RY=math.degrees(math.atan2(*D))
def box(z,x,y,w,d,h,tex=CON,uv=None,ry=0.):
    """橋上座標:z 沿橋(北為正)、x 橫向、y 底面;w 橫向、d 沿橋"""
    p=D*z+N*x;uv=uv or '0 0 0 2 %.2f %.2f'%(4*max(w,d)/3,3*max(h,.4)/2.4);O.append('building %.3f %.3f %.3f 0 %.3f 0 %.3f %.3f %.3f %s %s'%(p[0],y,p[1],RY+ry,w,d,h,L+tex,uv))
def beam(P,Q,w,h,tex,uv,ext=0.,low=False):                                     # 頂面(low 時是底面)中線由 P 到 Q
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);rx=math.atan2(d[1],H);n=np.array([-d[0]/H*math.sin(rx),math.cos(rx),-d[2]/H*math.sin(rx)]);c=(P+Q)/2-n*(0 if low else h)
    O.append('building %.3f %.3f %.3f %.2f %.3f 0 %.3f %.3f %.3f %s %s'%(*c,math.degrees(rx),math.degrees(math.atan2(d[0],d[2])),w,np.linalg.norm(d)+ext,h,L+tex,uv))
def roof(z,x,y,w,d,w2,d2,h,tex): p=D*z+N*x;O.append('flexroof %.3f %.3f %.3f 0 %.3f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s'%(p[0],y,p[1],RY,w,d,w2,d2,h,L+tex))
def post(z,x,y,r,h,tex=BR): p=D*z+N*x;O.append('cylinder %.3f %.3f %.3f 0 0 0 %.2f %.2f %s 0 0 0 2 1 2'%(p[0],y,p[1],r,h,L+tex))
# ---- 拱
UND=Y-.72                                                                      # 橋面版底
def arch(c,half,spring,rise,t0,t1,n):
    f=lambda u:spring+rise*(1-u*u)+t0+(t1-t0)*u*u                              # 拱背;u 為 -1..1
    e=np.sin(np.linspace(-math.pi/2,math.pi/2,n+1)*.9)/math.sin(math.pi/2*.9)
    for a,b in zip(e,e[1:]):
        P=D*(c+a*half);Q=D*(c+b*half);t=t0+(t1-t0)*((a+b)/2)**2;g=lambda u:spring+rise*(1-u*u);beam((P[0],g(a),P[1]),(Q[0],g(b),Q[1]),14.,t,CON,'%.2f .2 0 2 6 1.2'%rng.random(),.12,True)
    m=int(2*half//2.3);s=2*half/m
    for i in range(m+1):                                                       # 小柱(橫隔牆)與柱間小拱
        z=-half+i*s
        if 0<i<m and UND-f(z/half)>.35: b=f(z/half)-.5;box(c+z,0,b,13.6,.5,UND-b)
        if i<m and UND-max(f(z/half),f((z+s)/half))>.0:
            for q in(-1,1): box(c+z+s/2,q*6.72,UND-1.,.36,s,1.,'明治橋_小拱.png','0 0 0 2 4 3')
arch(0,M,-1.65,5.55,.85,1.5,26)
for q in(-1,1): arch(q*(M+PW+SD_/2),SD_/2,-1.5,3.7,.6,1.,14)
# ---- 橋墩、橋台、橋面
for q in(-1,1):
    box(q*ZT,0,-7,16.4,PW,5.9);box(q*ZT,0,-1.1,15.6,PW-.5,UND+1.1);box(q*ZT,0,UND-.5,18.6,PW-.9,.5)                  # 河中橋墩
    for s in(-1,1): box(q*ZT,s*8.3,-1.1,2.2,3.5,UND+1.1,STONE)                 # 燈塔下的壁柱
    box(q*(ZA+1.75),0,-3,17.,3.5,UND+3,STONE);box(q*59.,0,-2,17.,2.,UND+2,STONE)   # 橋台、穿越孔另一側
    for s in(-1,1): box(q*(ZA+3.5),s*8.6,UND-1.2,.5,1.,1.2,STONE)
a='0 0 0 2 24 .3'
box(0,0,UND,14.,2*HALF,.6,CON,a)                                                # 主梁與橋面版
box(0,0,Y-.12,10.,2*HALF,.12,'明治橋_路面.png','0 0 0 2 4 %.2f'%(3*2*HALF/9))
for s in(-1,1):
    box(0,s*6.8,Y-.26,3.56,2*HALF,.42,'廣場磚.png','0 0 0 2 4 90');box(0,s*8.72,Y-.42,.36,2*HALF,.5,CON,a)            # 人行道與簷口
    box(0,s*7.8,Y-.42,1.64,2*HALF,.2,CON,a)
    for k in np.arange(-ZA+1.15,ZA,2.3):
        if abs(abs(k)-ZT)>2.2: box(k,s*7.75,UND-.35,1.7,.45,.65)                # 托座
# ---- 花崗石欄杆:在燈塔、燈座、橋頭燈座處斷開
def rail(a,b,s,q):
    """q(z) 把里程換成 (x,y,z);一格約 2.3 公尺"""
    P,Q=q(a,s*8.55),q(b,s*8.55);l=math.dist(P,Q);up=lambda R,h:(R[0],R[1]+h,R[2]);n=max(1,round(l/2.3))
    beam(up(P,1.1),up(Q,1.1),.42,.2,STONE,'0 0 0 2 %.1f .3'%(l/.75));beam(up(P,.9),up(Q,.9),.2,.68,'明治橋_欄杆.png','0 0 0 2 %d 3'%(4*n));beam(up(P,.24),up(Q,.24),.42,.24,STONE,'0 0 0 2 %.1f .3'%(l/.75))
flat=lambda z,x:(*(lambda p:(p[0],Y+.12,p[1]))(D*z+N*x),)
BK=[(-HALF,0),(-ZA-1.75,1.4),(-ZT,1.7),(-8.,.4),(8.,.4),(ZT,1.7),(ZA+1.75,1.4),(HALF,0)]
for s in(-1,1):
    for (a,g),(b,h) in zip(BK,BK[1:]): rail(a+g,b-h,s,flat)
    x=s*8.5
    for z in(-ZT,ZT):                                                          # 燈塔:石造塔身、青銅燈室
        box(z,x,Y-.1,2.9,3.4,1.75,STONE);box(z,x,Y+1.65,3.1,3.6,.2,CON);box(z,x,Y+1.85,2.2,2.5,.45,STONE)
        roof(z,x,Y+2.3,1.95,2.1,1.55,1.7,3.6,STONE);box(z,x,Y+5.9,1.75,1.9,.18,CON);box(z,x,Y+6.08,2.15,2.3,.16,CON)
        box(z,x,Y+6.24,1.25,1.25,.75,'明治橋_燈室.png','0 0 0 2 4 3');roof(z,x,Y+6.99,2.3,2.3,.35,.35,.62,BR);post(z,x,Y+7.6,.1,.45)
        for dz,dx in((1.05,0),(-1.05,0),(0,1.),(0,-1.)): box(z+dz,x+dx,Y+4.75,.3,.3,.5,'明治橋_燈室.png','0 0 0 2 4 3');box(z+dz,x+dx,Y+5.25,.42,.42,.1,BR)
    for z in(-8.,8.):                                                          # 橋中央的燈柱
        box(z,x,Y+.1,.75,.8,1.25,STONE);post(z,x,Y+1.35,.08,2.5);box(z,x,Y+3.85,.36,.36,.5,'明治橋_燈室.png','0 0 0 2 4 3');roof(z,x,Y+4.35,.6,.6,.1,.1,.25,BR)
    for z in(-ZA-1.75,ZA+1.75):                                                # 橋頭燈座
        box(z,x,Y-.1,2.5,2.8,1.6,STONE);box(z,x,Y+1.5,2.8,3.1,.2,CON);box(z,x,Y+1.7,1.5,1.6,.75,'明治橋_燈室.png','0 0 0 2 4 3');roof(z,x,Y+2.45,2.4,2.5,.7,.8,.5,BR)
# ---- 引道(兩側擋土牆中間填土)
class Line:
    def __init__(s,P):                                                         # Catmull-Rom 平滑
        P=np.asarray(P,float);R=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]]);o=[]
        for a,b,c,d in zip(R,R[1:],R[2:],R[3:]):
            for t in np.arange(0,1,.05): o.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
        s.P=np.array(o+[P[-1]]);s.S=np.r_[0,np.cumsum(np.hypot(*np.diff(s.P,axis=0).T))]
    def at(s,u,o=0.):
        g=lambda v:np.array([np.interp(v,s.S,s.P[:,k]) for k in(0,1)]);w=min(2,max(.2,u));a,b=g(max(0,u-w)),g(min(s.S[-1],u+w));t=(b-a)/np.hypot(*(b-a));return g(u)+np.array((t[1],-t[0]))*o
RAMP=[]
for q,P,ye in((-1,[(-618,862.5),(-605.8,840),(-598.5,805),(-590.5,765)],-.24),(1,[(-763.5,972),(-771.5,994),(-773,1022),(-770,1050)],.88)):
    A=Line(np.vstack([ORG+D*q*HALF,ORG+D*q*(HALF+8),P])-ORG);tot=A.S[-1];n=round(tot/6);U=np.linspace(0,tot,n+1)
    def y(u):                                                                  # 頭尾各 14 公尺的豎曲線
        v=14.;g=(Y-ye)/(tot-v);return Y-g*u*u/2/v if u<v else (ye+g*(tot-u)**2/2/v if u>tot-v else Y-g*(u-v/2))
    for i,(a,b) in enumerate(zip(U,U[1:])):
        l=b-a;e=.008*(i%2)
        def B(off,h,w,t,tex,uv,ext=.5): p,r=A.at(a,off),A.at(b,off);beam((p[0],y(a)+h+e,p[1]),(r[0],y(b)+h+e,r[1]),w,t,tex,uv,ext)
        B(0,0,10.,.12,'明治橋_路面.png','0 0 0 2 4 %.2f'%(3*l/9),.2);B(0,-.13,17.,max(1.2,y(a)+1.3),STONE,'0 0 0 2 8 3')
        for s in(-1,1): B(s*6.8,.16,3.56,.4,'廣場磚.png','0 0 0 2 4 4.5');B(s*8.72,.08,.36,.5,CON,'0 0 0 2 1.2 .3',.2)
        if y(b)>ye+.35:
            for s in(-1,1): rail(a,b,s,lambda u,o:(lambda p:(p[0],y(u)+.12,p[1]))(A.at(u,o)))
    RAMP.append((A,y,tot,q))
# ---- 車輛(示意):靠右,模型車頭在 -z
def car(p,h,back,yb):
    d=p-back;ry=math.degrees(math.atan2(*d))+180;tl=math.degrees(math.atan2(yb-h,np.hypot(*d)));c=('白','黑','灰','銀','紅','黃')[rng.choice(6,p=(.28,.2,.2,.2,.05,.07))]
    for dy,s,t in((.12,'1.78 4.4 1.66 4.24 .86',''),(.98,'1.6 2.8 1.24 1.6 .56','_車頂')): O.append('flexroof %.2f %.2f %.2f %.2f %.1f 0 %s 0 0 沿線/汽車_%s%s.png'%(p[0],h+dy,p[1],-tl,ry,s,c,t))
(As,ys_,ts,_),(An,yn,tn,_)=RAMP
def pos(z,o):                                                                  # 全線里程(橋中心為 0)→ 平面、高度;o 朝 N
    if z<-HALF: return As.at(-HALF-z,-o),ys_(-HALF-z)
    if z>HALF: return An.at(z-HALF,o),yn(z-HALF)
    return D*z+N*o,Y
for w in(-3.75,-1.25,1.25,3.75):
    z=-HALF-ts+8+rng.uniform(0,30);f=-1 if w>0 else 1                          # N 在往北方向的左側,那一側往南開
    while z<HALF+tn-8: p,h=pos(z,w);b,hb=pos(z-2*f,w);car(p,h,b,hb);z+=rng.uniform(22,70)
key=lambda l:(l.split()[0],next(w for w in l.split() if w.endswith('.png')))
open('明治橋.txt','w',encoding='utf-8',newline='').write('\n'.join(['#明治橋(獨立子場景,世界方位,原點在橋中心的河面上方),由 tools/scene_gen/mj.py 產生','#1933 年的第二代明治橋,已於 2002–2003 年拆除;位置沿現在的中山橋(© OpenStreetMap contributors,ODbL),各拱跨距與高度依老照片估計']+sorted(O,key=key))+'\n')
print('明治橋',len(O),'件;引道長',[round(r[2]) for r in RAMP],'坡度%',[round(100*(Y-e)/(r[2]-14),1) for r,e in zip(RAMP,(-.24,.88))])
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n'
Q=[l for l in raw.split(NL) if not l.startswith(('#明治橋','import 明治橋.txt'))];i=next(k for k,l in enumerate(Q) if l.startswith('import 承德橋.txt'))
Q[i+1:i+1]=['#明治橋(tools/scene_gen/mj.py;取代現在的中山橋,位置要和 ORG 相同)','import 明治橋.txt %g 0 %g 0'%tuple(ORG)];new=NL.join(Q)
if new!=raw: open('scene.txt','w',encoding='utf-8',newline='').write(new)
