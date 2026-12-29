"""圓山站旁的花博公園圓山園區,以及北側的圓山。

輸出:
  花博爭豔館.txt、花博農民市集.txt、花博流行館.txt  獨立場景,原點在建物中心的地面,座標軸與世界座標平行
  圓山公園.txt                                  世界座標:草地與鋪面、山坡、集食行樂、涼亭與小屋、植生牆、路燈、樹
  圓山公園_高度.txt、地形_圓山_高度.txt          高度格檔;textures/沿線/花博_*  貼圖
平面輪廓、草地、步道、樹列取自 yp.json(OSM),山高取自 yp_dem.json(NASA SRTM)與 yp_contour.json(國土測繪中心等高線);
外觀依實景照片,建物高度、柱位、路燈、長椅、花圃與大部分樹的位置是示意。參數 --tex 只重畫貼圖。
先跑 yh.py(公園範圍內的房屋由本程式負責),再跑本程式、park.py(樹抬到坡面)、near.py。
"""
import json,math,os,sys;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from park import Out                                           # 載入時會切到專案根目錄
from osm_buildings import latlon_to_en,min_area_rect
T='textures/沿線/';P_='沿線/花博_';rng=np.random.default_rng(77)
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
E={e['id']:e for e in json.load(open(SP+'/yp.json',encoding='utf-8'))}
def geo(i):
    e=E[i] if isinstance(i,int) else i;p=np.array([W(*q) for q in e['g']]);return p[:-1] if len(p)>2 and np.hypot(*(p[0]-p[-1]))<.05 else p
STADIUM,MARKET,MAJI,FASHION,TENT=25203288,301053224,467739829,243427615,1001730496
PARK,SOUTH,NATURE,SQUARE=60793441,764011467,183801913,300674610
OX,OZ,SIZE=-575.,300.,480.                                    # 手繪地面圖的左下角與邊長
def signed(P,poly):
    """點到多邊形邊界的距離,內部為正"""
    P=np.atleast_2d(np.asarray(P,float));a=np.asarray(poly,float);b=np.roll(a,-1,0);d=np.full(len(P),1e9);c=np.zeros(len(P),bool)
    for p,q in zip(a,b):
        v=q-p;t=np.clip(((P-p)@v)/max(v@v,1e-9),0,1);d=np.minimum(d,np.hypot(*(P-p-t[:,None]*v).T))
        if p[1]!=q[1]: k=(p[1]>P[:,1])!=(q[1]>P[:,1]);c^=k&(P[:,0]<p[0]+(P[:,1]-p[1])/(q[1]-p[1])*(q[0]-p[0]))
    return np.where(c,d,-d)
ease=lambda v,a,b:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(v,float)-a)/(b-a),0,1))
GRASS=[e for e in E.values() if e['t'].get('landuse')=='grass']
FOOT=[e for e in E.values() if e['t'].get('highway') in('footway','path','pedestrian','cycleway','service') and e['t'].get('bridge')!='yes' and e['t'].get('tunnel')!='yes']

# ---------------------------------------------------------------- 貼圖
def noise(h,w,s=0): 
    n=rng.normal(0,1,(h,w));n=gaussian_filter(n,s,mode='wrap') if s else n;return (n/n.std())[...,None]
def save(a,name,**k): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(T+'花博_'+name,**k)
def ground():
    """整座公園的地面畫成一張圖:鋪面、草地、步道、花圃"""
    N=4096;px=lambda P:[((x-OX)/SIZE*N,(1-(z-OZ)/SIZE)*N) for x,z in P];M=Image.new('L',(N,N),0);d=ImageDraw.Draw(M)
    # 0 草地 50 公園外緣(與市區地面同色) 100 鋪面 160 步道 200+ 花
    M.paste(50,(0,0,N,N));d.polygon(px(geo(PARK)),fill=0);d.polygon(px(geo(SOUTH)),fill=100);d.polygon(px(geo(SQUARE)),fill=100)
    for e in GRASS: d.polygon(px(geo(e)),fill=0)
    for e in FOOT:
        p=px(geo(e));w=int((4.5 if e['t']['highway'] in('pedestrian','service') else 3.)/SIZE*N);d.line(p,fill=160,width=w,joint='curve')
        for x,y in p: d.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=160)
    for i in(300674631,301053226,301053222):                   # 沿草地邊緣的花圃(示意)
        g=geo(i);c=g.mean(0)
        for k in range(len(g)):
            a,b=g[k],g[(k+1)%len(g)];L=np.hypot(*(b-a))
            if k%7<3 and L>1: q=[a+(c-a)*.05,b+(c-b)*.05,b+(c-b)*.11,a+(c-a)*.11];d.polygon(px(q),fill=200+(k//7)%4*10)
    m=np.array(M.resize((2048,2048),Image.NEAREST));n1,n2,n3=noise(2048,2048),noise(2048,2048,3),noise(2048,2048,40)
    a=np.array((104,142,66.))+n1*7+n2*5+n3*7
    y,x=np.mgrid[0:2048,0:2048];t=((x//5+(y//5)*3)%7)[...,None]    # 約 1.2 公尺見方的石板,深淺交錯
    pave=np.array((172,170,163.))+(t-3)*4.5+n1*4+n3*4;pave[(x%5==0)|(y%5==0)]*=.86
    path=np.array((190,182,166.))+n1*6+n2*4;edge=np.array((112,108,104.))+n1*5+n2*5+n3*4;a=np.where((m==50)[...,None],edge,a);a=np.where((m==100)[...,None],pave,a);a=np.where((m==160)[...,None],path,a)
    for k,c in enumerate(((206,62,84),(232,186,60),(168,96,176),(236,236,226))):
        f=(m==200+10*k)&(rng.random(m.shape)<.72);a[f]=np.array(c)+rng.normal(0,14,(f.sum(),1))
    save(a,'地面.jpg',quality=86)
def textures():
    ground()
    # 看台外牆:8 公尺一張;乳白混凝土、橫向線腳、下方開口
    a=np.ones((256,256,3))*np.array((222,217,202.))+noise(256,256)*3+noise(256,256,14)*4;a[:16]*=1.05;a[16:20]*=.7;a[92:98]*=.8
    a[128:214,18:112]=(74,76,74);a[128:214,146:240]=(74,76,74);a[128:134]*=.8;save(a,'看台牆.png')
    im=Image.new('RGBA',(256,64),(0,0,0,0));d=ImageDraw.Draw(im);c=(236,233,222,255);s=(196,192,180,255)
    d.rectangle((0,16,255,25),fill=c);d.rectangle((0,50,255,60),fill=c);[d.rectangle((x,25,x+5,50),fill=s) for x in range(4,256,14)]
    for x in(0,128): d.rectangle((x+2,6,x+16,60),fill=c);d.ellipse((x+3,1,x+15,12),fill=c)
    im.save(T+'花博_欄杆.png')
    # 植生牆
    g=np.array((62,88,44.))+noise(256,512,2)*15+noise(256,512,9)*13+noise(256,512)*8;save(g,'植生牆.png')
    G=Image.fromarray(np.clip(g,0,255).astype('uint8'));d=ImageDraw.Draw(G);F=lambda f,z:ImageFont.truetype('C:/Windows/Fonts/'+f,z)
    for k,c in enumerate(((240,120,140),(236,70,60),(60,130,210),(40,150,110),(246,190,170))):
        t=k*2*math.pi/5;x,y=92+34*math.sin(t),112-34*math.cos(t);d.ellipse((x-19,y-19,x+19,y+19),fill=c);x,y=x+14*math.cos(t),y+14*math.sin(t);d.ellipse((x-9,y-9,x+9,y+9),fill=(66,90,46))
    d.text((166,56),'花博公園',font=F('msjhbd.ttc',76),fill=(240,240,234));d.text((170,152),'TAIPEI EXPO PARK',font=F('arialbd.ttf',34),fill=(240,240,234));G.save(T+'花博_植生牆字.png')
    # 農民市集:屋面(灰綠金屬板)與屋底(格子樑、三角天窗)
    a=np.ones((256,256,3))*np.array((176,186,176.))+noise(256,256,10)*4;a[:,::32]*=.84;a[::128]*=.88;save(a,'市集屋面.png')
    g=Image.new('RGB',(512,512),(186,192,172));d=ImageDraw.Draw(g)
    for k in range(0,512,128): d.rectangle((k,0,k+9,511),fill=(214,218,196));d.rectangle((0,k,511,k+9),fill=(214,218,196))
    for k in(0,256): d.line((0,k,256,k+256),fill=(220,224,204),width=10);d.line((256,k+256,511,k),fill=(220,224,204),width=10)
    d.polygon([(150,150),(236,236),(150,236)],fill=(244,247,246));d.polygon([(410,300),(410,372),(338,372)],fill=(244,247,246));g.save(T+'花博_市集屋底.png')
    # 流行館:金色菱格金屬網;底層玻璃;白色屋面
    a=np.ones((256,256,3))*np.array((96,78,48.));y,x=np.mgrid[0:256,0:256];k=(abs((x+y)%32-16)<6)|(abs((x-y)%32-16)<6);a[k]=(196,166,108);a+=noise(256,256)*5;a[::64]*=.8;save(a,'金格柵.png')
    a=np.ones((128,256,3))*np.array((62,76,82.))+noise(128,256,20)*6;a[:,::32]=(190,190,184);a[:8]=(200,198,190);a[60:63]=(150,152,150);save(a,'玻璃.png')
    a=np.ones((256,256,3))*np.array((226,226,220.))+noise(256,256,12)*4;a[:,::42]*=.86;save(a,'白屋面.png')
    # 大帳篷側面:白布與拱窗
    g=Image.new('RGB',(256,256),(238,239,238));d=ImageDraw.Draw(g)
    for x in(28,156): d.pieslice((x,70,x+72,142),180,360,fill=(58,66,68));d.rectangle((x,106,x+72,214),fill=(58,66,68));[d.line((x+q,74,x+q,214),fill=(226,226,224),width=4) for q in(24,48)];[d.line((x,q,x+72,q),fill=(226,226,224),width=4) for q in(108,142,178)]
    d.line((0,0,0,255),fill=(200,202,202),width=5);g.save(T+'花博_帳篷.png')
    # 貨櫃商店:四種顏色,前方開口
    g=Image.new('RGB',(512,128));d=ImageDraw.Draw(g)
    for k,c in enumerate(((186,64,48),(52,110,140),(214,164,56),(74,120,82))):
        x=k*128;d.rectangle((x,0,x+127,127),fill=c);[d.line((x+q,0,x+q,127),fill=tuple(int(v*.88) for v in c),width=2) for q in range(4,128,8)]
        d.rectangle((x+14,44,x+113,104),fill=(66,56,46));d.rectangle((x+14,34,x+113,46),fill=(240,236,222));d.rectangle((x+14,86,x+113,104),fill=(156,118,78))
    g.save(T+'花博_貨櫃.png')
    # 足球場記分板:綠色板面、左側時鐘、熄滅的顯示幕
    g=Image.new('RGB',(1024,384),(34,150,96));d=ImageDraw.Draw(g)
    for y in range(0,384,24): d.line((0,y,1023,y),fill=(29,134,85),width=2)
    for r in((350,96,890,158),(410,222,590,254),(650,222,830,254),(476,296,528,334),(712,296,764,334)): d.rectangle(r,fill=(24,34,32))
    for k in range(12): t=k*math.pi/6;x,y=165+76*math.sin(t),165-76*math.cos(t);d.ellipse((x-6,y-6,x+6,y+6),fill=(226,232,222))
    for t,r,w in((3.42,64,7),(4.0+3.2,42,10)): d.line((165,165,165+r*math.sin(t),165-r*math.cos(t)),fill=(240,242,236),width=w)
    g.save(T+'花博_記分板.png')
if __name__!='__main__': sys.exit('請直接執行')
textures()
if '--tex' in sys.argv: sys.exit()

# ---------------------------------------------------------------- 共用
tx=lambda n,us=4,vs=3,u=0,v=0:'%s%s 0%s 0%s 0 2 %.3f %.3f'%(P_,n,('%.3f'%u).lstrip('0') if u else '',('%.3f'%v).lstrip('0') if v else '',us,vs)
def deg(a,b): return math.degrees(math.atan2(-(b-a)[1],(b-a)[0]))       # 寬度方向沿 a→b 的 ry
def write(name,O,head):
    # 同一種指令、同一張貼圖排在一起,桌面版才能合併繪製
    kind=lambda l:(('terrain','building','flexroof','cylinder','tree').index(l.split()[0]),next((w for w in l.split() if w.endswith(('.png','.jpg'))),''))
    O=sorted((l for l in O if l and l[0]!='#'),key=kind)
    with open(name,'w',encoding='utf-8',newline='\n') as f: f.write('\n'.join(['#%s,由 tools/scene_gen/yp.py 產生'%head,'#平面輪廓: © OpenStreetMap contributors (ODbL);外觀依照片,高度與細部是示意']+list(O))+'\n')
    print(name,len(O))
def ring(O,p,y,h,th,tex,us=8.,vs=None,inset=0.,ext=.0):
    """沿封閉輪廓立一圈牆;us 是貼圖一張的寬度(公尺)"""
    c=p.mean(0)
    for a,b in zip(p,np.roll(p,-1,0)):
        L=np.hypot(*(b-a))
        if L<.2: continue
        n=np.array([-(b-a)[1],(b-a)[0]])/L;m=(a+b)/2;n=n if n@(c-m)>0 else -n;m=m+n*(th/2+inset)
        O.box(m[0],y,m[1],L+ext,th,h,tx(tex,4*L/us,3 if vs is None else 3*h/vs),0,deg(a,b))
def strips(O,p,y,h,tex,ry,step=3.,us=8.):
    """把多邊形填成平行於 ry 方向的長條(屋面、樓板)"""
    r=math.radians(ry);u=np.array([math.cos(r),-math.sin(r)]);v=np.array([math.sin(r),math.cos(r)]);A,B=p@u,p@v;n=max(1,round((B.max()-B.min())/step));st=(B.max()-B.min())/n
    for i in range(n):
        m=B.min()+(i+.5)*st;X=sorted(a0+(m-b0)/(b1-b0)*(a1-a0) for a0,b0,a1,b1 in zip(A,B,np.roll(A,-1),np.roll(B,-1)) if (b0>m)!=(b1>m))
        for lo,hi in zip(X[::2],X[1::2]):
            if hi-lo>.8: c=u*(lo+hi)/2+v*m;O.box(c[0],y,c[1],hi-lo,st+.02,h,tx(tex,4*(hi-lo)/us,3*st/us),0,ry)
def smooth(p,step):
    """沿封閉輪廓等距取點"""
    q=np.r_[p,p[:1]];S=np.r_[0,np.cumsum(np.hypot(*np.diff(q,axis=0).T))];t=np.linspace(0,S[-1],max(8,round(S[-1]/step)),endpoint=False);return np.c_[np.interp(t,S,q[:,0]),np.interp(t,S,q[:,1])]
def shrink(p,d):
    """輪廓向內縮 d 公尺(凸形輪廓適用)"""
    a=np.roll(p,1,0);b=np.roll(p,-1,0);t=b-a;t/=np.hypot(*t.T)[:,None];n=np.c_[-t[:,1],t[:,0]];n=n if ((p.mean(0)-p)*n).sum()>0 else -n;return p+n*d

# ---------------------------------------------------------------- 爭豔館
def stadium():
    w=geo(STADIUM);C=np.round((w.min(0)+w.max(0))/2,1);p=w-C;O=Out();H=8.6;RY=2.9
    s=smooth(p,8.);O.append('#看台外牆、頂面平台、欄杆、內側階梯');ring(O,s,-.3,H+.3,.6,'看台牆.png',8.,ext=.2)
    q=shrink(s,6.);k=shrink(s,13.)
    for a0,b0,a1,b1 in zip(s,np.roll(s,-1,0),q,np.roll(q,-1,0)): # 平台:每段一塊,寬度取外側
        m=(a0+b0+a1+b1)/4;O.box(m[0],H-.35,m[1],np.hypot(*(b0-a0))+.25,6.6,.35,'沿線/混凝土長面.jpg 0.2 0.3 0 2 2 1.5',0,deg(a0,b0))
    ring(O,s,H,1.25,.02,'欄杆.png',8.,inset=.3)
    for r,y in((7.5,H-1.7),(10.,H-3.),(12.5,H-4.3)):
        t=shrink(s,r)
        for a,b in zip(t,np.roll(t,-1,0)): m=(a+b)/2;O.box(m[0],0,m[1],np.hypot(*(b-a))+.4,2.7,y,'沿線/混凝土長面.jpg 0.4 0.1 0 2 2 1',0,deg(a,b))
    O.append('#旗桿')
    for x,z in smooth(shrink(p,-1.6),5.2): O.append('cylinder %.2f 0 %.2f 0 0 0 0.07 14.5'%(x,z))
    loc=lambda x,z:(x-C[0],z-C[1])
    O.append('#中央展館:低矮的灰綠屋頂,屋面有天窗');x,z=loc(-309.5,424.5)
    O.box(x,0,z,56,134,9.2,tx('玻璃.png',28,3),0,RY);O.box(x,9.2,z,58,136,.7,tx('市集屋面.png',29,51),0,RY)
    r=math.radians(RY)
    for i in range(-5,6): a,b=0,i*11.5;O.box(x+b*math.sin(r),9.9,z+b*math.cos(r),50,2.2,.9,tx('白屋面.png',24,1),0,RY)
    O.append('#捷運側看台的橘色斜屋頂');x,z=loc(-245.5,422)
    for t in np.linspace(-46,46,9): O.cyl(x+3.5+t*math.sin(r),H-.2,z+t*math.cos(r),.22,2.3,'白');O.cyl(x-5+t*math.sin(r),H-3.2,z+t*math.cos(r),.22,7.,'白')
    O.box(x-.6,H+3.,z,13.5,98,.35,'沿線/橘瓦屋頂.png 0 0 0 2 8 58',0,RY,12)
    O.append('#東側看台的白色薄膜頂棚')
    t=smooth(p,8.);u=shrink(t,3.);n=len(t)
    for i in range(n):
        a,b=u[i],u[(i+1)%n];m=(a+b)/2;L=np.hypot(*(b-a));W_=m+C
        if W_[0]>-362 or not 346<W_[1]<516: continue
        rr=math.radians(deg(a,b));O.box(m[0],H+3.2,m[1],L+1.2,11,.2,tx('白屋面.png',2,2),-9 if math.sin(rr)*0+(np.array([math.sin(rr),math.cos(rr)])@-m)>0 else 9,deg(a,b));O.cyl(a[0],H-.2,a[1],.16,3.6,'白')
    O.append('#南側看台頂的記分板(面向球場):位置依正射影像,尺寸依照片比例估計');x,z=loc(-320.5,333.)
    u=np.array((math.cos(r),-math.sin(r)));f=np.array((math.sin(r),math.cos(r)))
    O.box(x,H+2.2,z,25,2.2,9.,'沿線/素面.png 0 0 0 2 4 3',0,RY);m=np.array((x,z))+f*1.14;O.box(m[0],H+2.5,m[1],23.8,.1,8.5,tx('記分板.png',4,3),0,RY)
    O.box(x,H-.1,z,6.4,1.8,2.4,'沿線/混凝土長面.jpg 0.4 0.1 0 2 2 1',0,RY)
    for t in(-11.4,-4.6,4.6,11.4): m=np.array((x,z))+u*t;O.box(m[0],H-.1,m[1],.7,1.2,2.4,'沿線/混凝土長面.jpg 0.4 0.1 0 2 1 1',0,RY)
    O.append('flexroof %.2f %.2f %.2f 0 %.1f 0 27.4 5.2 26 0.4 1.3 0 0 沿線/橘瓦屋頂.png'%(x,H+11.2,z,RY))
    write('花博爭豔館.txt',O,'花博爭豔館(原中山足球場;獨立子場景,原點在中心地面)');return C

# ---------------------------------------------------------------- 農民市集
def market():
    w=geo(MARKET);C=np.round((w.min(0)+w.max(0))/2,1);O=Out();RY=2.9;r=math.radians(RY);u=np.array([math.cos(r),-math.sin(r)]);v=np.array([math.sin(r),math.cos(r)])
    at=lambda a,b:u*a+v*b;q=w-C;A,B=q@u,q@v;n=8;st=(A.max()-A.min())/n
    O.append('#折板屋頂:每跨兩片,向廣場側揚起')
    for i in range(n):
        a=A.min()+(i+.5)*st;Y=[b0+(a-a0)/(a1-a0)*(b1-b0) for a0,b0,a1,b1 in zip(A,B,np.roll(A,-1),np.roll(B,-1)) if (a0>a)!=(a1>a)];lo,hi=min(Y),max(Y);c=at(a,(lo+hi)/2);D=hi-lo
        for s in(-1,1):
            e=at(a+s*st/4,(lo+hi)/2);y=10.2+.35*((i*3)%4)
            for dy,h,tx_ in((0,.12,tx('市集屋底.png',4,3*D/14)),(.12,1.1,tx('市集屋面.png',4,3*D/8))): O.box(e[0],y+dy,e[1],st/2+.25,D,h,tx_,-5,RY,s*7)
        O.append('#斜柱') if i==0 else None
        for b,lean in((lo+4,-1),(hi-4,1)):
            for s in(-1,1):
                f=at(a+s*1.1,b);g=at(a+s*2.6,b+lean*2.4);yt=y-.45+(b-(lo+hi)/2)*math.tan(math.radians(5));O.beam((f[0],0,f[1]),(g[0],yt,g[1]),.34,.34,tx('市集屋面.png',.4,.4,.1,.1))
            for k in(.3,.55,.8): f,g=at(a-1.1-1.5*k,b+lean*2.4*k),at(a+1.1+1.5*k,b+lean*2.4*k);O.beam((f[0],yt*k,f[1]),(g[0],yt*k,g[1]),.2,.2,tx('市集屋面.png',.4,.4,.1,.1))
    O.append('#市集攤位的白色帳篷')
    for a in np.arange(-46,47,7.):
        for b in(-7,6): c=at(a,b);O.box(c[0],2.3,c[1],3.2,3.2,.35,tx('白屋面.png',.5,.4),0,RY);O.append('flexroof %.2f 2.65 %.2f 0 %.1f 0 3.2 3.2 0.3 0.3 0.9 0 0 %s白屋面.png'%(c[0],c[1],RY,P_));[O.box(*(lambda t:(t[0],0,t[1]))(c+at(i,j)),.07,.07,2.4,'白') for i in(-1.5,1.5) for j in(-1.5,1.5)];O.box(c[0],0,c[1],2.6,1.,.85,'褐',0,RY)
    write('花博農民市集.txt',O,'花博農民市集(獨立子場景,原點在中心地面)');return C

# ---------------------------------------------------------------- 流行館
def fashion():
    w=geo(FASHION);C=np.round((w.min(0)+w.max(0))/2,1);p=w-C;O=Out();O.append('#底層玻璃');ring(O,shrink(smooth(p,3.),1.6),-.3,4.6,.3,'玻璃.png',8.,ext=.1)
    O.append('#金色格柵外牆,上緣向北升高')
    s=smooth(p,3.);zl,zh=p[:,1].min(),p[:,1].max();top=lambda z:13.2+3.2*(z-zl)/(zh-zl)
    for a,b in zip(s,np.roll(s,-1,0)):
        m=(a+b)/2;L=np.hypot(*(b-a));h=top(m[1])-4;O.box(m[0],4,m[1],L+.25,.5,h,tx('金格柵.png',4*L/3.2,3*h/3.2),0,deg(a,b));O.box(m[0],4+h,m[1],L+.3,.9,.5,'白',0,deg(a,b))
    r=(-16.6)*0;O.append('#樓板與屋面');strips(O,shrink(s,.3),3.9,.3,'白屋面.png',r)
    q=shrink(s,.3);n=26;st=(q[:,1].max()-q[:,1].min())/n
    for i in range(n):
        m=q[:,1].min()+(i+.5)*st;X=sorted(a[0]+(m-a[1])/(b[1]-a[1])*(b[0]-a[0]) for a,b in zip(q,np.roll(q,-1,0)) if (a[1]>m)!=(b[1]>m))
        if len(X)>1: O.box((X[0]+X[-1])/2,top(m)-.4,m,X[-1]-X[0],st+.05,.4,tx('白屋面.png',4,3*st/8))
    write('花博流行館.txt',O,'花博遠東流行館(獨立子場景,原點在中心地面)');return C

LM=[('花博爭豔館.txt',stadium()),('花博農民市集.txt',market()),('花博流行館.txt',fashion())]

# ---------------------------------------------------------------- 高度:軌道、車站、廣場平坦,往北爬上圓山
import scene_cli as cli
NEW='圓山公園.txt';HP='圓山公園_高度.txt';HM='地形_圓山_高度.txt';OWN=[NEW]+[n for n,_ in LM]
old={f:open(f,encoding='utf-8',newline='').read() if os.path.exists(f) else None for f in OWN}
for f in OWN: open(f,'w').close()
try: sc,_=cli.parse('scene.txt')
finally:
    for f in OWN:
        if old[f] is None: os.remove(f)
        else: open(f,'w',encoding='utf-8',newline='').write(old[f])
TK=cKDTree(np.array([g.get_position_orientation(t)[0] for r in cli.split_routes(sc)[:2] for _,g in r for t in np.arange(0,min(g.length,2000),4.)])[:,[0,2]])
ST=5.;X=np.arange(-660,-199,ST);Z=np.arange(560,1141,ST);GX,GZ=np.meshgrid(X,Z);GP=np.c_[GX.ravel(),GZ.ravel()];sh=GX.shape
park,south,nature=geo(PARK),geo(SOUTH),geo(NATURE);inside=lambda P:np.maximum(signed(P,park),signed(P,nature))
FP=[]
for l,b in sc.buildings:
    x,y,z,ry,w,d,h=[float(b[i]) for i in(1,2,3,5,7,8,9)];l=str(l)
    if not(-720<x<-180 and 520<z<1200) or '草地' in l or '近軌' in l or '高架橋' in l or w*d>1200 or y>4: continue
    if '素面' in str(b[-1]) or ('素面' in str(b) and w==5 and d==5): continue   # 地藏庵.txt 角落的定位方塊,埋在坡裡
    if inside((x,z))[0]>8 and y+h<1.2: continue                 # 公園內的平地道路由地面圖取代
    r=math.radians(ry);c,s=math.cos(r),math.sin(r);FP+=[(x+u*w*c+v*d*s,z-u*w*s+v*d*c) for u in np.linspace(-.5,.5,int(w/5)+2) for v in np.linspace(-.5,.5,int(d/5)+2)]
for _,c in sc.cylinders:
    if -720<float(c[1])<-180 and 520<float(c[3])<1200 and float(c[2])<4: FP.append((float(c[1]),float(c[3])))
DO=cKDTree(np.array(FP)).query(GP)[0].reshape(sh);DT=TK.query(GP)[0].reshape(sh);DI=inside(GP).reshape(sh)
D=json.load(open(SP+'/yp_dem.json'));dh=np.array(D['h']).reshape(D['nz'],D['nx']);dx=D['x0']+D['step']*np.arange(D['nx']);dz=D['z0']+D['step']*np.arange(D['nz'])
DEM=np.array([np.interp(X,dx,q) for q in dh]);DEM=np.array([np.interp(Z,dz,c) for c in DEM.T]).T;DEM=gaussian_filter(DEM,7/ST);DEM=np.where(DEM>20,20+(DEM-20)*1.35,DEM) # SRTM 山頂偏低,依等高線(山頂 30 公尺)修正
# 西半部(護國禪寺、地藏庵後方)改用國土測繪中心等高線:坡腳緊貼廟的後牆,不受公園界線限制
CL=json.load(open(SP+'/yp_contour.json',encoding='utf-8'));cp=[];ch=[]
for h,l in CL['lines']:
    l=np.array(l,float)
    for a,b in zip(l,l[1:]):
        n=max(1,int(np.hypot(*(b-a))/4));cp+=[a+(b-a)*k/n for k in range(n)];ch+=[h]*n
    cp.append(l[-1]);ch.append(h)
foot=[np.array(l,float) for h,l in CL['lines'] if h==10][0];ring10=np.r_[foot,[(-700,foot[-1][1]),(-700,foot[0][1])]]
cp+=[np.array(p[:2],float) for p in CL['tops']];ch+=[p[2] for p in CL['tops']]
CON=LinearNDInterpolator(np.array(cp),np.array(ch,float))(GP);sd=signed(GP,ring10)
CON=np.where(sd>0,np.where(np.isnan(CON),10,CON),10+.35*sd).reshape(sh)      # 10 公尺線以外往街道緩降
wc=ease(GX,-445,-415)
HILL=(np.maximum(DEM-6.5,0)*ease(DI,-1,24)*ease(DO,2,20)*(1-wc)+np.maximum(CON-6.5,0)*ease(DO,.5,7)*wc)*ease(DT,15,48)*ease(GZ,672,705)
def bil(A,P):
    P=np.atleast_2d(np.asarray(P,float));i=np.clip((P[:,0]-X[0])/ST,0,len(X)-1.001);j=np.clip((P[:,1]-Z[0])/ST,0,len(Z)-1.001);a,b=i.astype(int),j.astype(int);u,v=i-a,j-b
    return (A[b,a]*(1-u)+A[b,a+1]*u)*(1-v)+(A[b+1,a]*(1-u)+A[b+1,a+1]*u)*v
def flat(P):                                                  # 既有市區地面在 z≈620 由 0 升到 0.95,公園用緩坡接起來
    P=np.atleast_2d(np.asarray(P,float));return .10+.94*ease(P[:,1],566,610)
def height(P): return flat(P)+bil(HILL,P)
gy=lambda x,z:float(height((x,z))[0])
def dump(name,cell,H,head):
    with open(name,'w',encoding='utf-8',newline='\n') as f: f.write('#%s,由 tools/scene_gen/yp.py 產生\n%g\n'%(head,cell)+'\n'.join(' '.join('-' if np.isnan(v) else ('%.2f'%v) for v in r) for r in H)+'\n')
C4=4.;px=np.arange(OX,-196,C4);pz=np.arange(OZ,OZ+SIZE-1,C4);A,B=np.meshgrid(px,pz);Q=np.c_[A.ravel(),B.ravel()]
SD=np.maximum(signed(Q,park),signed(Q,south));IN=(SD>-7)&(TK.query(Q)[0]>15);H4=np.where(IN,height(Q)-ease(-SD,-6,7)*np.where(A.ravel()<-440,.34,.02),np.nan).reshape(A.shape)
dump(HP,C4,H4,'圓山公園地面高度')
IP=(np.maximum(signed(GP,park),signed(GP,south))>6).reshape(sh);HH=(1.04+HILL-.12-np.where(IP,.35,0));HH[(HILL<.05)]=np.nan
grow=np.isfinite(HH);g2=grow.copy();g2[1:]|=grow[:-1];g2[:-1]|=grow[1:];g2[:,1:]|=g2[:,:-1].copy();g2[:,:-1]|=g2[:,1:].copy();HH=np.where(grow,HH,np.where(g2,.6,np.nan))
dump(HM,ST,HH,'圓山山坡高度')

# ---------------------------------------------------------------- 園區物件
O=Out();O.append('terrain %s %g 0 %g %s地面.jpg %g'%(HP,OX,OZ,P_,SIZE));O.append('terrain %s %g 0 %g 沿線/樹冠.png 30'%(HM,X[0],Z[0]))
O.append('#集食行樂:鋼棚、貨櫃商店、白色大帳篷');mj=geo(MAJI);strips(O,mj,5.2,.3,'市集屋面.png',2.9,2.5)
for x,z in smooth(mj,9.): O.cyl(x,0,z,.14,5.3,'白')
rows=[(-402.5,360,512),(-418,440,475)]
for m,(x0,z0,z1) in enumerate(rows):
    for k,z in enumerate(np.arange(z0,z1,7.)):
        if signed((x0,z),mj)[0]>2.5: O.box(x0+(z-z0)*.045,.05,z,6.4,2.6,2.7,tx('貨櫃.png',1,3,.25*((k+m)%4)),0,92.9)
t=geo(TENT);r_=min_area_rect([tuple(q) for q in t[:4]]);x,z=-431.4,495.6
O.box(x,0,z,16.4,25.2,4.,tx('帳篷.png',16,3),0,2.9);O.append('flexroof %.2f 4 %.2f 0 2.9 0 16.8 25.6 0.2 25.6 2.9 0 0 %s白屋面.png'%(x,z,P_))
O.append('#植生牆(捷運站方向的入口)')
s=smooth(shrink(geo(STADIUM),-6.5),7.);k=[p for p in s if p[0]>-292 and p[1]>492];k=sorted(k,key=lambda p:p[0]);mid=len(k)//2-1
for i,(a,b) in enumerate(zip(k,k[1:])):
    m=(a+b)/2;L=np.hypot(*(b-a));O.box(m[0],0,m[1],L+.3,1.1,4.8,tx('植生牆.png',2*L/7,3,(i*.37)%1),0,deg(a,b))
a,b=k[mid],k[mid+1];n=np.array([(b-a)[1],-(b-a)[0]])/np.hypot(*(b-a));n=n if n@(np.array((-309,425))-a)<0 else -n;m=(a+b)/2+n*.75;O.box(m[0],.35,m[1],8.4,.12,4.2,tx('植生牆字.png',4,3,0,.01),0,(deg(a,b)+(0 if n@np.array([math.sin(math.radians(deg(a,b))),math.cos(math.radians(deg(a,b)))])>0 else 180)))
# ---- 公園內的小型建物:涼亭、園區小屋、舊街屋(一層;高度是示意)
SKIP={STADIUM,MARKET,MAJI,FASHION,TENT};BL=[];cnt=dict(涼亭=0,小屋=0,樹=0,燈=0,椅=0)
O.append('#涼亭、小屋、長城造景')
for i,e in sorted(E.items()):
    if 'building' not in e['t'] or i in SKIP: continue
    p=geo(e);c=p.mean(0)
    if max(inside(c)[0],signed(c,south)[0])<0: continue
    rr=min_area_rect([tuple(q) for q in p]);
    if rr is None or min(rr[2:4])<2: continue
    fill=math.sqrt(min(1,abs(np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1)))/2/(rr[2]*rr[3])));x,z,w,d,ry=rr[0],rr[1],rr[2]*fill,rr[3]*fill,-rr[4]
    if TK.query((x,z))[0]<16 or min(np.hypot(x-a,z-b) for a,b in((-512.8,1046),(-597,959)))<14: continue
    y=gy(x,z);lo=min(gy(*q) for q in p);BL.append((x,z,math.hypot(w,d)/2));nm=e['t'].get('name','')
    if nm in('含煙','攬碧','涵翠','幸福') or e['t'].get('amenity')=='shelter':
        cnt['涼亭']+=1;r=math.radians(ry);O.box(x,lo-.3,z,w,d,y-lo+.6,'水泥',0,ry)
        for a in(-.42,.42):
            for b in(-.42,.42): O.cyl(x+a*w*math.cos(r)+b*d*math.sin(r),y+.2,z-a*w*math.sin(r)+b*d*math.cos(r),.15,3.,'紅' if nm else '白')
        O.append('flexroof %.2f %.2f %.2f 0 %.1f 0 %.1f %.1f 0.4 0.4 1.8 0 0 沿線/%s'%(x,y+3.1,z,ry,w+1.4,d+1.4,'橘瓦屋頂.png' if nm else '屋頂.png'));continue
    cnt['小屋']+=1;h=3.4 if nm!='真相館' and '科學館' not in nm else 6.4
    if nm=='長城':
        for a,b in zip(p,np.roll(p,-1,0)):
            L=np.hypot(*(b-a));m=(a+b)/2
            if L>1: O.box(m[0],min(gy(*a),gy(*b))-.5,m[1],L,1.,3.2,'沿線/紅磚.png 0 0 0 2 %.1f 3'%L,0,deg(a,b))
        continue
    old_=-512<x<-418 and 755<z<800                                # 昨日世界:閩南式街屋
    y=max(y,lo+.55*(max(gy(*q) for q in p)-lo));O.box(x,lo-.6,z,w+.3,d+.3,y-lo+.7,'沿線/混凝土長面.jpg 0.2 0.1 0 2 3 1',0,ry);O.box(x,y,z,w,d,h,'沿線/%s.png 0 0 0 2 %d 3'%('紅磚' if old_ else '公寓_米白' if h<5 else '辦公_灰',4*max(1,round(max(w,d)/8))),0,ry)
    if w*d<450: a=(max(w-d*.9,.4),.4) if w>d else (.4,max(d-w*.9,.4));O.append('flexroof %.2f %.2f %.2f 0 %.1f 0 %.1f %.1f %.1f %.1f %.1f 0 0 沿線/%s'%(x,y+h,z,ry,w+1,d+1,*a,min(w,d)*.24+.4,'紅瓦屋頂.png' if old_ else '屋頂.png'))
    else: O.box(x,y+h,z,w+.4,d+.4,.4,'沿線/屋頂.png 0 0 0 2 8 6',0,ry)
# ---- 路燈與長椅:沿廣場邊與步道
O.append('#路燈、長椅');LMP=[]
sq=geo(SQUARE);cand=[p for e in FOOT for p in (lambda g:smooth(g,24.) if len(g)>2 else g)(geo(e))]+list(smooth(sq,28.))
occupied=lambda p,m:any(signed(p,geo(i))[0]>-m for i in(STADIUM,MARKET,MAJI,FASHION,TENT)) or any(np.hypot(p[0]-a,p[1]-b)<r+m for a,b,r in BL)
for p in cand:
    if max(signed(p,park)[0],signed(p,south)[0])<4 or TK.query(p)[0]<20 or occupied(p,2) or any(np.hypot(*(p-q))<26 for q in LMP): continue
    LMP.append(p);y=gy(*p);O.cyl(p[0],y-.2,p[1],.08,6.4,'灰藍');O.box(p[0],y+6.1,p[1],2.6,.16,.12,'白');cnt['燈']+=1
for p in LMP[::2]:
    x,z=p[0]+2.2,p[1]+1;y=gy(x,z)
    if not occupied((x,z),1): O.box(x,y+.4,z,1.8,.5,.08,'褐');O.box(x,y+.48,z-.24,1.8,.07,.45,'褐');O.box(x,y,z,1.5,.35,.4,'黑');cnt['椅']+=1
# ---- 樹
TR=[];cells=set(map(tuple,()));walk=cKDTree(np.array([q for e in FOOT for q in (lambda g:np.concatenate([np.linspace(a,b,max(2,int(np.hypot(*(b-a))/1.5))) for a,b in zip(g,g[1:])]))(geo(e))]))
fp=cKDTree(np.array(FP))
def tree(p,h,gap,walkgap=2.2):
    if TK.query(p)[0]<17 or fp.query(p)[0]<4 or occupied(p,2.) or walk.query(p)[0]<walkgap or any(np.hypot(p[0]-q[0],p[1]-q[1])<gap for q in TR): return
    TR.append((p[0],p[1],h));cnt['樹']+=1
for e in E.values():                                           # 樹列(OSM)
    if e['t'].get('natural')!='tree_row': continue
    g=geo(e)
    for a,b in zip(g,g[1:]):
        for t in np.arange(0,np.hypot(*(b-a)),8.5): 
            q=a+(b-a)*t/np.hypot(*(b-a))
            if -622<q[0]: tree(q,rng.uniform(7.5,10),6,0)
green=lambda p:any(signed(p,geo(e))[0]>1.5 for e in GRASS)
for _ in range(2600):                                          # 草地周圍與公園北緣
    p=np.array((rng.uniform(-560,-205),rng.uniform(530,775)))
    if signed(p,park)[0]<3 or (signed(p,sq)[0]>0 and not green(p)): continue
    edge=min(abs(signed(p,geo(e))[0]) for e in GRASS)
    if green(p) and edge>9 and rng.random()<.93: continue       # 大草坪中央留空
    tree(p,rng.uniform(6.5,10.5),8.)
    if len(TR)>230: break
m0=len(TR)
for _ in range(6000):                                          # 圓山的樹林
    p=np.array((rng.uniform(-630,-250),rng.uniform(690,1010)))
    if bil(HILL,p)[0]<1.2: continue
    tree(p,rng.uniform(9,14),7.5,3.)
    if len(TR)-m0>480: break
if signed((-300,520),south)[0]>0:                              # 植生牆旁與玉門街側的行道樹
    for z in np.arange(325,500,12.): tree(np.array((-211.-(z-325)*.02,z)),rng.uniform(7,9),7,0)
key=lambda l:l.split('.png')[0].split()[-1] if '.png' in l else ''
O.append('#樹');O+=['tree %.1f %.2f %.1f %.1f 沿線/%s.png'%(x,gy(x,z)-.1,z,h,'樹_闊葉' if int(x*7)%3 else '樹_平原淺') for x,z,h in TR]
write(NEW,O,'圓山公園(花博公園圓山園區)與圓山,世界座標子場景')
# ---------------------------------------------------------------- 寫入 scene.txt
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';A0='25.0657556 121.5181223';ANCHOR='import 房屋_圓山站.txt '+A0
L=[l for l in raw.split(NL) if not l.startswith(('#花博公園圓山園區','import 圓山公園.txt','import 花博'))];i=L.index(ANCHOR)
L[i+1:i+1]=['#花博公園圓山園區(tools/scene_gen/yp.py)','import %s %s'%(NEW,A0)]+['import %s %g 0 %g 0'%(n,c[0],c[1]) for n,c in LM];open('scene.txt','w',encoding='utf-8',newline='').write(NL.join(L))
print(cnt,'山頂',round(float((1.04+HILL).max()),1))
