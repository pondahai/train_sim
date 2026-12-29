"""臺北表演藝術中心與周邊街區。

輸出:
  臺北表演藝術中心.txt      獨立場景,原點在中央方塊中心的地面;+z 朝北(藍盒子),-z 朝劍潭路(大劇院),-x 朝捷運(球劇場)
  表演藝術中心周邊.txt      世界座標:地面、廣場、公園、百齡高中、大樓、一般房屋、候車亭、樹
  textures/沿線/北藝_*      貼圖(含兩張手繪地面圖)
平面取自 pac.json(OSM)。高度由一張已知角點的空照角度照片反推相機後量得:方塊 53.7、機房塔 62.8、大劇院外端 18–35、球心 34、球半徑約 18 公尺,
誤差約 1–2 公尺;柱位、屋頂花園、樹、候車亭是示意,沒標樓層的房屋依類型與面積估計。參數 --tex 只重畫貼圖。
"""
import json,math,os,sys,zlib;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from park import Out                                           # 載入時會切到專案根目錄
from osm_buildings import latlon_to_en,min_area_rect,polygon_area
from retex import *
s_=open(SP+'/gen_line.py',encoding='utf-8').read();i=s_.index('def emit(');exec(s_[i:s_.index('for b_ in sorted(B')])
d_=open(SP+'/depot.py',encoding='utf-8').read();i=d_.index('def rects(');exec(d_[i:d_.index("O.append('#地面(道碴)')")])
f_=open(SP+'/fill.py',encoding='utf-8').read();i=f_.index('def cor(');exec(f_[i:f_.index('OB=[]')])
T='textures/沿線/';P_='沿線/北藝_';rng=np.random.default_rng(31)
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
E=json.load(open(SP+'/pac.json',encoding='utf-8'));WAY={e['id']:(e['t'],np.array([W(*q) for q in e['g']])) for e in E['ways']};ZEBRA=[W(*q) for q in E['zebra']]
C0=np.array((-617.1,2148.9));RY=9.2;r_=math.radians(RY);U=np.array((math.cos(r_),-math.sin(r_)));V=np.array((math.sin(r_),math.cos(r_)))   # 主體中心、方位、兩軸
loc=lambda P:np.c_[(np.atleast_2d(P)-C0)@U,(np.atleast_2d(P)-C0)@V]
LV=[53.7,48.8,43.8,38.9,33.9,29.,23.9,18.9,14.,10.2,6.6,3.4]     # 各層水平板
CW,CD,TOP=55.7,59.2,53.7
COL=dict(板=(222,224,222),深灰=(74,82,92),柱灰=(88,98,112),暗=(30,34,38),機房=(38,46,60),淺灰=(176,178,176),混凝土=(140,134,124),鋼=(196,200,202),黃=(214,176,40),藍=(38,84,150),紅=(168,44,38),土=(94,84,66),白=(236,236,232),綠=(86,116,56),玻璃=(150,172,178),褐=(120,84,62))
K=list(COL)
def cc(n): i=K.index(n);return (i%4+.5)/4,1-(i//4+.5)/4
# ---------------------------------------------------------------- 貼圖
def noise(h,w,s=0):
    n=rng.normal(0,1,(h,w))
    if s: k=np.hypot(*np.meshgrid(np.fft.fftfreq(w),np.fft.fftfreq(h)));n=np.fft.ifft2(np.fft.fft2(n)*np.exp(-2*(np.pi*k*s)**2)).real
    return (n/n.std())[...,None]
def save(a,n,**k): (a if isinstance(a,Image.Image) else Image.fromarray(np.clip(a,0,255).astype('uint8'))).save(T+'北藝_'+n,**k)
def glass():
    """波浪玻璃立面:整面 60 x 50.3 公尺,含樓層明暗、頂部兩層的斜撐、低樓層燈光"""
    N=1024;px=N/60;py=N/(TOP-3.4)
    for name,seed in(('玻璃_南北',0),('玻璃_東西',1)):
        x=np.arange(N);rib=.62+.62*np.abs(np.sin(np.pi*x/(1.15*px)))**1.6;a=np.array((50,62,76.))*np.ones((N,N,3))
        for i,(t,b) in enumerate(zip(LV,LV[1:])):
            y0,y1=int((TOP-t)*py),int((TOP-b)*py);f=(1.28,1.35,1.05,1.0,.95,.95,.86,.82,.8,.86,.8)[i];a[y0:y1]*=f
            q=0
            while q<N:                                          # 窗簾與房間:一格一格深淺不同
                w=int(rng.integers(3,10)*px);a[y0:y1,q:q+w]*=rng.uniform(.8,1.22);q+=w
        im=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(im)
        y0,y1=int((TOP-LV[0])*py),int((TOP-LV[2])*py)
        for k in range(4): m=N/4;d.line((k*m,y1 if k%2 else y0,(k+1)*m,y0 if k%2 else y1),fill=(34,40,50),width=int(1.1*px))
        for k in range(5): d.rectangle((k*N/4-.5*px,0,k*N/4+.5*px,N),fill=(36,42,52))
        a=np.asarray(im,float)*rib[None,:,None]
        for i in(8,9,10):                                        # 大廳燈光
            y=int((TOP-LV[i]+1.)*py)
            for _ in range(16): q=int(rng.integers(0,N-26));a[y:y+4,q:q+22]=(236,190,120)
        save(a+noise(N,N)*2,name+'.png')
def globe():
    """球面:銀灰鋁板,九個大圓的接縫(交點有八條、六條放射線)與同心細縫"""
    H,Wd=1024,2048;la=(np.arange(H)+.5)/H*np.pi-np.pi/2;lo=(np.arange(Wd)+.5)/Wd*2*np.pi;la,lo=np.meshgrid(-la,lo,indexing='ij')
    p=np.stack((np.cos(la)*np.cos(lo),np.sin(la),np.cos(la)*np.sin(lo)),-1)
    def rot(ax,t): c,s=math.cos(t),math.sin(t);i,j=[k for k in range(3) if k!=ax];m=np.eye(3);m[i,i]=m[j,j]=c;m[i,j]=-s;m[j,i]=s;return m
    p=p@rot(1,.5)@rot(0,.42)@rot(2,.25)
    a=np.array((176,179,180.))+noise(H,Wd,50)*5+noise(H,Wd,6)*3+noise(H,Wd)*2
    A=np.sort(np.abs(p),-1)[...,::-1];ang=np.arccos(np.clip(A[...,0],0,1));tri=(np.argmax(np.abs(p),-1)*7+(p>0)@np.array((1,2,4)))%5
    a*=(1+(tri-2)*.016)[...,None]                               # 各片板面反光略有不同
    k=ang/np.radians(3.4);k=np.abs(k-np.round(k))*3.4;a[k<.16]*=1.12
    d=np.minimum(np.abs(p).min(-1),np.min([np.abs(p[...,i]+s*p[...,j])/math.sqrt(2) for i,j in((0,1),(0,2),(1,2)) for s in(-1,1)],0));a[d<.0034]=(70,72,74);save(a,'球.png')
def panel(w,h,seam,base=(196,198,196),tri=()):
    a=np.array(base,float)+noise(h,w,22)*3+noise(h,w)*2;x=0
    while x<w: q=int(seam);a[:,x:x+q]*=rng.uniform(.965,1.03);a[:,x:x+2]*=.8;x+=q
    im=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(im);[d.line(t,fill=(120,122,122),width=3) for t in tri];return im
def cross(cells,name,s=512):
    """斜頂的十字展開圖:top 外端、z+、z-、x+、x-"""
    g=Image.new('RGB',(s*4,s*3),(190,192,190))
    for c,(cx,cy) in dict(top=(1,2),zp=(1,1),zn=(3,1),xp=(2,1),xn=(0,1)).items(): g.paste(cells[c].resize((s,s)),(cx*s,cy*s))
    save(g,name)
def ground(name,x0,z0,size,N):
    """手繪地面:街道、廣場條紋、公園、操場。圖的左下角是 (x0,z0),x 往右遞增"""
    S=N/size;yy,xx=np.mgrid[0:N,0:N];X=x0+(xx+.5)/S;Z=z0+size-(yy+.5)/S;px=lambda P:[((x-x0)*S,(z0+size-z)*S) for x,z in np.atleast_2d(P)]
    M=Image.new('L',(N,N),0);d=ImageDraw.Draw(M)               # 0 市區 1 人行道 2 柏油 3 廣場 4 草 5 園路 6 跑道 7 球場綠 8 球場藍 9 標線 10 校地 11 黃線
    poly=lambda P,v:d.polygon(px(P),fill=v)
    poly(SCHOOL,10)
    poly(PARKP,4);poly(PLAZA,3)
    ROAD=[(t,P) for t,P in WAY.values() if t.get('highway') in WD and t.get('layer','0')=='0' and not t.get('tunnel')]
    def line(P,w,v): q=px(P);d.line(q,fill=v,width=max(1,round(w*S)),joint='curve');[d.ellipse((a-w*S/2,b-w*S/2,a+w*S/2,b+w*S/2),fill=v) for a,b in q if w>2]
    wid=lambda t:max(WD[t['highway']],3.3*int(t.get('lanes','0') or 0)+.6)
    for t,P in ROAD: line(P,wid(t)+(5 if WD[t['highway']]>6 else 2.4),1)
    poly(PARKP,4)
    for t,P in WAY.values():                                    # 公園小徑
        if t.get('highway') in('footway','path','pedestrian') and inpoly(PARKP,*P.mean(0)): line(P,3.2,5)
    for c,r in BEDS: q=px([c])[0];r*=S;d.ellipse((q[0]-r,q[1]-r,q[0]+r,q[1]+r),fill=5);r*=.72;d.ellipse((q[0]-r,q[1]-r,q[0]+r,q[1]+r),fill=4)
    tr=WAY[502658272][1];c=tr.mean(0);poly(c+(tr-c)*1.12,6);poly(c+(tr-c)*.78,7)
    for i,v in((643256693,7),(643256694,7),(643256695,8),(643256696,8)): P=WAY[i][1];poly(P,v);d.line(px(P),fill=9,width=max(1,round(.12*S)))
    q=[(c+(tr-c)*.78)[k] for k in(0,2,13,15) if k<len(tr)]
    for k in(.84,.9,.96,1.02,1.08): d.line(px(c+(tr-c)*k),fill=9,width=1)
    for t,P in ROAD: line(P,wid(t),2)
    for t,P in ROAD:                                            # 車道線
        n=int(t.get('lanes','0') or 0)
        if WD[t['highway']]<8: continue
        n=n or 2;w=wid(t);D=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]
        def at(s,o):
            j=min(np.searchsorted(D,s,'right')-1,len(P)-2);v=(P[j+1]-P[j])/max(D[j+1]-D[j],1e-6);return P[j]+v*(s-D[j])+np.array((-v[1],v[0]))*o
        for k in range(1,n):
            for s in np.arange(2,D[-1]-5,10.): d.line(px([at(s,-w/2+w*k/n),at(s+4,-w/2+w*k/n)]),fill=9,width=max(1,round(.16*S)))
    for z in ZEBRA:                                             # 斑馬線:依最近的道路方向
        b=None
        for t,P in ROAD:
            for p,q in zip(P,P[1:]):
                v=q-p;L=np.hypot(*v)
                if L<.5: continue
                u=np.clip((z-p)@v/L/L,0,1);e=np.hypot(*(z-p-v*u))
                if b is None or e<b[0]: b=(e,v/L,wid(t),p+v*u)
        if b[0]<3:
            v,w,p=b[1:];n=np.array((-v[1],v[0]))
            for o in np.arange(-w/2+.5,w/2-.2,1.): d.polygon(px([p+n*o-v*1.6,p+n*(o+.5)-v*1.6,p+n*(o+.5)+v*1.6,p+n*o+v*1.6]),fill=9)
    if 1:                                                       # 地下停車場的圓環車道
        for r,v in((13,2),(12.6,11),(12.2,2),(7.4,11),(7.,1),(5.5,4)): q=px([RING])[0];d.ellipse((q[0]-r*S,q[1]-r*S,q[0]+r*S,q[1]+r*S),fill=v)
    m=np.asarray(M);n1,n2,n3=noise(N,N),noise(N,N,3),noise(N,N,40)
    pal=np.array([(112,108,104),(168,164,156),(70,71,74),(0,0,0),(98,132,62),(196,190,176),(52,110,190),(62,128,92),(54,104,176),(222,222,216),(150,148,142),(206,170,48)],float)
    amp=np.array([5,4,3,3,8,4,3,3,3,3,4,3.])[m][...,None];a=pal[m]+(n1*.5+n2*.5+n3*.6)*amp
    # 廣場:方塊東、南側的條紋南北向,繞過東北角轉成東西向
    lx=(X-C0[0])*U[0]+(Z-C0[1])*U[1];lz=(X-C0[0])*V[0]+(Z-C0[1])*V[1];f=np.where(lz<18,4-lx,np.where(lx<4,np.hypot(lx-4,lz-18),lz-18));s=np.floor(f/1.65)%2==0
    k=m==3;a[k&s]=(np.array((214,212,206.))+n1*4+n3*4)[k&s];a[k&~s]=(np.array((92,92,94.))+n1*4+n3*4)[k&~s]
    sq=(np.abs((X/.9)%1-.5)>.46)|(np.abs((Z/.9)%1-.5)>.46);a[(m==1)&sq]*=.9
    save(a[:,::-1],name,quality=88)
def textures():
    glass();globe()
    g=Image.new('RGB',(256,256));d=ImageDraw.Draw(g)
    for i,c in enumerate(COL.values()): d.rectangle((i%4*64,i//4*64,i%4*64+63,i//4*64+63),fill=c)
    save(g,'色票.png')
    # 大劇院:外端有藍色長窗;側面的板縫沿外伸方向排列
    F=panel(1024,512,34);d=ImageDraw.Draw(F);d.line((0,352,1023,352),fill=(150,152,152),width=2);d.rectangle((164,354,890,458),fill=(28,76,128));[d.rectangle((x,360,x+34,452),fill=(52,92,112) if x%3 else (36,66,92)) for x in range(230,880,44)];d.rectangle((164,354,890,362),fill=(16,44,84))
    sd=panel(512,512,30).rotate(90);d=ImageDraw.Draw(sd);d.line((300,0,340,511),fill=(150,152,152),width=2);under=panel(512,512,64,(96,98,100));roof=panel(512,512,64,(206,205,198))
    cross(dict(top=F,zp=under,zn=roof,xp=sd,xn=sd),'大劇院.png');cross(dict(top=F.crop((0,0,1024,60)),zp=roof,zn=roof,xp=sd,xn=sd),'大劇院上.png')
    save(panel(1024,512,38,tri=((0,280,400,0),(400,0,720,200),(720,200,1023,60),(0,280,400,511),(400,511,720,200),(0,280,720,200),(720,200,1023,240))),'藍盒子.png')
    # 屋頂花園:草、白色圓台、淡粉色水池
    a=np.array((104,130,58.))+noise(512,512,16)*22+noise(512,512,3)*10+noise(512,512)*8;im=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(im)
    for x,y,r in((330,70,56),(90,130,44),(170,410,38),(430,360,50),(440,170,30),(60,280,34)): d.ellipse((x-r*1.3,y-r,x+r*1.3,y+r),fill=(214,214,206));d.ellipse((x-r*.5,y-r*.4,x+r*.5,y+r*.4),fill=(190,192,186))
    d.line((330,70,170,410),fill=(214,214,206),width=9);d.line((90,130,330,200),fill=(214,214,206),width=9);d.rectangle((190,180,370,290),fill=(196,166,164),outline=(226,226,220),width=6);d.rectangle((0,0,511,511),outline=(150,152,150),width=12);save(im,'屋頂花園.png')
    a=np.array((40,48,62.))+noise(128,256,8)*2;a[:,::8]*=.7;a[:,1::8]*=1.25;save(a,'機房.png')
    a=np.array((46,60,74.))*np.ones((64,512,3));x=np.arange(512);al=np.where(np.arange(64)[:,None]>8+6*np.sin(x*2*np.pi/32),190,0);a*=(.8+.5*np.abs(np.sin(np.pi*x/32)))[None,:,None];a=np.dstack((np.clip(a*1.9,0,255),al));Image.fromarray(a.astype('uint8'),'RGBA').save(T+'北藝_頂緣.png')
    a=np.array((140,134,124.))+noise(256,256,12)*7+noise(256,256)*5;im=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(im);d.line([(0,240),(60,200),(120,220),(190,150),(255,170)],fill=(96,92,86),width=9);d.line([(0,120),(70,80),(140,100),(200,30),(255,50)],fill=(96,92,86),width=9);cross({k:im for k in('top','zp','zn','xp','xn')},'樓梯塔.png',256)
    g=Image.new('RGB',(256,256),(212,210,204));d=ImageDraw.Draw(g);[d.polygon([(x,0),(x+44,0),(x-40,255),(x-84,255)],fill=(88,90,94)) for x in range(20,400,88)]
    cross(dict(top=g,zp=g,zn=Image.new('RGB',(8,8),(52,60,66)),xp=Image.new('RGB',(8,8),(52,60,66)),xn=Image.new('RGB',(8,8),(52,60,66))),'條紋看台.png',128)
    # 弧形玻璃大樓:一層一格
    a=np.array((112,140,158.))*np.ones((1024,1024,3))+noise(1024,1024,30)*9;a[:,::12]=(206,214,216)
    for y in range(0,1000,41): a[y:y+7]=(214,220,220);a[y+7:y+10]*=.6
    save(a,'弧形玻璃.png')
    a=np.array((40,46,56.))*np.ones((128,256,3))+noise(128,256,10)*4;a[:,::32]*=1.6;a[:10]=(112,118,126);save(a,'深色帷幕.png')
    # 圓山1號院:深色牆面、之字形白框陽台;整面 12 層
    g=Image.new('RGB',(512,1024),(58,62,66));d=ImageDraw.Draw(g)
    for k in range(12):
        y=k*85;d.rectangle((0,y+16,511,y+70),fill=(34,42,50));[d.rectangle((x,y+18,x+4,y+70),fill=(84,88,92)) for x in range(0,512,52)];x=40 if k%2 else 190;d.rectangle((x,y+8,x+270,y+78),outline=(214,212,206),width=9);d.rectangle((0,y,511,y+7),fill=(96,100,102))
    save(g,'一號院.png')
    # 學校:米白走廊立面一格(8 公尺、一層);禮堂粉紅牆
    g=Image.new('RGB',(256,128),(224,220,206));d=ImageDraw.Draw(g);d.rectangle((0,20,255,82),fill=(92,98,98));[d.rectangle((x,20,x+9,82),fill=(224,220,206)) for x in range(0,256,64)];[d.rectangle((x+16,34,x+52,82),fill=(58,72,82)) for x in range(0,256,64)];d.rectangle((0,82,255,88),fill=(176,170,156));save(g,'校舍.png')
    a=np.array((222,188,184.))+noise(512,512,20)*3+noise(512,512)*2;im=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(im);[d.line((0,y,511,y),fill=(204,168,164),width=2) for y in range(0,512,32)];d.rectangle((90,90,430,440),fill=(230,200,196),outline=(198,160,156),width=4)
    for x in range(180,340,20):
        for y in range(230,330,22): d.rectangle((x,y,x+14,y+16),fill=(248,244,238))
    d.rectangle((110,70,410,96),fill=(90,96,100));d.rectangle((110,400,410,440),fill=(90,90,92));save(im,'禮堂.png')
    a=np.array((44,62,104.))+noise(256,256,10)*4;a[::32]=(150,158,170);a[:,::64]=(150,158,170);save(a,'太陽能板.png')
    ground('地面_廣場.jpg',*G1,2048);ground('地面_街區.jpg',*G2,2048)
def inpoly(P,x,z):
    c=False
    for (a,b),(e,f) in zip(P,np.roll(P,-1,0)):
        if (b>z)!=(f>z) and x<a+(z-b)/(f-b)*(e-a): c=not c
    return c
WD=dict(primary=8,secondary=13,tertiary=9.5,residential=6.5,unclassified=6.5,service=4.5,living_street=5)
G1=(-780.,2060.,280.);G2=(-770.,1880.,720.);RING=(-577.,2096.)
SCHOOL=np.array([(-512,2225),(-560,2238),(-590,2236),(-645,2262),(-640,2300),(-634,2338),(-574,2446),(-492,2400),(-520,2330)])
PARKP=np.array([(-548,2208),(-560,2234),(-590,2232),(-648,2258),(-688,2244),(-688,2212),(-672,2200),(-625,2222)])
PLAZA=np.array([(-552,2062),(-664,2064),(-668,2110),(-690,2190),(-688,2212),(-672,2200),(-625,2222),(-548,2208),(-545,2160)])
BEDS=[((-655,2243),6),((-668,2215),5),((-632,2237),5),((-610,2226),6),((-590,2219),5)]
if __name__!='__main__': sys.exit('請直接執行')
textures()
if '--tex' in sys.argv: sys.exit()
# ---------------------------------------------------------------- 主體
class O_(Out):
    def box(s,x,y,z,w,d,h,t,rx=0,ry=0,rz=0): s.append('building %.2f %.3f %.2f %.2f %.2f %.2f %.3f %.3f %.3f %s'%(x,y,z,rx,ry,rz,w,d,h,('%s色票.png %.3f %.3f 0 2 0.001 0.001'%((P_,)+cc(t))) if t in COL else t))
    def cyl(s,x,y,z,r,h,t,rx=0,ry=0): s.append('cylinder %.2f %.2f %.2f %.2f %.2f 0 %.2f %.2f %s'%(x,y,z,rx,ry,r,h,('%s色票.png %.3f %.3f 0 0 1000 1000'%((P_,)+cc(t))) if t in COL else t))
    def rod(s,p,q,r,t): v=np.subtract(q,p);L=np.linalg.norm(v);s.cyl(*p,r,L,t,math.degrees(math.acos(v[1]/L)),math.degrees(math.atan2(v[0],v[2]))+180)
    def loft(s,x0,x1,z0,z1,a,b,t,c=None):
        """由 z0 端(x0..x1、高 a)往 -z 伸到 z1 端(c 或同寬、高 b)的斜箱"""
        u,v=c or(x0,x1);s.append('flexroof %.2f %.2f %.2f 90 0 0 %.2f %.2f %.2f %.2f %.2f %.2f %.2f %s'%((x0+x1)/2,(a[0]+a[1])/2,z0,x1-x0,a[1]-a[0],v-u,b[1]-b[0],z0-z1,(x0+x1-u-v)/2,(a[0]+a[1]-b[0]-b[1])/2,t))
    def write(s,fn,head):
        ks=('terrain','building','flexroof','cylinder','sphere','tree');key=lambda l:(ks.index(l.split()[0]),next((w for w in l.split() if w.endswith(('.png','.jpg'))),''))
        L=sorted((l for l in s if l and l[0]!='#'),key=key);open(fn,'w',encoding='utf-8',newline='\n').write('\n'.join(['#%s,由 tools/scene_gen/pac.py 產生'%h if i==0 else '#'+h for i,h in enumerate(head)]+L)+'\n');print(fn,len(L))
full=lambda n,u=4,v=3:'%s%s 0 0 0 2 %.2f %.2f'%(P_,n,u,v)
o=O_();H=TOP-3.4
o.box(0,3.4,0,CW,CD-.04,H,full('玻璃_南北.png'));o.box(0,3.41,0,CW+.04,CD-.8,H-.02,full('玻璃_東西.png'))
for y in LV: o.box(0,y-.18,0,CW+1.7,CD+1.7,.36,'板')
o.box(0,TOP+.18,0,CW-.4,CD-.4,.12,full('屋頂花園.png'))
for z in(-CD/2,CD/2): o.box(0,TOP+.1,z,CW,.08,1.5,full('頂緣.png',4*CW/18.4))
for x in(-CW/2,CW/2): o.box(x,TOP+.1,0,.08,CD,1.5,full('頂緣.png',4*CD/18.4))
o.box(-20.5,TOP+.2,-23.5,11,9,.2,'板');o.box(-20.5,TOP+.22,-23.5,8.4,6.4,.22,'暗')   # 東南角天井
# 底層:內縮的玻璃大廳、柱與斜撐
o.box(2,-.4,0,CW-15,CD-13,3.7,full('深色帷幕.png',28,3))
for x in(-25,-8,9,25):
    for z in(-27,27): o.box(x,-.4,z,1.5,1.5,3.7,'柱灰')
for z in(-13.5,0,13.5):
    for x in(-25.5,25.5): o.box(x,-.4,z,1.5,1.5,3.7,'柱灰')
for x,z,s in((-25,-27,1),(-8,27,-1),(9,27,1),(-25,27,1)): o.beam((x+s*.4,-.3,z),(x+s*5,3.3,z),1.,.9,'%s色票.png %.3f %.3f 0 2 0.001 0.001'%((P_,)+cc('柱灰')))
# 西側機房塔兩座,中間較低
for i,h in((829910649,62.6),(829910648,63.2)):
    q=loc(WAY[i][1][:4]);c=q.mean(0);w,d=q.max(0)-q.min(0);o.box(c[0],-.4,c[1],w,d,h+.4,full('機房.png',4*w/6,3));o.box(c[0],h-.05,c[1],w-1.6,d-1.6,.12,'暗')
    for k in(-4,4): o.cyl(c[0]+k,h,c[1],2.6,.7,'淺灰')
o.box(37,-.4,-4,18,18.5,56.4,full('機房.png',12,3));o.box(33,TOP,6,7,9,4.6,full('機房.png',5,3))
# 大劇院:下半往外端上斜,上半平頂、東側內縮
TW=CD/2;Z1=-65.3
o.loft(-15.6,27.9,-TW,Z1,(5.2,23.3),(18.1,34.7),P_+'大劇院.png');o.loft(-9.,27.85,-TW,Z1+.06,(20.,34.8),(31.,34.8),P_+'大劇院上.png',(-15.5,27.85))
def under(z): return 5.2+(z+TW)/(Z1+TW)*12.9
for p,q in(((17.1,-.4,-61.5),(11.5,-58.)),((5.5,-.4,-54.),(11.,-58.)),((25,-.4,-58),(25,-58)),((25,-.4,-45),(25,-47)),((-7.3,-.4,-45.),(-7.,-46.)),((8,-.4,-42),(8,-44)),((25,-.4,-35),(25,-36))): o.beam(p,(q[0],under(q[1])+.4,q[1]),1.5,1.3,'%s色票.png %.3f %.3f 0 2 0.001 0.001'%((P_,)+cc('柱灰')))
o.append('flexroof -8.50 -0.40 -59.50 0 0 0 5.60 6.40 8.40 6.40 17.20 -1.60 0.60 %s樓梯塔.png'%P_)
# 藍盒子:懸空,下方方柱
b=loc(WAY[829910651][1]);x0,x1=b[:,0].min(),b[:,0].max();z1=b[:,1].max();c=((x0+x1)/2,(TW+z1)/2);o.box(c[0],9.7,c[1],x1-x0,z1-TW,20.8,full('藍盒子.png'));o.box(c[0],30.5,c[1],x1-x0-2,z1-TW-2,.12,full('屋頂花園.png',2,1.5));o.box(c[0],9.66,c[1],x1-x0-.2,z1-TW-.2,.05,'深灰')
for x in(x0+3,c[0]-3,c[0]+5,x1-3):
    for z in(z1-3.5,z1-16): o.box(x,-.4,z,1.6,1.6,10.2,'深灰')
# 球劇場與斜柱
o.append('sphere -33.50 34.00 0.50 0 0 0 17.90 %s球.png'%P_)
for s in(-1,1): o.rod((-47.2,-.4,.5+s*8.2),(-39.8,18.6,.5+s*3.2),.95,'柱灰')
o.box(-31,13.8,6,9,5,3.6,'鋼',0,18,14)
o.write('臺北表演藝術中心.txt',['臺北表演藝術中心(獨立子場景,原點在中央方塊中心的地面;+z 朝北,-x 朝捷運劍潭站)','平面依 OSM(© OpenStreetMap contributors,ODbL),高度由照片反推,柱位與屋頂花園是示意'])
# ---------------------------------------------------------------- 周邊
import scene_cli as cli
NEW='表演藝術中心周邊.txt';OLD='沿線_劍潭至北投_校正.txt';IMP=['#表演藝術中心(tools/scene_gen/pac.py;位置要和 C0、RY 相同,角度是 360-RY)','import 臺北表演藝術中心.txt %.1f 0 %.1f %.1f'%(*C0,360-RY),'import %s 25.0657556 121.5181223'%NEW]
open(NEW,'w').close();sc,_=cli.parse('scene.txt')
TK=np.array([g.get_position_orientation(t)[0] for r in cli.split_routes(sc)[:2] for _,g in r for t in np.arange(0,min(g.length,2000),3.)])[:,[0,2]];TK=TK[(TK[:,1]>1850)&(TK[:,1]<2750)]
dist=lambda x,z:np.hypot(TK[:,0]-x,TK[:,1]-z).min()
def side(x,z): j=np.abs(TK[:,1]-z)<4;return x-TK[j,0].max() if j.any() else 99    # 在軌道西側多遠(公尺)
raw=open(OLD,encoding='utf-8',newline='').read();nl='\r\n' if '\r\n' in raw else '\n';keep=[];gone=0
# 與手繪地面重疊的舊市區地面(中心 x、z,寬,深):由本程式裁掉被蓋住的部分後重鋪,免得兩層相距太近而閃爍
SLAB=[(-700,1850,200,100),(-550,1850,100,100),(-600,1950,200,100),(-450,1950,100,100),(-700,2050,200,100),(-500,2050,200,100),(-700,2150,200,100),(-550,2150,100,100),
      (-700,2250,200,100),(-550,2250,100,100),(-800,2350,200,100),(-600,2350,200,100),(-800,2450,200,100),(-650,2450,100,100)]
AREA=lambda x,z:x>-600 and 1890<z<2600 or x>-800 and 2150<z<2480
for l in raw.split(nl):                                        # 移除位置不準的舊房屋與被地面圖蓋住的方塊
    t=l.split()
    if len(t)>9 and t[0]=='building':
        x,z=float(t[1]),float(t[3])
        if '市區地面' in l:
            if (x,z) in [q[:2] for q in SLAB]: gone+=1;continue
        elif AREA(x,z) and side(x,z)>4: gone+=1;continue
    elif len(t)>4 and t[0] in('tree','cylinder') and AREA(float(t[1]),float(t[3])) and side(float(t[1]),float(t[3]))>4: gone+=1;continue
    keep.append(l)
if gone: open(OLD,'w',encoding='utf-8',newline='').write(nl.join(keep));open(NEW,'w').close();sc,_=cli.parse('scene.txt')
print('移除舊物件',gone)
OB=[]
for l,b in sc.buildings:
    x,y,z,ry,w,d,h=[float(b[i]) for i in(1,2,3,5,7,8,9)]
    if -900<x<-150 and 1950<z<2700 and y+h>1.2 and h>1 and '近軌' not in str(l): OB.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,ry)))
over=lambda A,x,z,R:any(math.hypot(q[0]-x,q[1]-z)<q[2]+R and sat(A,q[3]) for q in OB)
o=O_()
COV=np.zeros((1600,1600),bool)                                # 手繪地面鋪到的範圍,每格 0.625 公尺,左下角 (-1000,1700)
def tiles(g,tex,y,low,ok,big):
    """把手繪地面圖切成方塊鋪上:整塊都能鋪就用大塊,邊緣逐次對半切;方塊頂面的 u 往 -x、v 往 +z 遞增"""
    x0,z0,size=g;C=.625
    def put(x,z,t):
        k=max(2,round(t/5)+1);n=[ok(a,b) for a in np.linspace(x,x+t,k) for b in np.linspace(z,z+t,k)]
        if all(n): i,j,m=round((x+1000)/C),round((z-1700)/C),round(t/C);COV[i:i+m,j:j+m]=1;us=4*t/size;o.append('building %g %.3f %g 0 0 0 %g %g 0.60 %s%s %.6f %.6f 0 2 %.6f %.6f'%(x+t/2,y-.6,z+t/2,t,t,P_,tex,(x0+size-x-t)/size-us/4,(z-z0)/size,us,t/size/.33))
        elif any(n) and t>low: [put(x+a,z+b,t/2) for a in(0,t/2) for b in(0,t/2)]
    for a in np.arange(0,size,big):
        for b in np.arange(0,size,big): put(x0+a,z0+b,big)
near=lambda x,z:side(x,z)>(15 if z<2165 else 10)   # 站前鋪面在上面蓋住接縫
in1=lambda x,z:G1[0]<=x<=G1[0]+G1[2] and G1[1]<=z<=G1[1]+G1[2]
tiles(G1,'地面_廣場.jpg',-.33,2.5,near,40.)
tiles(G2,'地面_街區.jpg',-.345,5.,lambda x,z:x<=-130 and near(x,z) and (x>=-600 or z>=2340) and (z<=2500 or x>=-620) and not(G1[0]<x<G1[0]+G1[2] and G1[1]<z<G1[1]+G1[2]),90.)
def rest(x,z,t):
    i,j,m=round((x+1000)/.625),round((z-1700)/.625),round(t/.625);c=COV[i:i+m,j:j+m]
    if c.all(): return
    if c.any() and t>7: [rest(x+a,z+b,t/2) for a in(0,t/2) for b in(0,t/2)];return
    a,b=100/6,100/5.94;o.append('building %g %.2f %g 0 0 0 %g %g 0.80 沿線/市區地面.png %.5f %.5f 0 2 %.5f %.5f'%(x+t/2,-1.35 if c.any() and dist(x+t/2,z+t/2)>25 else -1.2,z+t/2,t,t,(-(x+t)/a-t/a)%1,z/b%1,4*t/a,t/b/.33))
for x,z,w,d in SLAB:
    for k in range(w//100): rest(x-w/2+100*k,z-d/2,100.)
def flex(x,y,z,ry,w,l,tw,tl,h,t): o.append('flexroof %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s'%(x,y,z,ry,w,l,tw,tl,h,t))
# 百齡高中:三排校舍、兩側連接棟,紅瓦斜簷加太陽能板;禮堂
A=np.array((-621.,2339.));du=np.array((.907,-.421));dn=np.array((.421,.907));SR=math.degrees(math.atan2(-du[1],du[0]))
def bar(a,b,c,e,h,roof=True):
    m=A+du*(a+b)/2+dn*(c+e)/2;w,l=b-a,e-c;n=round(h/3.5);o.box(m[0],-.4,m[1],w,l,h+.4,full('校舍.png',4*max(1,round(max(w,l)/8)),3*n),0,SR)
    if roof: flex(m[0],h,m[1],SR,w+1.6,l+1.6,max(w-5,1),max(l-7,1),2.2,'沿線/紅瓦屋頂.png');o.box(m[0],h+2.2,m[1],max(w-8,2),max(l-6.6,2),.25,full('太陽能板.png',4*max(1,round(w/8)),3),0,SR)
    else: o.box(m[0],h,m[1],w+.3,l+.3,.8,'沿線/屋頂.png 0 0 0 2 4 3',0,SR)
bar(0,78,0,15,17.5);bar(0,82,46,61,17.5);bar(3,66,91,106,17.5);bar(0,11,15.2,45.8,17.5,0);bar(0,11,61.2,90.8,14,0);bar(66,80,15.2,45.8,14,0);bar(70,82,61.2,88,14,0)
q=np.array([(-534,2267),(-567,2283),(-545,2331),(-512,2317.)]);m=q.mean(0);hr=SR;o.box(m[0],-.4,m[1],36.5,50,24.4,full('禮堂.png'),0,hr);flex(m[0],24,m[1],hr,38,51,29,42,2.4,'沿線/紅瓦屋頂.png');o.box(m[0],26.4,m[1],28,40,.25,full('太陽能板.png',12,9),0,hr);o.box(m[0]+dn[0]*18,24,m[1]+dn[1]*18,7,6,6,'白',0,hr)
HAND={308419926,377457828}
# 弧形玻璃大樓(振業化工):深色方塔加弧形玻璃
q=np.array([(-424,2256),(-437,2217),(-457,2223),(-444,2262.)]);m=q.mean(0);br=math.degrees(math.atan2(13,39));o.box(m[0],-.4,m[1],20.5,41,88.4,full('深色帷幕.png',20,72),0,br);o.cyl(-446,-.4,2245,19.5,93,P_+'弧形玻璃.png 0 0 0 1 1 1');o.box(-444,92.6,2243,12,18,4,'深灰',0,br);HAND.add(1184381229)
# 圓山1號院:兩層裙樓、一棟高塔
P=WAY[308417779][1];m=min_area_rect([tuple(q) for q in P[:-1]]);hr=-m[4];o.box(m[0],-.4,m[1],m[2]*.86,m[3]*.86,7.4,full('深色帷幕.png',24,6),0,hr);o.box(m[0],7,m[1],m[2]*.52,m[3]*.62,71,full('一號院.png',8,6),0,hr);o.box(m[0],78,m[1],m[2]*.3,m[3]*.3,4,'深灰',0,hr);HAND.add(308417779)
for id_ in HAND: 
    if id_ in WAY: m=min_area_rect([tuple(q) for q in WAY[id_][1][:-1]]);OB.append((m[0],m[1],math.hypot(m[2],m[3])/2,cor(m[0],m[1],m[2]*.9,m[3]*.9,-m[4])))
OB.append((*(A+du*41+dn*53),72,cor(*(A+du*41+dn*53),84,106,SR)))
# 其餘房屋
cnt=dict(棟=0,標樓層=0,估計=0,重疊略過=0,近軌略過=0)
def shape(P):
    if np.hypot(*(P[0]-P[-1]))<.01: P=P[:-1]
    if len(P)<3: return 0,[]
    a=polygon_area([tuple(q) for q in P]);m=min_area_rect([tuple(q) for q in P])
    if a<24 or m is None: return a,[]
    if a/(m[2]*m[3])>.8 or a<150: return a,[(m[0],m[1],m[2],m[3],-m[4])]
    g,u,v,q=rects(P);return a,[(*(v*(x0+x1)/2+u*(z0+z1)/2),x1-x0,z1-z0,math.degrees(g)) for x0,x1,z0,z1 in q]
for id_,(t,P) in sorted(WAY.items()):
    k=t.get('building')
    if not k or id_ in HAND or k in('train_station','roof','construction') or t.get('amenity')=='arts_centre' or 'building:part' in t: continue
    c=P.mean(0)
    if not AREA(*c) or side(*c)<8: continue
    a,R=shape(P);R=[r for r in R if min(r[2:4])>2]
    ok=[r for r in R if not over(cor(*r[:4],r[4],-.4),r[0],r[1],math.hypot(r[2],r[3])/2)];cnt['重疊略過']+=not ok and bool(R)
    n2=len(ok);ok=[r for r in ok if all(side(*q)>7 for q in cor(*r))];cnt['近軌略過']+=n2>0 and not ok
    if not ok: continue
    h=zlib.crc32(str(id_).encode())
    try: n=round(float(t['building:levels']));cnt['標樓層']+=1
    except Exception:
        cnt['估計']+=1
        n=1 if a<45 else 2 if k in('temple','terrace') else (12+h%3 if c[0]<-380 and c[0]>-520 or a>900 else 9+h%4) if k=='apartments' and a>420 else 9+h%3 if k in('commercial','hotel') else 3+h%3
        if id_==659910614: n=13
    cnt['棟']+=1
    for r in ok: o+=[l for l in emit(r[0],r[1],r[2],r[3],r[4]-180,n,'osm') if l[0]!='#']
# 候車亭(基河路西側)、路燈、旗桿
for x,z in((-673,2116),(-677,2136),(-681.5,2156)):
    ry=11;u=np.array((math.sin(math.radians(ry)),math.cos(math.radians(ry))));f=np.array((u[1],-u[0]))
    o.box(x,2.6,z,2.6,13,.22,'深灰',0,ry);o.box(x+f[0],.1,z+f[1],.08,11,1.9,'玻璃',0,ry);o.box(x+f[0]*.4,.1,z+f[1]*.4,.45,5,.12,'褐',0,ry)
    for k in(-6,0,6): o.cyl(x+f[0]+u[0]*k,-.4,z+f[1]+u[1]*k,.07,3.1,'白')
for z in range(2072,2216,24):
    x=TK[np.abs(TK[:,1]-z).argmin(),0]+41;o.cyl(x,-.4,z,.09,9.4,'鋼');o.box(x-1,8.9,z,2.4,.24,.12,'鋼')
    if z%48: o.cyl(x+3,-.4,z+8,.06,6.4,'鋼');o.box(x+3,3.,z+8.5,.05,.9,3.1,'藍')
o.append('flexroof -664.00 -0.40 2196.00 0 %.1f 0 11 12 11 0.4 5.6 0 5.4 %s條紋看台.png'%(RY-90,P_))
for k in range(24):                                             # 圓環車道外牆
    t=2*math.pi*(k+.5)/24
    if k in(5,6,7): continue
    o.box(RING[0]+7.2*math.cos(t),-.4,RING[1]+7.2*math.sin(t),.25,1.95,1.2,'淺灰',0,-math.degrees(t))
# 樹:公園、廣場東緣與南緣、承德路分隔帶、學校
tr=[]
def tree(x,z,h,tex='沿線/樹_闊葉.png',m=5.5):
    if side(x,z)<16 or any(math.hypot(x-a,z-b)<m for a,b in tr) or over(cor(x,z,2.5,2.5,0),x,z,1.8): return
    tr.append((x,z));o.append('tree %.1f -0.4 %.1f %.1f %s'%(x,z,h,tex))
for _ in range(900):
    x,z=rng.uniform(-690,-545),rng.uniform(2200,2262)
    if inpoly(PARKP,x,z) and len(tr)<62: tree(x,z,rng.uniform(6,10))
for z in range(2070,2212,12): tree(TK[np.abs(TK[:,1]-z).argmin(),0]+44.5,z,rng.uniform(6.5,8.5))
for x in range(-655,-560,11): tree(x,2066+rng.uniform(-1,1),rng.uniform(5.5,8))
for a,b in((( -556,2075),(-548,2200)),((-540,2075),(-532,2205)),((-512,2232),(-505,2260)),((-560,2236),(-640,2264)),((-645,2262),(-638,2325)),((-545,2338),(-560,2300)),((-528,2215),(-500,2330)),((-505,2335),(-480,2385))):
    n=int(math.hypot(b[0]-a[0],b[1]-a[1])/8)
    for k in range(n+1): p=np.array(a)+(np.array(b)-a)*k/n;tree(p[0]+rng.uniform(-1,1),p[1]+rng.uniform(-1,1),rng.uniform(6.5,10))
for _ in range(500):
    x,z=rng.uniform(-322,-232),rng.uniform(2122,2318);tree(x,z,rng.uniform(8,12),m=8) if len(tr)<230 else None
o.write(NEW,['表演藝術中心周邊(世界座標子場景):廣場、公園、百齡高中、大樓與房屋','資料來源: © OpenStreetMap contributors (ODbL);樹、候車亭與未標樓層的高度是示意'])
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';an='import 沿線_劍潭至北投_校正.txt 25.0657556 121.5181223';L=raw.split(NL);assert L.count(an)==1
L=[l for l in L if not l.startswith(('#表演藝術中心(','import 臺北表演藝術中心','import 表演藝術中心周邊'))];i=L.index(an);L[i+1:i+1]=IMP
if '#皮蛋豆腐' in L: j=L.index('#皮蛋豆腐');k=j+1;exec("while 'pddf' in L[k] or L[k].startswith('cylinder'): k+=1");del L[j:k]
open('scene.txt','w',encoding='utf-8',newline='').write(NL.join(L));print(cnt,'樹',len(tr))
