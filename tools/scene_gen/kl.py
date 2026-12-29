"""基隆河沿岸(圓山到劍潭):產生 承德橋.txt(獨立場景)、基隆河沿岸.txt(河面、河岸、河濱公園、自行車道、堤防、北岸房屋)、
高度格檔 基隆河沿岸_高度.txt 與貼圖 textures/沿線/河岸_*、承德橋_路面.png。

河岸線、道路、球場、房屋輪廓來自 kl.json(OSM);橋面高度、橋墩、欄杆、路燈、樹、蘆葦、車輛與未標樓層的房屋是示意。
水面高度依「水準點標高 3.72 公尺 = 場景 0.95」換算,約在 -2;橋面比捷運軌面略低(依承德橋上往捷運橋拍的照片)。
參數 --tex 只重畫貼圖;--data 橋路房屋.json 河岸.json 由 Overpass 結果重建 kl.json。先跑 ys.py、near.py,再跑本程式(可重複執行)。
"""
import json,math,os,sys,zlib;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,gaussian_filter,label,binary_dilation,binary_erosion
from osm_buildings import min_area_rect,latlon_to_en
from retex import facade
T='textures/沿線/';L='沿線/';rng=np.random.default_rng(77)
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
if '--data' in sys.argv:
    a,b=sys.argv[-2:];out=[]
    for f,riv in((a,0),(b,1)):
        for e in json.load(open(f,encoding='utf-8'))['elements']:
            t=e.get('tags',{})
            if e['type']!='way' or not e.get('geometry'): continue
            if riv: t={'river':'1'}
            elif not(t.get('highway') or t.get('building') or t.get('leisure')=='pitch'): continue
            t={k:v for k,v in t.items() if k in('river','highway','building','building:levels','leisure','sport','bridge','tunnel','layer','lanes','name')}
            out.append(dict(id=e['id'],t=t,g=[[round(v,1) for v in W(o['lat'],o['lon'])] for o in e['geometry']]))
    json.dump(out,open(SP+'/kl.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
D=json.load(open(SP+'/kl.json',encoding='utf-8'))
# ---------------------------------------------------------------- 範圍、河道
X0,X1,Z0,Z1=-1000,560,780,2150;SIZE=1600.                       # 地面圖邊長(公尺)
WATER=-2.05
# 堤防(北岸依 OSM;南岸在高速公路下,位置是示意)
WN=[(330,2130),(144,1850),(119,1806),(47,1703),(0,1647),(-44,1603),(-112,1547),(-150,1522),(-250,1459),(-312,1425),(-350,1405),(-400,1369),(-466,1316),(-575,1244),(-625,1175),(-680,1090),(-735,1000)]
WS=[(-232,1213),(-95,1257),(40,1302),(180,1330)]
RAIL=[(-300.,990.),(-342.8,1079.8),(-386.4,1169.8),(-430.1,1259.8),(-473.8,1349.7),(-517.7,1439.5),(-590.,1600.)]
AX=np.array([(-210.5,1066),(-338,1455),(-341.5,1464),(-402.5,1595)],float)          # 承德橋中線(OSM 兩向的平均)
DECK=[(0,.98),(110,4.6),(135,4.9),(385,4.9),(410,4.6),(555,.02)]                  # 沿中線的橋面高度
def dseg(P,A):
    P=np.atleast_2d(np.asarray(P,float));A=np.asarray(A,float);b=np.full(len(P),1e9)
    for p,q in zip(A,A[1:]): v=q-p;t=np.clip((P-p)@v/(v@v),0,1);b=np.minimum(b,np.hypot(*(P-p-t[:,None]*v).T))
    return b
R=2.;gw,gh=int((X1-X0)/R),int((Z1-Z0)/R)
im=Image.new('L',(gw,gh),255);d=ImageDraw.Draw(im)
for e in D:
    if 'river' in e['t'] and len(e['g'])>2: d.line([((x-X0)/R,(z-Z0)/R) for x,z in e['g']],fill=0,width=2)
lab,_=label(np.asarray(im)>0)
pick={lab[int((z-Z0)/R),int((x-X0)/R)] for x,z in((-420,1250),(-600,1080),(0,1470),(170,1650),(250,1780))}-{0}
RIV=binary_dilation(np.isin(lab,list(pick)),iterations=1);assert .08<RIV.mean()<.35,('河道範圍不對',RIV.mean())
SD=np.where(RIV,-distance_transform_edt(RIV),distance_transform_edt(~RIV))*R;SD=gaussian_filter(SD,2.)
def bil(A,P,x0=X0,z0=Z0,c=R):
    P=np.atleast_2d(np.asarray(P,float));i=np.clip((P[:,0]-x0)/c-.5*(c==R),0,A.shape[1]-1.001);j=np.clip((P[:,1]-z0)/c-.5*(c==R),0,A.shape[0]-1.001);a,b=i.astype(int),j.astype(int);u,v=i-a,j-b
    return (A[b,a]*(1-u)+A[b,a+1]*u)*(1-v)+(A[b+1,a]*(1-u)+A[b+1,a+1]*u)*v
sd=lambda P:bil(SD,P)
def side(N,f,sc=R):                                                    # 市區(堤防外側)遮罩
    im=Image.new('L',(N[0],N[1]),0);ImageDraw.Draw(im).polygon([f(p) for p in WN+[(-1000,1000),(-1000,2150),(330,2150)]],fill=1);ImageDraw.Draw(im).polygon([f(p) for p in [(-385,1155)]+WS+[(560,1420),(560,780),(-385,780)]],fill=2);return np.asarray(im)
# ---------------------------------------------------------------- 貼圖
def save(a,f,**k): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+f,**k)
def textures():
    n=4096;px=n/SIZE;f=lambda p:((p[0]-X0)*px,n-1-(p[1]-Z0)*px)
    yy,xx=np.mgrid[0:n,0:n];P=np.c_[(X0+(xx.ravel()+.5)/px),(Z0+(n-1-yy.ravel()+.5)/px)];s=sd(P).reshape(n,n)
    M=side((n,n),f);g1=gaussian_filter(rng.normal(0,1,(n//4,n//4)),6);g1=np.kron(g1/g1.std(),np.ones((4,4)));g0=rng.normal(0,1,(n,n))
    a=np.ones((n,n,3))*np.array((116,146,78.))+(g1*7+g0*7)[...,None]                       # 河濱草地
    w=(s<14)|(s<24)&(g1>.9);a[w]=(np.array((92,112,58.))+(g1*9+g0*11)[...,None])[w]           # 岸邊野草
    w=s<5.5+g1*1.2;a[w]=(np.array((112,102,84.))+(g1*8+g0*13)[...,None])[w]                  # 泥灘與拋石
    c=np.asarray(Image.open(T+'市區地面.png').convert('RGB').resize((42,42),3),float);c=np.tile(c,(n//42+1,n//42+1,1))[:n,:n]
    w=M>0;a[w]=c[w]
    w=(M==0)&(s>14)&(s<19)&(M==0);a[w]=(np.array((150,146,138.))+(g0*4)[...,None])[w]          # 自行車道
    w=(M==0)&((abs(s-14.3)<.25)|(abs(s-18.7)<.25)|(abs(s-16.5)<.2)&(np.floor((P[:,0]+P[:,1]*.4).reshape(n,n)/3)%2==0));a[w]=(226,224,214)
    im=Image.fromarray(np.clip(a,0,255).astype('uint8'));q=ImageDraw.Draw(im)
    for e in D:
        if e['t'].get('leisure')=='pitch' and len(e['g'])>3:
            g=[f(p) for p in e['g']];q.polygon(g,fill=(150,92,70) if 'basketball' in e['t'].get('sport','') else (98,136,84));q.line(g,fill=(232,232,224),width=2)
    KW=dict(primary=13,secondary=13,tertiary=9,residential=6.5,unclassified=6.5,service=4.5,living_street=5)
    RD=[e for e in D if e['t'].get('highway') in KW and e['t'].get('bridge')!='yes' and e['t'].get('tunnel')!='yes']
    for grow,col in((3,(158,154,146)),(0,(84,84,86))):
        for e in RD:
            w=KW[e['t']['highway']]+(grow if KW[e['t']['highway']]>5 else 0);g=[f(p) for p in e['g']];q.line(g,fill=col,width=max(2,int(w*px)),joint='curve')
    for e in RD:
        if KW[e['t']['highway']]<9: continue
        G=np.array(e['g']);S=np.r_[0,np.cumsum(np.hypot(*np.diff(G,axis=0).T))]
        for u in np.arange(0,S[-1]-4,10.): q.line([f((np.interp(v,S,G[:,0]),np.interp(v,S,G[:,1]))) for v in(u,u+4)],fill=(224,224,216),width=1)
    im.save(T+'河岸_地面.jpg',quality=86)
    # 承德橋單向四車道:11.6 公尺寬、9 公尺一節
    a=np.ones((256,512,3))*np.array((82,82,84.))+rng.normal(0,5,(256,512,1));k=512/11.6
    for x in(.25,11.35): a[:,int((x-.07)*k):int((x+.07)*k)]=(226,226,220)
    for x in(3.,5.8,8.6): a[:114,int((x-.06)*k):int((x+.06)*k)]=(222,222,214)
    save(a,'承德橋_路面.png')
    # 自行車道:4.4 公尺寬、6 公尺一節
    a=np.ones((192,256,3))*np.array((152,146,136.))+rng.normal(0,6,(192,256,1));a[:,8:14]=a[:,-14:-8]=(226,224,214);a[:86,125:131]=(226,206,120);save(a,'河岸_自行車道.png')
    # 欄杆:4 公尺一張,上下留透明
    g=Image.new('RGBA',(512,160),(96,100,100,0));q=ImageDraw.Draw(g)
    for y in(12,50,84,118): q.rectangle((0,y,511,y+(11 if y==12 else 6)),fill=(118,122,122,255))
    for x in(4,260): q.rectangle((x,12,x+13,155),fill=(84,88,90,255))
    g.save(T+'河岸_欄杆.png')
    # 蘆葦帶:8 公尺一張,左右可接續,上下留透明
    g=Image.new('RGBA',(1024,256),(104,116,62,0));q=ImageDraw.Draw(g);top=gaussian_filter(rng.normal(0,1,1024),40,mode='wrap');top/=abs(top).max()
    for i in range(1500):
        x=rng.uniform(0,1024);h=rng.uniform(95,175)+45*top[int(x)];b=rng.normal(0,14);v=rng.uniform(.62,1.15);c=tuple(int(o*v) for o in(108,122,64))+(255,)
        for o in(-1024,0,1024):
            q.line([(x+o,252),(x+o+b*.3,252-h*.55),(x+o+b,252-h)],fill=c,width=3+i%3)
            if i%9==0: q.ellipse((x+o+b-3,252-h-12,x+o+b+3,252-h+10),fill=(178,162,122,255))
    g.save(T+'河岸_蘆葦.png')
if '--tex' in sys.argv or not os.path.exists(T+'河岸_地面.jpg'): textures()
if '--tex' in sys.argv: sys.exit()
# ---------------------------------------------------------------- 物件
def beam(O,P,Q,w,h,tex,uv,ext=0.):
    """頂面中線由 P 到 Q 的長方塊"""
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);rx=math.atan2(d[1],H);n=np.array([-d[0]/H*math.sin(rx),math.cos(rx),-d[2]/H*math.sin(rx)]);c=(P+Q)/2-n*h
    O.append('building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f %s %s'%(*c,math.degrees(rx),math.degrees(math.atan2(d[0],d[2])),w,np.linalg.norm(d)+ext,h,L+tex,uv))
K='混凝土長面.jpg';RC=lambda l,h:'%.2f 0.3 0 2 %.2f %.2f'%(rng.random(),l/6,max(.3,h/8))
key=lambda l:(l.split()[0],next((w for w in l.split() if w.endswith(('.png','.jpg'))),''))
def write(f,head,O): open(f,'w',encoding='utf-8',newline='').write('\n'.join(head+sorted(O,key=key))+'\n')
class Line:
    def __init__(s,P): s.P=np.asarray(P,float);s.S=np.r_[0,np.cumsum(np.hypot(*np.diff(s.P,axis=0).T))]
    def at(s,u,o=0.):
        p=np.array([np.interp(u,s.S,s.P[:,k]) for k in(0,1)]);a,b=[np.array([np.interp(v,s.S,s.P[:,k]) for k in(0,1)]) for v in(max(0,u-4),min(s.S[-1],u+4))];t=(b-a)/np.hypot(*(b-a));return p+np.array((t[1],-t[0]))*o
def car(O,p,y,q,yq):
    d=p-np.array(q);ry=math.degrees(math.atan2(*d));tl=math.degrees(math.atan2(y-yq,np.hypot(*d)))   # 模型的車頭在 -z
    c=('白','黑','灰','銀','紅','黃')[rng.choice(6,p=(.28,.2,.2,.2,.05,.07))]
    O.append('flexroof %.2f %.2f %.2f %.2f %.1f 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png'%(p[0],y+.12,p[1],tl,ry,c));O.append('flexroof %.2f %.2f %.2f %.2f %.1f 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png'%(p[0],y+.98,p[1],tl,ry,c))
def bridge(ax,prof,org,span,abut,lanes,foot,cars):
    """左右兩座並行的梁橋;span 是橋墩的里程,abut 是兩端橋台里程(橋台外是填土引道),lanes 是單向路面寬"""
    O=[];A=Line(ax);y=lambda u:float(np.interp(u,*np.array(prof).T));o=np.array(org,float);tot=.35+lanes+.35+foot
    at=lambda u,off:A.at(u,off)-o
    st=np.unique(np.r_[np.arange(0,A.S[-1],12.),A.S,abut,[p[0] for p in prof if p[0]<A.S[-1]]]);st=st[np.r_[True,np.diff(st)>2]];st[-1]=A.S[-1]
    for a,b in zip(st,st[1:]):
        l=b-a;m=(a+b)/2;pq=lambda off,h=0.:((lambda p:(p[0],y(a)+h,p[1]))(at(a,off)),(lambda p:(p[0],y(b)+h,p[1]))(at(b,off)));B=lambda off,h,w,t,tex,uv,e=.1:beam(O,*pq(off,h),w,t,tex,uv,e)
        for s in(-1,1):
            c=.35+lanes/2;B(s*c,0,lanes,.12,'承德橋_路面.png','0 0 0 2 4 %.2f'%(3*l/9),.05)
            B(s*(tot/2+.05),-.12,tot-.1,.38,K,RC(l,.4))
            if foot: B(s*(tot-foot/2),.16,foot,.3,'廣場磚.png','0 0 0 2 %.2f %.2f'%(4*foot/4,3*l/4));B(s*(tot-foot-.18),.85,.3,1.,'高架護欄.png','0 0 0 2 %.2f 3'%l)
            B(s*(tot-.05),.16+1.1 if foot else .95,.06 if foot else .3,1.12 if foot else 1.1,'河岸_欄杆.png' if foot else '高架護欄.png','0 0 0 2 %.2f 3'%l);B(s*(tot+.02),.14,.22,.75,'高架護欄.png','0 0 0 2 %.2f 1'%l)
            if abut[0]<=m<=abut[1]: B(s*(tot/2-.3),-.5,tot*.52,1.7,K,RC(l,1.7),.02)
            else: B(s*(tot/2+.05),-.45,tot-.2,max(1.,y(m)+1.),K,RC(l,3),.02)
        B(0,.85,.45,1.,'高架護欄.png','0 0 0 2 %.2f 3'%l)
    for u in span:
        for s in(-1,1):
            p=at(u,s*(tot/2-.3));q=at(u+1,s*(tot/2-.3))-p;ry=math.degrees(math.atan2(*q));h=y(u)-2.2
            O.append('building %.2f -7 %.2f 0 %.2f 0 %.2f 2.4 %.2f %s%s 0.2 0.1 0 2 1.4 1.2'%(*p,ry,tot*.4,h+6.1,L,K));O.append('building %.2f %.2f %.2f 0 %.2f 0 %.2f 2.8 .95 %s%s 0.5 0.4 0 2 2 0.4'%(p[0],h-.95,p[1],ry,tot*.62,L,K))
    for u in abut:
        for s in(-1,1): p=at(u,s*tot/2);q=at(min(u+1,A.S[-1]),s*tot/2)-p;O.append('building %.2f -2 %.2f 0 %.2f 0 %.2f 1.6 %.2f %s%s 0.4 0.1 0 2 2 0.8'%(*p,math.degrees(math.atan2(*q)),tot,y(u)+1.55,L,K))
    for u in np.arange(14,A.S[-1]-6,30.):                              # 中央分隔島雙臂路燈
        p=at(u,0);O.append('cylinder %.2f %.2f %.2f 0 0 0 .1 9 沿線/素面.png 0 0 0 2 1 4'%(p[0],y(u)+.6,p[1]))
        a,b=at(u,-2.6),at(u,2.6);beam(O,(a[0],y(u)+9.7,a[1]),(b[0],y(u)+9.7,b[1]),.16,.14,'素面.png','0 0 0 2 1 1')
    for s in(-1,1):                                                    # 靠右行駛
        for k in range(4 if cars else 0):
            u=rng.uniform(4,40)
            while u<A.S[-1]-5:
                w=.35+(k+.5)*lanes/4;p,q=at(u,s*w),at(u+2*DRV*s,s*w);car(O,p,y(u),q,y(u+2*DRV*s));u+=rng.uniform(16,85)
    return O
DRV=-1                                                                 # 靠右行駛:at 的 +o 在里程增加方向的左側,所以那一側的車往里程減少方向開
ORG=(-296.,1330.);TOT=Line(AX).S[-1]
O1=bridge(AX,[(a*TOT/555,h) for a,h in DECK],ORG,[165,200,235,270,305,340,372],(128,405),11.6,2.4,True)
write('承德橋.txt',['#承德橋(獨立子場景,世界方位,原點在河中央),由 tools/scene_gen/kl.py 產生','#中線依 OSM(© OpenStreetMap contributors,ODbL);橋面高度、橋墩、欄杆、路燈與車輛是示意'],O1)
# ---- 既有檔案:河道裡的舊河面與綠帶移除,地面與牆讓開(重跑時已處理過的不會再變)
def edit(f,fn):
    raw=open(f,encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';out=[]
    for l in raw.split(NL):
        v=fn(l,l.split())
        if v is not None: out.append(v)
    new=NL.join(out)
    if new!=raw: open(f,'w',encoding='utf-8',newline='').write(new);print('  更新',f)
def old(l,t):
    if t and t[0]=='building' and t[2]=='-11.747': return None
    if l in('#河濱綠地(高灘地)','#兩岸(方基以外的部分)'): return None
    if l=='#基隆河': return '#基隆河:河面、河岸與橋在 基隆河沿岸.txt、承德橋.txt(tools/scene_gen/kl.py)'
    if l.startswith('building -386.691 -10.047 1168.232'): return None
    if l.startswith('building -531.131 -10.047 1467.268'):             # 北岸地面縮到堤防為止
        r=math.radians(float(t[5]));m=15.5;return l.replace('-531.131','%.3f'%(-531.131+m*math.sin(r))).replace('1467.268','%.3f'%(1467.268+m*math.cos(r))).replace('380.363','%.3f'%(380.363-2*m))
    if l.startswith('building -311.90 0 1175.05'):                     # 南岸防洪牆停在承德橋東側
        r=math.radians(17.36);n=112.;c=(n-170.94)/2;return l.replace('-311.90','%.2f'%(-311.9+c*math.cos(r))).replace('1175.05','%.2f'%(1175.05+c*math.sin(r))).replace('170.94','%.2f'%n).replace('28.32','18.55')
    return l
edit('沿線_民權西路至劍潭_校正.txt',old)
hw=np.array((math.cos(math.radians(19.06)),math.sin(math.radians(19.06))))
def pier(l,t):                                                         # 高速公路橋墩落在承德橋上的,沿高速公路方向移開
    if not(t and t[0] in('building','cylinder') and t[2]=='-11.3'): return l
    p=np.array((float(t[1]),float(t[3])))
    if dseg(p,AX)[0]>=18.5: return l
    c=min((p+hw*k for k in np.arange(-30,30.5,.5) if dseg(p+hw*k,AX)[0]>=18.6),key=lambda q:np.hypot(*(q-p)));t[1],t[3]='%.3f'%c[0],'%.3f'%c[1];print('  橋墩移動',p,c);return ' '.join(t)
edit('高速公路_圓山_校正.txt',pier)
edit('沿線_劍潭至北投_校正.txt',lambda l,t:l.replace('building -247.372','building -254.372') if l.startswith('building -247.372') and '1064.137' in l else l)
edit('地形_劍潭山.txt',lambda l,t:l.replace('0 0 0 920 440 1 ','0 0 0 920 440 9.7 ') if l.startswith('building -1445 -11.75') else l)
def foot(t):                                                           # 方塊平面上的取樣點
    x,z,ry,w,d=[float(t[i]) for i in(1,3,5,7,8)];c,k=math.cos(math.radians(ry)),math.sin(math.radians(ry))
    return [(x+u*w*c+v*d*k,z-u*w*k+v*d*c) for u in(-.5,-.25,0,.25,.5) for v in(-.5,-.25,0,.25,.5)]
def near(l,t):                                                         # 高架橋下的草地與灌木:伸進河岸坡的移除
    if not t or t[0] not in('building','tree') or float(t[2])>1.5: return l
    p=(float(t[1]),float(t[3]))
    if not 1150<p[1]<1350 or not -520<p[0]<-340: return l
    return None if sd(foot(t) if t[0]=='building' else p).min()<24 else l
edit('近軌_民權西路至淡水_校正.txt',near)
edit('房屋_圓山站.txt',lambda l,t:None if t and t[0]=='building' and t[7:9]==['40','40'] and float(t[1])<-540 and float(t[3])>780 and sd(foot(t)).min()<1 else l)
def lawn(l,t):                                                         # 公園草地縮到河岸坡頂
    if not t or t[0]!='building' or float(t[7])<100 or float(t[3])<780: return l
    x,z,w=float(t[1]),float(t[3]),float(t[7]);a,b=x-w/2,x+w/2;q=a
    while sd([(q,z-7),(q,z),(q,z+7)]).min()<13: q+=1
    if q==a: return l
    t[1],t[7]='%.3f'%((q+b)/2),'%.3f'%(b-q);return ' '.join(t)
edit('圓山兒童樂園_草地.txt',lawn)
# ---- 高度格
from terrain import load_grid
YF='地形_劍潭山_高度.txt';yc,YH=load_grid(YF);yx,yz=-1900,1000
gx,gz=np.meshgrid(yx+np.arange(YH.shape[1])*yc,yz+np.arange(YH.shape[0])*yc);cut=(gx>X0+20)&(sd(np.c_[gx.ravel(),gz.ravel()]).reshape(gx.shape)<16)&np.isfinite(YH)
if cut.any():
    YH[cut]=np.nan;h=open(YF,encoding='utf-8').readline().rstrip('\n');open(YF,'w',encoding='utf-8',newline='').write('\n'.join([h,'%g'%yc]+[' '.join('-' if np.isnan(v) else '%.2f'%v for v in r) for r in YH])+'\n');print('  劍潭山地形讓開河道',cut.sum(),'格')
C=8.;X=np.arange(X0,X1+1,C);Z=np.arange(Z0,Z1+1,C);GX,GZ=np.meshgrid(X,Z);GP=np.c_[GX.ravel(),GZ.ravel()];s=sd(GP).reshape(GX.shape)
f=lambda p:((p[0]-X0)/C,(p[1]-Z0)/C);M=side((len(X),len(Z)),f)
top=np.where((GZ<1190)&(GX<-335),.85,-.28);top=np.where((M==0)&(top<0),-.4,top)
H=np.where(s<8,WATER+.16*s,np.interp(s,[8,15],[0,1])*(top-(WATER+1.28))+WATER+1.28)
i=np.clip(((GX-yx)/yc).astype(int),0,YH.shape[1]-2);j=np.clip(((GZ-yz)/yc).astype(int),0,YH.shape[0]-2);F=np.isfinite(YH)
yok=(GX>yx)&(GX<yx+yc*(YH.shape[1]-1))&(GZ>yz)&F[j,i]&F[j+1,i]&F[j,i+1]&F[j+1,i+1]
road=dseg(GP,[(-402,1595),(-470,1740),(-520,1850),(-560,1950)]).reshape(GX.shape)<55
north=GZ>1300-.55*(GX+440)
keep=(s>-13)&((s<np.where(north,np.where(GX>-340,560,230),np.where(GX>-330,170,95)))|road&(GZ>1500))&~(binary_erosion(yok,iterations=2)&(s>32))
HH=np.where(keep,H,np.nan);HF='基隆河沿岸_高度.txt'
open(HF,'w',encoding='utf-8',newline='').write('\n'.join(['#基隆河沿岸高度(公尺),由 tools/scene_gen/kl.py 產生','%g'%C]+[' '.join('-' if np.isnan(v) else '%.2f'%v for v in r) for r in HH])+'\n')
hgt=lambda p:float(bil(H,p,X0,Z0,C)[0])
# ---- 河面:只鋪河道,邊緣藏在河岸坡下
O=[];WM=SD<13
for z in range(0,gh,20):
    r=WM[z:z+20].any(0);e=np.flatnonzero(np.diff(np.r_[0,r.astype(int),0]))
    for a,b in zip(e[::2],e[1::2]):
        w,h=(b-a)*R,min(20,gh-z)*R;O.append('building %.1f -11.747 %.1f 0 0 0 %.1f %.1f 9.7 沿線/河水.png %.3f %.3f 0 2 %.3f %.3f'%(X0+(a+b)/2*R,Z0+z*R+h/2,w,h,((X0+a*R)/20.8)%1,((Z0+z*R)/20.8)%1,4*w/20.8,3*h/20.8))
# ---- 堤防
def wall(P,topy):
    A=Line(P);u=0
    while u<A.S[-1]-1:
        v=min(u+20,A.S[-1]);a,b=A.at(u),A.at(v)
        if dseg((a+b)/2,AX)[0]>17: beam(O,(a[0],topy,a[1]),(b[0],topy,b[1]),.7,topy+.8,'混凝土長面.jpg',RC(20,5),.3)
        u=v
wall(WN,4.6);wall(WS,4.6)
# ---- 沿河岸線的欄杆、路燈、蘆葦、樹
def contours(v):
    """等距線(marching squares),返回各條折線的世界座標"""
    A=SD-v;nxt={}
    s_=A>0;c=s_[:-1,:-1]*1+s_[:-1,1:]*2+s_[1:,1:]*4+s_[1:,:-1]*8
    seg={1:'LB',2:'BR',3:'LR',4:'RT',6:'BT',7:'LT',8:'TL',9:'TB',11:'TR',12:'RL',13:'RB',14:'BL',5:'LB',10:'BR'}
    for j,i in np.argwhere((c>0)&(c<15)):
        k=[{'B':(j,i,0),'T':(j+1,i,0),'L':(j,i,1),'R':(j,i+1,1)}[q] for q in seg[c[j,i]]];nxt[k[0]]=k[1]
    def pt(k):
        j,i,o=k;q=A[j,i];r=A[j+1,i] if o else A[j,i+1];t=q/(q-r);return X0+R*(i+.5+(0 if o else t)),Z0+R*(j+.5+(t if o else 0))
    out=[];ends=set(nxt.values());todo=set(nxt)
    for k0 in [k for k in nxt if k not in ends]+list(nxt):
        if k0 not in todo: continue
        q=[k0];k=k0
        while k in todo: todo.discard(k);k=nxt[k];q.append(k)
        if len(q)>30: out.append(np.array([pt(k) for k in q])[::3])
    return out
MS=side((gw,gh),lambda p:((p[0]-X0)/R,(p[1]-Z0)/R));city=lambda p:MS[int(np.clip((p[1]-Z0)/R,0,gh-1)),int(np.clip((p[0]-X0)/R,0,gw-1))]>0
inr=lambda p:-840<p[0]<520 and 800<p[1]<2110
free=lambda p,m=0:dseg(p,AX)[0]>17+m and dseg(p,RAIL)[0]>9+m
cnt=dict(欄杆=0,路燈=0,蘆葦=0,樹=0,房屋=0)
for q in contours(12.5):
    A=Line(q)
    for u in np.arange(0,A.S[-1]-12,12.):
        a,b=A.at(u),A.at(u+12)
        if inr(a) and inr(b) and not city(a): beam(O,(a[0],hgt(a)+1.15,a[1]),(b[0],hgt(b)+1.15,b[1]),.05,1.2,'河岸_欄杆.png','0 0 0 2 12 3');cnt['欄杆']+=1
for q in contours(16.5):
    A=Line(q)
    for u in np.arange(0,A.S[-1]-9,9.):
        a,b=A.at(u),A.at(u+9)
        if inr(a) and inr(b) and not city(a) and not city(b): k=max(hgt(a),hgt(b),hgt((a+b)/2));beam(O,(a[0],k+.06+.01*(int(u/9)%2),a[1]),(b[0],k+.06+.01*(int(u/9)%2),b[1]),4.4,.5,'河岸_自行車道.png','0 0 0 2 4 4.5',.5);cnt['車道']=cnt.get('車道',0)+1
for q in contours(20.5):
    A=Line(q)
    for u in np.arange(10,A.S[-1],36.):
        p=A.at(u)
        if inr(p) and free(p,2) and not city(p):
            y=hgt(p);O.append('cylinder %.2f %.2f %.2f 0 0 0 .08 6.5 沿線/素面.png 0 0 0 2 1 4'%(p[0],y,p[1]));t=A.at(min(u+1,A.S[-1]))-p;O.append('building %.2f %.2f %.2f 0 %.1f 0 1.5 .3 .12 沿線/素面.png 0 0 0 2 1 1'%(p[0],y+6.5,p[1],math.degrees(math.atan2(*t))));cnt['路燈']+=1
for v,st in((3.2,8.),(6.,8.),(9.,8.)):
    for q in contours(v):
        A=Line(q)
        for u in np.arange(0,A.S[-1]-st,st):
            p,p2=A.at(u,rng.uniform(-1.3,1.3)),A.at(u+st,rng.uniform(-1.3,1.3));m=(p+p2)/2;h=1.9+.5*math.sin(u/29.+v)+rng.uniform(-.2,.2)
            if inr(m) and dseg(m,AX)[0]>19 and dseg(m,RAIL)[0]>8 and math.sin(u/47.+v)+math.sin(u/19.)>-1.1: beam(O,(p[0],hgt(p)+h,p[1]),(p2[0],hgt(p2)+h,p2[1]),.01,h+.25,'河岸_蘆葦.png','%.2f 0 0 2 4 3'%rng.random(),.3);cnt['蘆葦']+=1
TR=[]
for _ in range(9000):
    p=np.array((rng.uniform(-830,510),rng.uniform(800,2100)));k=sd(p)[0]
    if not 23<k<75 or city(p) or not free(p,4) or p[1]<1190 and p[0]<-470 or rng.random()>.45 or not np.isfinite(HH[int(round((p[1]-Z0)/C)),int(round((p[0]-X0)/C))]): continue
    if dseg(p,WN)[0]<4 or dseg(p,WS)[0]<4 or any(abs(p[0]-a)<13 and abs(p[1]-b)<13 for a,b in TR) or -690<p[0]<-60 and dseg(p,[(-687,1058),(-395,1177),(-60,1291)])[0]<24: continue
    if any(e['t'].get('leisure')=='pitch' and dseg(p,e['g'])[0]<14 for e in D): continue
    TR.append(p);O.append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png'%(p[0],hgt(p)-.1,p[1],rng.uniform(5,8.5)));cnt['樹']+=1
# ---- 北岸房屋(承德橋以西)
for e in D:
    if not e['t'].get('building') or len(e['g'])<4: continue
    P=np.array(e['g']);c=P.mean(0);k=sd(c)[0]
    if not(-335<c[0]<480 and c[1]<2090) or city(c)==0 or MS[int((c[1]-Z0)/R),int((c[0]-X0)/R)]!=1 or not 0<k<170: continue
    m=min_area_rect([tuple(p) for p in P[:-1]])
    if m is None or min(m[2:4])<3 or m[2]*m[3]<35 or dseg(c,AX)[0]<17+min(m[2:4])/2 or dseg(c,WN)[0]<min(m[2:4])/2+2: continue
    v=zlib.crc32(str(e['id']).encode())
    try: n=round(float(e['t']['building:levels']))
    except Exception: n=4+(v%5==0) if m[2]*m[3]<900 else 5
    x,z,w,dd=m[:4];ry=-m[4]%360;fc=facade(w,dd,n*3.3,str(v%7)).rsplit(' ',1)[0]
    O.append('building %.1f -0.6 %.1f 0 %.1f 0 %.1f %.1f %.2f %s %d'%(x,z,ry,w,dd,n*3.3+.6,fc,3*n));O.append('building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f .8 沿線/屋頂.png 0 0 0 2 4 3'%(x,n*3.3,z,ry,w,dd));cnt['房屋']+=1
    if v%3==0 and min(w,dd)>4: O.append('building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f 2.6 沿線/鐵皮.png 0 0 0 2 4 3'%(x,n*3.3+.8,z,ry,w*.8,dd*.5))
# ---- 明治橋(mj.py)的位置讓開:橋軸附近的蘆葦與路燈移除
MJ=[(-590.5,765),(-598.5,805),(-605.8,840),(-618,862.5),(-644.8,889),(-744.9,955.8),(-763.5,972),(-771.5,994),(-773,1022),(-770,1050)]
def clear(l):
    t=l.split();return not((t[0]=='cylinder' or '蘆葦' in l or t[0]=='tree' or '素面' in l) and dseg((float(t[1]),float(t[3])),MJ)[0]<(13.5 if '蘆葦' in l else 11))
O=[l for l in O if clear(l)]
write('基隆河沿岸.txt',['#基隆河沿岸(圓山到劍潭):河面、河岸、河濱公園、堤防、北岸房屋(世界座標子場景),由 tools/scene_gen/kl.py 產生','#資料來源: © OpenStreetMap contributors (ODbL);堤防高度、欄杆、路燈、樹、蘆葦與未標樓層的房屋是示意','terrain %s %g 0 %g 沿線/河岸_地面.jpg %g'%(HF,X0,Z0,SIZE)],O)
print(cnt,'承德橋',len(O1),'沿岸',len(O),'地形格',int(keep.sum()))
A0='25.0657556 121.5181223';ANCHOR='import 高速公路_圓山_校正.txt '+A0
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n'
Q=[l for l in raw.split(NL) if not l.startswith(('#基隆河沿岸與承德橋','import 承德橋.txt','import 基隆河沿岸.txt'))];i=Q.index(ANCHOR)
Q[i+1:i+1]=['#基隆河沿岸與承德橋(tools/scene_gen/kl.py;承德橋位置要和 ORG 相同)','import 基隆河沿岸.txt '+A0,'import 承德橋.txt %g 0 %g 0'%ORG];new=NL.join(Q)
if new!=raw: open('scene.txt','w',encoding='utf-8',newline='').write(new)
