"""新北投支線:北投站北端到新北投站的高架橋、新北投站、牌樓、舊站房、支線旁的道路、房屋與公園。

線形、道路、房屋輪廓來自 OSM(nxb.json);站體配置依維基百科(高架島式月台、地面層大廳、兩個出口),
外觀參考實景照片。樓高未標者是估計,月台設備數量與房屋立面是示意。先跑本程式,再跑 near.py。
"""
exec(open(__file__.replace('nxb.py','sc.py'),encoding='utf-8').read())
import zlib,re,scene_cli as cli
sys.path.insert(0,SP);sys.path.insert(0,os.getcwd())
from retex import *
from osm_buildings import min_area_rect,polygon_area
from PIL import Image,ImageDraw,ImageFont
def grab(f,a,b): t=open(SP+'/'+f,encoding='utf-8').read();i=t.index(a);return t[i:t.index(b,i)]
exec(grab('gen_line.py','def emit(','for b_ in sorted(B'));exec(grab('depot.py','def rects(',"O.append('#地面(道碴)')"));exec(grab('fill.py','def cor(','OB=[]'));exec(grab('hs.py','def low(','for e in D:'))
OUT='新北投支線.txt';T='textures/沿線/';Lx='沿線/';rng=np.random.default_rng(11);FB='C:/Windows/Fonts/msjhbd.ttc';F_=lambda z:ImageFont.truetype(FB,z)
# ---- 貼圖
def base(w,h,c,s): return np.ones((h,w,3))*np.array(c,float)+rng.normal(0,s,(h,w,1))
def save(a,f): (a if isinstance(a,Image.Image) else Image.fromarray(np.clip(a,0,255).astype('uint8'))).save(f if '/' in f else T+f)
def textures():
    a=base(256,256,(222,160,44),5)                   # 金黃琉璃瓦,瓦壟順著坡向
    x=np.arange(256)%32;a*=(.78+.3*np.sin(np.pi*x/32))[None,:,None];a[::32]*=.82;save(a,'金瓦.png')
    a=base(256,64,(150,152,150),3);a*=(.75+.35*(np.sin(np.arange(256)*2*np.pi/16)*.5+.5))[None,:,None];save(a,'屋頂浪板.png')
    a=base(128,128,(112,34,32),4);a[:4]*=.7;a[-4:]*=.7;save(a,'暗紅鋼.png');save(base(128,128,(176,170,156),3),'月台柱.png')
    a=base(512,128,(206,212,216),3);a[:,::128]*=.8;a[:14]=(150,160,168);a[96:]=(176,28,36);a[92:96]=(120,20,26);save(a,'新北投橋側.png')
    g=Image.new('RGB',(1024,128),(200,24,36));d=ImageDraw.Draw(g);d.rectangle((0,0,1023,127),outline=(150,14,24),width=4)
    d.text((330,46),'新北投',font=F_(66),fill=(255,255,255),anchor='mm');d.text((330,102),'XINBEITOU',font=F_(30),fill=(255,255,255),anchor='mm');d.rounded_rectangle((590,30,700,98),8,outline=(255,255,255),width=4);d.text((645,52),'北投',font=F_(34),fill=(255,255,255),anchor='mm');d.text((645,82),'Beitou',font=F_(20),fill=(255,255,255),anchor='mm');save(g,'textures/新北投站看板單.png')
    g=Image.new('RGB',(1024,192),(196,28,38));d=ImageDraw.Draw(g);d.text((512,76),'捷運新北投站',font=F_(96),fill=(255,255,255),anchor='mm');d.text((512,156),'MRT XINBEITOU STATION',font=F_(40),fill=(255,255,255),anchor='mm');save(g,'新北投站名.png')
    for f,W,H,PR,win in(('新北投山牆.png',23.6,5.4,LOW,1),('新北投山牆上.png',13.8,3.6,UP,0),('牌樓山牆.png',7.4,2.8,GATE,0)):   # 曲線山牆,透明背景
        k=512/W;h=int(H*k);g=Image.new('RGBA',(512,h),(0,0,0,0));d=ImageDraw.Draw(g);y0=min(p[1] for p in PR)-.7
        P=[(256+s*x*k,h-(y-y0)*k) for s,L in((-1,PR[::-1]),(1,PR[1:])) for x,y in L];d.polygon(P+[(P[-1][0]-.8*k,min(h-4,P[-1][1]+.5*k)),(P[0][0]+.8*k,min(h-4,P[0][1]+.5*k))],fill=(112,30,30,255))
        for i in range(1,12): xx=P[0][0]+(P[-1][0]-P[0][0])*i/12;g.paste((84,22,22,255),(int(xx),0,int(xx)+3,h),g.getchannel('A').crop((int(xx),0,int(xx)+3,h)))
        d.line(P,fill=(236,234,228,255),width=max(6,int(.55*k)),joint='curve');d.ellipse((256-.7*k,P[len(P)//2][1]-.35*k,256+.7*k,P[len(P)//2][1]+1.05*k),fill=(236,234,228,255))
        for q in((0,0,512,3),(0,h-3,512,h),(0,0,3,h),(509,0,512,h)): g.paste((0,0,0,0),q)
        save(g,f)
    g=Image.fromarray(np.clip(base(512,256,(214,212,204),3),0,255).astype('uint8'));d=ImageDraw.Draw(g);d.rectangle((14,14,498,242),outline=(150,146,138),width=6);d.text((256,128),'新北投',font=F_(130),fill=(70,66,60),anchor='mm');save(g,'牌樓匾.png')
    a=base(256,384,(204,184,172),5);a[::64]*=.7;a[:,::64]*=.7;g=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(g);d.ellipse((68,60,188,180),fill=(232,230,224));d.ellipse((82,74,174,166),fill=(26,30,34));save(g,'新北投圓窗牆.png')
    a=base(256,128,(120,78,48),6);a[::12]*=.72;g=Image.fromarray(np.clip(a,0,255).astype('uint8'));d=ImageDraw.Draw(g)
    for x in(18,102,186): d.rectangle((x,30,x+52,92),fill=(214,206,186));d.rectangle((x+4,34,x+48,88),fill=(70,90,96));d.line((x+26,34,x+26,88),fill=(214,206,186),width=3);d.line((x+4,60,x+48,60),fill=(214,206,186),width=3)
    save(g,'舊站房木牆.png');a=base(128,128,(86,74,64),6);a[::16]*=.7;save(a,'舊站房瓦.png')
# 屋頂斷面:(離屋脊距離, 高度),簷口起翹
LOW=[(0,15.0),(2.4,14.3),(4.6,13.0),(7.4,11.9),(10.3,11.35)];UP=[(0,17.4),(1.5,16.7),(3.2,15.7),(5.4,15.2)];GATE=[(0,2.),(1.,1.45),(1.9,.7),(2.6,.55)]
textures()
O=[]
def add(tag,l): O.append((tag,l))
def box(x,y,z,w,h,d,tex,uv='0 0 0 2 4 3',rx=0,ry=0,dr=Lx): add('B','building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.3f %s%s.png %s'%(x,y,z,rx,ry,w,d,h,dr,tex,uv))
rp=lambda a,b,ta,tb:'0 0 0 2 %.3f %.3f'%(4*max(a/ta,.05),3*max(b/tb,.05))
def beam(P,Q,w,h,tex,uv=None,top=True,ext=0.):
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);L=np.linalg.norm(d)
    if L<.05: return
    ry=math.degrees(math.atan2(d[0],d[2])) if H>.01 else 0;rx=math.atan2(d[1],H);n=np.array([-d[0]/H*math.sin(rx),math.cos(rx),-d[2]/H*math.sin(rx)]) if H>.01 else np.array([0,0,1.])
    c=(P+Q)/2-n*h*(1 if top else .5);uv=uv(L) if callable(uv) else uv or rp(max(w,h),L,6,8);add('B','building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.3f %s%s %s'%(c[0],c[1],c[2],math.degrees(rx),ry,w,L+ext,h,Lx,tex if '.' in tex else tex+'.png',uv))
def cyl(x,y,z,r,h,tex='月台柱'): add('C','cylinder %.2f %.2f %.2f 0 0 0 %g %.2f %s%s.png 0 0 0 1 4 %.1f'%(x,y,z,r,h,Lx,tex,max(1,h/3)))
def rect(x0,x1,z0,z1,y0,y1,tex,ta,tb): box((x0+x1)/2,y0,(z0+z1)/2,x1-x0,y1-y0,z1-z0,tex,rp(x1-x0,z1-z0,ta,tb))
K='混凝土長面.jpg'
def roof(ax,c,L,y,PR,gable,gw,gh,tile='金瓦',under='屋頂浪板'):
    """屋脊沿 ax('x'/'z')、中心 c=(x,z)、長 L 的曲面屋頂"""
    G=lambda a,o,h:(c[0]+a,h+y,c[1]+o) if ax=='x' else (c[0]+o,h+y,c[1]+a)
    for s in(-1,1):
        for (o0,h0),(o1,h1) in zip(PR,PR[1:]):
            beam(G(0,s*o0,h0),G(0,s*o1,h1),L,.16,tile,lambda l:'0 0 0 2 %.2f %.2f'%(4*L/3.2,3*l/3.2),ext=.12)
            if under: beam(G(0,s*o0,h0-.17),G(0,s*o1,h1-.17),L-.2,.05,under,lambda l:'0 0 0 2 %.2f 3'%(4*L/2.4))
    beam(G(-L/2-.1,0,PR[0][1]+.3),G(L/2+.1,0,PR[0][1]+.3),.7,.5,'素面')
    if gable:
        y0=min(p[1] for p in PR)-.7
        for e in(-1,1):
            p=G(e*(L/2+.12),0,y0);box(p[0],p[1],p[2],*((.01,gh,gw) if ax=='x' else (gw,gh,.01)),gable)
# ---- 軌道
s_,_=cli.parse('scene.txt');RT=cli.split_routes(s_)
def samp(r):
    o=[]
    for d,g in r:
        for t in np.arange(0,g.length,1.): p,f=g.get_position_orientation(t);o.append((*p,*f))
    return np.array(o)
SA,SB=samp(RT[3]),samp(RT[4])[::-1]                      # 南側營運軌、北側備用軌(都由北投往新北投排列)
i0=np.hypot(SA[:,0]-2006.1,SA[:,2]-7382.1).argmin();j0=np.hypot(SB[:,0]-2010.1,SB[:,2]-7379.2).argmin();SA,SB=SA[i0:],SB[j0:]
TK=np.vstack([SA[:,[0,2]],SB[:,[0,2]]]);MAIN=np.vstack([samp(r) for r in RT[:2]]);MAIN=MAIN[(MAIN[:,2]>7000)&(MAIN[:,2]<8300)][:,[0,2]]
Y=6.25;dT=lambda p:np.hypot(TK[:,0]-p[0],TK[:,1]-p[1]).min();dM=lambda p:np.hypot(MAIN[:,0]-p[0],MAIN[:,1]-p[1]).min()
def pair(i):
    p=SA[i,[0,2]];n=np.array((SA[i,4],-SA[i,3]));v=SB[:,[0,2]]-p;m=np.abs(v@SA[i,3:5]).argmin();cand=np.where(np.hypot(*v.T)<25)[0];m=cand[np.abs(v[cand]@SA[i,3:5]).argmin()]
    return p,n,float(v[m]@n)                             # 北軌在左側(+)
print('軌距',[round(pair(i)[2],1) for i in range(0,len(SA),60)])
# ---- 道路(先算,橋墩要避開)
KW={'trunk':(5,3),'primary':(5,3),'secondary':(4,3),'tertiary':(3,2),'unclassified':(1,2),'residential':(1,2),'living_street':(1,2),'tertiary_link':(3,1)}
E_=json.load(open(SP+'/nxb.json',encoding='utf-8'))['elements'];RD=[]
OLDR=[];BIG=[];OBJ=[]
for l,b in s_.buildings:
    l=str(l)
    if l.startswith((OUT,'近軌')): continue
    x,y,z,w,d,h=[float(b[i]) for i in(1,2,3,7,8,9)]
    if not(1250<x<2350 and 7200<z<8200): continue
    tx=str(b[16])
    if re.search('道路|柏油|巷道|匝道',tx): OLDR.append((x,z,math.radians(float(b[5])),w/2,d/2))
    elif w*d>800 and y+h<.6: BIG.append((x,z,math.radians(float(b[5])),w/2,d/2))
    elif y+h>1.2: OBJ.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,float(b[5]))))
def within(p,Q,m=0.): return any(abs((p[0]-x)*math.cos(r)-(p[1]-z)*math.sin(r))<w+m and abs((p[0]-x)*math.sin(r)+(p[1]-z)*math.cos(r))<d+m for x,z,r,w,d in Q)
def seglen(P): return np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]
for m,e in enumerate(sorted((e for e in E_ if e['tags'].get('highway') in KW),key=lambda e:(KW[e['tags']['highway']][0],e['id']))):
    t=e['tags'];kd,ln=KW[t['highway']];ln=int(t.get('lanes',ln));ow=t.get('oneway')=='yes'
    P=np.array([W(o['lat'],o['lon']) for o in e['geometry']]);w=3.4*ln+1.2 if kd>=3 else 6.
    tex=('匝道' if ln==1 else '道路_單向%d'%min(ln,3)) if ow else '道路' if kd>=3 else '巷道'
    RD.append((P,w,tex,kd,t.get('name',''),m))
ROADS=[]                                                # 供避讓:(x,z,r,w/2,d/2)
for P,w,tex,kd,nm,m in RD:
    for a,b in zip(P,P[1:]):
        L=float(np.hypot(*(b-a)));n=max(1,math.ceil(L/25))
        for q in range(n):
            u,v=a+(b-a)*q/n,a+(b-a)*(q+1)/n;c=(u+v)/2
            if dT(c)>210 or within(c,OLDR,1) or dM(c)<w/2+3: continue
            top=-.17+.012*(kd-3)+.007*(m%5);beam((u[0],top,u[1]),(v[0],top,v[1]),w,.3,tex,lambda l:'0 0 0 2 4 %.2f'%(3*l/9),ext=.5)
            ROADS.append((c[0],c[1],math.atan2(*(b-a)),w/2,L/n/2))
print('道路段',len(ROADS))
# ---- 高架橋
XS=1664.;iS=int(np.argmax(SA[:,0]<XS)) if (SA[:,0]<XS).any() else len(SA)-1
def deck(i,l,y): p,n,g=pair(i);q=p+n*l;return (q[0],y,q[1])
i=0
while i<iS:
    st=10 if i>100 and i<590 else 12;j=min(i+st,iS);g0,g1=pair(i)[2],pair(j)[2];mid=(g0+g1)/2
    P,Q=deck(i,g0/2,Y-.03),deck(j,g1/2,Y-.03);w=mid+4.5
    beam(P,Q,w,.9,K,ext=.5);beam(deck(i,g0/2,Y-.92),deck(j,g1/2,Y-.92),w*.5,1.1,K,ext=.4)
    for l0,l1 in((-2.25,-2.25),(g0+2.25,g1+2.25)):
        if i<90 and False: continue
        beam(deck(i,l0,Y+.75),deck(j,l1,Y+.75),.2,1.75,'高架護欄',lambda l:'0 0 0 2 %d 3'%(4*max(1,round(l/3.6))),ext=.15)
    i=j
np_=0;i=16
while i<iS-6:
    for ds in(0,3,-3,6,-6,9,-9,12,-12):
        k=i+ds
        if not 3<k<iS: continue
        p,n,g=pair(k);c=p+n*g/2;w=max(2.2,g*.34)
        if within(c,ROADS+OLDR,1.4) or dM(c)<4.2: continue
        ry=math.degrees(math.atan2(SA[k,3],SA[k,4]));box(c[0],-.8,c[1],w,Y-2.7,1.7,'月台柱',rp(w,3.5,4,4),0,ry);beam(deck(k-1,g/2,Y-1.9),deck(k+1,g/2,Y-1.9),g+3.4,1.,K,ext=.2);np_+=1;break
    i+=28
print('橋墩',np_)
# 第三軌:營運軌、備用軌各走外側
for S,sd in((SA,-1),(SB,-1)):               # 兩軌朝向相反,外側都是行進方向右側
    for a in range(0,len(S)-8,10):
        b=min(a+10,len(S)-1);f=lambda i,l:(S[i,0]+sd*l*S[i,4],S[i,2]-sd*l*S[i,3])
        for l,w,y,h,tx in((1.42,.19,.35,.15,'第三軌護蓋'),(1.42,.06,.19,.14,'護蓋支腳')): u,v=f(a,l),f(b,l);beam((u[0],Y+y,u[1]),(v[0],Y+y,v[1]),w,h,tx,lambda l:'0 0 0 2 %.2f 3'%l)
# 站前交叉橫渡線:轉轍機、岔心、護軌、號誌(軌道本身是 scene.txt 的 vbranch)
from track import TRACK_WIDTH as TW
XR=[]
for r in RT[3:5]:
    for _,g in r:
        for b in g.visual_branches:
            p=np.array(b['points'][0])[[0,2]];f=np.array(b['orientations'][0],float);n=np.array((f[1],-f[0]));v=np.array(b['points'][-1])[[0,2]]-p
            if p[0]>1850: continue
            sd=1 if v@n>0 else -1;Rb=b['radius'];XR.append((p,f,n*sd,Rb))
def xb(p,f,n,a,b,l0,l1,w,y,h,tex): u,v=p+f*a+n*l0,p+f*b+n*l1;beam((u[0],Y+y+h,u[1]),(v[0],Y+y+h,v[1]),w,h,tex)
for p,f,n,Rb in XR:
    fr=math.sqrt(2*Rb*TW);at_=lambda t:t*t/2/Rb;h=TW/2           # 岔心:支線內軌與主線軌條相交處
    xb(p,f,n,1.2,2.4,1.9,1.9,.5,.08,.24,'素面');xb(p,f,n,1.4,1.52,-h,1.5,.07,.13,.05,'鋼軌灰');xb(p,f,n,2.05,2.17,-h,1.5,.07,.13,.05,'鋼軌灰')
    xb(p,f,n,fr-1.3,fr+1.5,h,h+.06,.3,.1,.1,'鋼軌灰')
    xb(p,f,n,fr-2.2,fr+2.2,-h+.12,-h+.12,.05,.1,.15,'鋼軌灰');xb(p,f,n,fr-2.2,fr+2.2,at_(fr-2.2)+h-.12,at_(fr+2.2)+h-.12,.05,.1,.15,'鋼軌灰')
    q=p-f*4-n*1.9;box(q[0],Y,q[1],.3,1.,.3,'號誌','0 0 0 2 4 3',0,math.degrees(math.atan2(*f)))
print('岔軌',len(XR))
# ---- 新北投站
ZA=7861.83;ZB=lambda x:7879.75-(x-1480)*math.tan(math.radians(2));X0,X1=1517.,1631.;CZ=7869.6;PT=Y+1;E0=1478.   # 月台兩端、中心、月台面、橋面東端
HX0,HX1,HZ=1556.,1565.,1.7                               # 樓梯開口
def holed(x0,x1,z0,z1,y0,y1,tex,ta,tb):
    for a,b,c,d in((x0,HX0,z0,z1),(HX1,x1,z0,z1),(HX0,HX1,z0,CZ-HZ),(HX0,HX1,CZ+HZ,z1)): rect(a,b,c,d,y0,y1,tex,ta,tb)
holed(E0,XS+2,ZA-2.3,ZB(XS)+2.3,Y-1.05,Y-.03,'月台柱',4,4)
def nb(x0,x1,o,y0,y1,w,tex,uv=None,st=60):              # 沿北側軌道的長條
    n=max(1,round((x1-x0)/st))
    for q in range(n): a,b=x0+(x1-x0)*q/n,x0+(x1-x0)*(q+1)/n;beam((a,y1,ZB(a)+o),(b,y1,ZB(b)+o),w,y1-y0,tex,uv,ext=.03)
nb(E0,XS+2,-1.2,Y-1.06,Y-.04,7.,'月台柱')
SD=lambda l:'0 0 0 2 %d 3'%(4*max(1,round(l/8)))
rect(E0,XS+2,ZA-2.45,ZA-2.25,Y-1.3,Y+.8,'新北投橋側',8,2.1);nb(E0,XS+2,2.35,Y-1.3,Y+.8,.2,'新北投橋側',SD);box(E0-.1,Y-1.3,(ZA+ZB(E0))/2,.2,2.9,ZB(E0)-ZA+4.9,'新北投橋側','0 0 0 2 12 3')
zS=ZA+1.9;zM=ZB(X1)-1.9-.15
holed(X0,X1,zS,zM,Y-.03,PT,'室內_地磚',2.4,2.4);nb(X0,X1,-1.9-1.6,Y-.03,PT-.006,3.2,'室內_地磚',lambda l:rp(3.2,l,2.4,2.4))
for e in(X0-.1,X1+.1): box(e,Y,CZ,.12,PT-Y+1.1,ZB(e)-ZA-3.9,'室內_玻璃欄板','0 0 0 2 24 3')
# 月台門、導盲磚
rect(X0+6,X1-6,zS+.03,zS+.17,PT,PT+1.35,'月台門',10,1.35);nb(X0+6,X1-6,-2.0,PT,PT+1.35,.14,'月台門',lambda l:'0 0 0 2 %d 3'%(4*max(1,round(l/10))))
rect(X0,X1,zS+.45,zS+.6,PT,PT+.012,'室內_導盲磚',1,.4);nb(X0,X1,-2.42,PT,PT+.012,.15,'室內_導盲磚',lambda l:'0 0 0 2 1.2 %d'%(3*l));rect(X0+2,X1-2,zS+1.35,zS+1.65,PT,PT+.014,'室內_導盲磚',1.2,.3);nb(X0+2,X1-2,-3.4,PT,PT+.014,.3,'室內_導盲磚',lambda l:'0 0 0 2 4 %d'%(3*l/1.2))
# 柱、橫梁、紅色站名帶、屋架
for x in np.arange(X0+5,X1-3,8.7):
    if HX0-.6<x<HX1+.6: pass
    for s in(-1,1): cyl(x,PT,CZ+s*2.75,.42,3.1);cyl(x,PT,CZ+s*2.75,.47,.35,'室內_石材')
    box(x,PT+3.0,CZ,.8,.62,8.2,'月台柱')
for s in(-1,1): 
    rect(X0,X1,CZ+s*3.5-.1,CZ+s*3.5+.1,PT+3.62,PT+4.5,'紅鋼',4,4);rect(X0,X1,CZ+s*2.3-.05,CZ+s*2.3+.05,PT+3.62,PT+3.72,'室內_燈條',4,4)
    for x in np.arange(X0+8,X1-4,14): box(x,PT+3.62,CZ+s*3.5,7.,.88,.26,'新北投站看板單',dr='')
for x in np.arange(X0-1,X1+2,4.35):
    for s in(-1,1): beam((x,13.6,CZ+s*1.2),(x,10.95,CZ+s*9.9),.24,.5,'暗紅鋼');box(x,PT+4.5,CZ+s*3.5,.3,13.0-PT-4.9,.3,'暗紅鋼')
    box(x,11.1,CZ,.2,.35,14.,'暗紅鋼')
roof('x',((X0+X1)/2,CZ),X1-X0+7,0,LOW,'新北投山牆',23.6,5.4);roof('x',((X0+X1)/2,CZ),X1-X0-22,0,UP,'新北投山牆上',13.8,3.6)
for s in(-1,1): rect(X0+11,X1-11,CZ+s*4.3-.1,CZ+s*4.3+.1,13.0,15.0,'暗紅鋼',4,4)
for x in(X0-2.6,X1+2.6): box(x,PT-1,CZ,.5,7.6,5.2,'新北投圓窗牆')
# 樓梯、電扶梯、電梯、座椅、吊牌
G0=-.05;P1=(HX1-.3,PT);P0=(HX1-.3-12.8,G0)
for z,w,tx in((CZ-.55,2.1,'室內_樓梯階'),(CZ+1.1,1.,'室內_電扶梯階')):
    beam((P0[0],P0[1],z),(P1[0],P1[1],z),w,.35,tx,lambda l:rp(w,l,2.2,2.6))
for z in(CZ-1.62,CZ+.55,CZ+1.64): beam((P0[0],G0+1.,z),(P1[0],PT+1.,z),.07,.09,'室內_黑膠');beam((P0[0],G0+.95,z),(P1[0],PT+.95,z),.04,.9,'室內_玻璃欄板',lambda l:'0 0 0 2 %d 3'%(4*round(l/2)))
for z in(CZ-HZ,CZ+HZ): rect(HX0,HX1,z-.04,z+.04,PT,PT+1.05,'室內_玻璃欄板',2,1.05)
box(HX0,PT,CZ,.08,1.05,2*HZ,'室內_玻璃欄板','0 0 0 2 8 3')
box(1545,G0,CZ,3.,PT+2.7-G0,2.6,'月台柱',rp(3,9,4,4))
for x in(1543.45,1546.55): 
    for y in(G0,PT): box(x,y,CZ,.08,2.3,1.7,'室內_電梯門')
for x in(1524,1532,1573,1582,1591,1600,1609,1618):
    for s in(-1,1): box(x,PT+.42,CZ+s*.4,2.6,.08,.5,'室內_白牆');box(x,PT+.5,CZ+s*.12,2.6,.5,.06,'室內_白牆');box(x,PT,CZ+s*.4,1.8,.42,.08,'素面')
for x,t in((1551,'出口'),(1569,'出口'),(1600,'出口')): box(x,PT+2.55,CZ,.14,.5,3.2,'室內_指標_'+t)
for x in(1529,1606): box(x,PT+1.9,CZ,.1,1.5,2.2,'新北投站名')
for z in(ZA,ZB(1484)):                                   # 止衝擋
    box(1483.2,Y+.5,z,.4,.5,2.4,'止衝擋黃');[box(1483.8,Y,z+q,1.4,.9,.2,'止衝擋黃') for q in(-.85,.85)]
# 地面層大廳:石材外牆、紅帶、閘門、售票機
H0,H1=1488.,1650.;zs,zn=ZA-.9,lambda x:ZB(x)+.9
rect(H0,H1,zs,zn(H1),-.4,G0,'室內_地磚',2.4,2.4);nb(H0,H1,-1.4,-.4,G0-.006,4.6,'室內_地磚',lambda l:rp(4.6,l,2.4,2.4))
for a,b in((H0+4,1581),(1589,H1)): rect(a,b,zs-.15,zs+.15,-.4,3.1,'室內_石材',4,3)
rect(H0,H1,zs-.5,zs+.1,3.9,4.95,'紅鋼',4,4);nb(H0+4,H1,.9,-.4,3.1,.3,'室內_石材',lambda l:rp(l,3.5,4,3));nb(H0,H1,1.2,3.9,4.95,.6,'紅鋼')
rect(H1-.15,H1+.15,zs,zn(H1),-.4,Y-1,'室內_石材',4,3)
for x in np.arange(H0+2,H1,9.):
    for z in(ZA+1.6,CZ-3.6 if not HX0-12<x<HX1 else CZ-4.2,CZ+3.6,ZB(x)-1.2): 
        if z<ZB(x)-.9: cyl(x,G0,z,.5,Y-1-G0,'月台柱')
for x in(1512.,):
    for i,z in enumerate(np.arange(ZA+.8,ZB(x),1.05)):
        if 7869<z<7872.6: continue
        box(x,G0,z,1.7,1.05,.26,'室內_閘門');box(x,G0+.45,z+.52,.05,.5,.7,'紅鋼')
box(1512,G0,7870.8,3.6,2.8,3.2,'室內_詢問處')
for x in(1500,1502,1504): box(x,G0,ZA-.1,1.4,1.9,.8,'室內_售票機')
for x in(1498,1530,1570,1600,1630): box(x,Y-1.2,CZ,6,.08,.3,'室內_燈條')
box(1505,3.,CZ,.14,.6,3.8,'室內_指標_月台');box(H0-.2,3.75,CZ+.6,.3,1.3,9.,'新北投站名')
# 二號出口:紅色頂棚階梯
box(1585,3.0,zs-3.2,6.4,.2,6.6,'紅鋼');box(1585,2.4,zs-6.5,6.2,.7,.12,'新北投站名')
for q in(-3,3): 
    for z in(zs-6.2,zs-1): box(1585+q,-.4,z,.15,3.5,.15,'室內_不銹鋼')
# ---- 牌樓與廣場
rect(1450,H0+4,7850,7886,-.4,-.1,'廣場磚',4,4);GX,GZ=1464.,7868.4
for z,h in((-10.2,10.6),(-4.,16.4),(4.,16.4),(10.2,10.6)): cyl(GX,-.3,GZ+z,.85,h+.3,'素面')
for z in(-7.1,7.1): box(GX,8.8,GZ+z,1.,1.,6.6,'素面');box(GX,10.4,GZ+z*1.02,2.6,.9,7.4,'素面');roof('z',(GX,GZ+z*1.05),8.6,11.1,GATE,'牌樓山牆',7.4,2.8)
box(GX,9.4,GZ,1.,1.6,8.2,'素面');box(GX,11.9,GZ,.6,2.6,5.2,'牌樓匾');box(GX,16.1,GZ,2.6,.9,9.8,'素面');roof('z',(GX,GZ),11.4,16.8,GATE,'牌樓山牆',7.4,2.8)
# ---- 新北投車站舊站房(七星公園)
for e in E_:
    if e['tags'].get('name')=='新北投火車站舊站房':
        P=np.array([W(o['lat'],o['lon']) for o in e['geometry']]);cx,cz=(P.max(0)+P.min(0))/2;w,d=np.maximum(P.max(0)-P.min(0),(6,6));print('舊站房',round(cx),round(cz),w.round(1),d.round(1))
        w,d=min(max(w,14),22),min(max(d,8),11);box(cx,-.4,cz,w,3.8,d,'舊站房木牆',rp(w,1,8,1));box(cx,-.4,cz,w+4,.5,d+4,'廣場磚',rp(w+4,d+4,4,4));R_=[(0,3.9),(d/2+1.2,0.)]
        roof('x',(cx,cz),w+1.6,3.2,R_,None,0,0,'舊站房瓦','舊站房木牆')
        for s in(-1,1): box(cx+s*(w/2),3.3,cz,.2,1.6,d*.55,'舊站房木牆');box(cx+s*(w/2),4.9,cz,.2,1.2,d*.28,'舊站房木牆')
        for q in(-w*.3,0,w*.3):
            for s in(-1,1): box(cx+q,4.4,cz+s*d*.27,2.2,1.1,1.6,'舊站房木牆','0 0 0 2 1.4 2');beam((cx+q-1.5,5.5,cz+s*d*.27),(cx+q,6.3,cz+s*d*.27),2.,.1,'舊站房瓦');beam((cx+q+1.5,5.5,cz+s*d*.27),(cx+q,6.3,cz+s*d*.27),2.,.1,'舊站房瓦')
        OBJ.append((cx,cz,14,cor(cx,cz,w+4,d+4,0)))
OBJ+=[((E0+XS)/2,7870,100,cor((E0+XS)/2,7870.4,XS-E0+8,26,0)),(1466,7868,18,cor(1466,7868,34,34,0))]
# ---- 房屋
B_,DN,C=[],[],dict(棟=0,略過=0)
def clear(x,z,w,d,ry):
    A=cor(x,z,w,d,ry,.3);R=math.hypot(w,d)/2
    if any(math.hypot(o[0]-x,o[1]-z)<o[2]+R and sat(A,o[3]) for o in OBJ) or any(sat(A,q) for q in DN): return False
    r=math.radians(ry)
    for S,m in((TK,5.),(MAIN,5.)):
        u,v=S[:,0]-x,S[:,1]-z;a=u*math.cos(r)-v*math.sin(r);b=u*math.sin(r)+v*math.cos(r)
        if ((np.abs(a)<w/2+m)&(np.abs(b)<d/2+m)).any(): return False
    return True
L=Lx                                                    # emit() 用的貼圖資料夾
for e in E_:
    t=e['tags'];k=t.get('building')
    if not k or k in('train_station','roof','carport','construction','no') or t.get('name')=='新北投火車站舊站房': continue
    P=np.array([W(o['lat'],o['lon']) for o in e['geometry']]);P=P[:-1] if np.hypot(*(P[0]-P[-1]))<.01 else P
    if len(P)<3: continue
    c=P.mean(0);A=polygon_area([tuple(q) for q in P]);dist=dT(c)
    try: lv=round(float(t['building:levels']))
    except Exception: lv=0
    if A<28 or dist>(170 if lv<10 else 300): continue
    rnd=zlib.crc32(str(e['id']).encode());mr=min_area_rect([tuple(q) for q in P])
    n=lv or (1 if k in('industrial','warehouse','shed','service','garage') else 4 if k in('school','college','public','hospital') else 1+rnd%3 if A<70 else 8+rnd%5 if k=='apartments' and 350<A<1500 else 5+rnd%3 if k in('commercial','office','retail','hotel') else (4,4,5,5,3)[rnd%5])
    if A/(mr[2]*mr[3])>.8 or A<150: R=[(mr[0],mr[1],mr[2],mr[3],-mr[4])]
    else:
        a,u,v,q=rects(P);R=[]
        for x0,x1,z0,z1 in q: m=v*(x0+x1)/2+u*(z0+z1)/2;R.append((m[0],m[1],x1-x0,z1-z0,math.degrees(a)))
    ok=[r for r in R if clear(*r)]
    if not ok: C['略過']+=1;continue
    C['棟']+=1
    for x,z,w,d,ry in ok:
        DN.append(cor(x,z,w,d,ry));B_+=[l for l in (low(x,z,w,d,ry,n,('公寓_米白','公寓_灰','公寓_粉褐')[rnd%3]) if n<=2 else low(x,z,w,d,ry,n,'辦公_灰') if k in('school','college','office','hospital','public') else emit(x,z,w,d,ry-180,n,'osm')) if l[0]!='#']
# OSM 沒有房屋資料的路段:沿道路補示意房屋(避開公園)
PK=[]
for e in E_:
    if e['tags'].get('leisure')=='park' or e['tags'].get('name') in('新北投火車站舊站房',):
        P=np.array([W(o['lat'],o['lon']) for o in e['geometry']])[:-1]
        if len(P)>2:
            a,u,v,q=rects(P)
            for x0,x1,z0,z1 in q: m=v*(x0+x1)/2+u*(z0+z1)/2;PK.append(cor(m[0],m[1],x1-x0,z1-z0,math.degrees(a)))
RQ=[(x,z,math.hypot(w,d),cor(x,z,2*w+3,2*d,math.degrees(r))) for x,z,r,w,d in ROADS+OLDR];C['示意']=0
for P,w,tex,kd,nm,m in sorted(RD,key=lambda q:-q[3]):
    S=seglen(P);s=8.
    while s<S[-1]-8:
        f=14+int(rng.integers(0,4))*2;dp=12+int(rng.integers(0,3))*2;p=np.array([np.interp(s,S,P[:,0]),np.interp(s,S,P[:,1])]);q=np.array([np.interp(min(s+2,S[-1]),S,P[:,0]),np.interp(min(s+2,S[-1]),S,P[:,1])])-p;Lq=np.hypot(*q);s+=f+1.5
        if Lq<.1 or not 12<dT(p)<135: continue
        n_=np.array((q[1],-q[0]))/Lq
        for sd in(-1,1):
            c=p+n_*sd*(w/2+dp/2+3.5);ry=math.degrees(math.atan2(*n_));A=cor(c[0],c[1],f,dp,ry)
            if rng.random()<.12 or not clear(c[0],c[1],f,dp,ry) or any(sat(A,k) for k in PK) or any(math.hypot(x-c[0],z-c[1])<r+16 and sat(A,k) for x,z,r,k in RQ): continue
            DN.append(A);C['示意']+=1;B_+=[l for l in emit(c[0],c[1],f,dp,ry-180,int(rng.choice((4,4,5,5,6,7))),'osm') if l[0]!='#']
print(C,len(B_))
for l in B_: add('B',l)
# ---- 地面補塊、公園草地、樹
gn=0
for x in np.arange(1320,2280,40.):
    for z in np.arange(7340,8120,40.):
        if dT((x,z))<230 and not within((x,z),BIG): box(x,-1.42,z,40,1.,40,'市區地面','0 0 0 2 10 7.5');gn+=1
def tree(p,h):
    if dT(p)<6 or dM(p)<6 or within(p,ROADS+OLDR,1.) or any(math.hypot(o[0]-p[0],o[1]-p[1])<o[2]+2 and sat(cor(p[0],p[1],2,2,0),o[3]) for o in OBJ) or any(np.hypot(*(q.mean(0)-p))<60 and sat(cor(p[0],p[1],2,2,0),q) for q in DN): return
    add('T','tree %.1f -.4 %.1f %.1f 沿線/樹_闊葉.png'%(p[0],p[1],h))
pk=0
for e in E_:
    if e['tags'].get('leisure')!='park': continue
    P=np.array([W(o['lat'],o['lon']) for o in e['geometry']])[:-1]
    if len(P)<3 or dT(P.mean(0))>190: continue
    a,u,v,q=rects(P)
    for x0,x1,z0,z1 in q:
        m=v*(x0+x1)/2+u*(z0+z1)/2;w,d=x1-x0,z1-z0;pk+=1
        if dM(m)<8: continue
        box(m[0],-.62,m[1],w,.36+.004*(pk%6),d,'草地',rp(w,d,14,14),0,math.degrees(a))
        for _ in range(int(w*d/75)): p=v*rng.uniform(x0+1,x1-1)+u*rng.uniform(z0+1,z1-1);tree(p,rng.uniform(5,8.5))
for P,w,tex,kd,nm,m in RD:                              # 行道樹
    if kd<3: continue
    S=seglen(P)
    for s in np.arange(6,S[-1],13.):
        p=np.array([np.interp(s,S,P[:,0]),np.interp(s,S,P[:,1])]);q=np.array([np.interp(s+1,S,P[:,0]),np.interp(s+1,S,P[:,1])])-p;L=np.hypot(*q)
        if L<.1 or dT(p)>150: continue
        n=np.array((q[1],-q[0]))/L
        for sd in(-1,1):
            if rng.random()<.7: tree(p+n*sd*(w/2+1.8),rng.uniform(4.5,7))
# 地面與面狀物先畫,其餘同貼圖排在一起
def key(tl): t,l=tl;x=l.split('沿線/')[1].split('.')[0] if '沿線/' in l else '';return ({'市區地面':0,'草地':1,'廣場磚':2}.get(x,3+('道路' not in x and '巷道' not in x and '匝道' not in x)),t,x)
O=[l for _,l in sorted(O,key=key)]
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(['#新北投支線:高架橋、新北投站、道路、房屋、公園(tools/scene_gen/nxb.py 產生,世界座標子場景)','#線形、道路、房屋輪廓: © OpenStreetMap contributors (ODbL);站內設備與樓高為示意']+O)+'\n');print('物件',len(O),'地面',gn)
s=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in s else '\n';imp='import %s 25.0657556 121.5181223'%OUT
if imp not in s: k='import 北投機廠.txt 25.0657556 121.5181223'+NL;assert k in s;open('scene.txt','w',encoding='utf-8',newline='').write(s.replace(k,k+imp+NL))
