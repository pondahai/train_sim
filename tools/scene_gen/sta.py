exec(open(__file__.replace('sta.py','sc.py'),encoding='utf-8').read())
Lx='沿線/';K=Lx+'混凝土長面.jpg';O=Lx+'橘瓦.png';WALL=Lx+'車站外牆.png';PL=Lx+'素面.png'
fo=F['out'];fi=F['in']
class St:
    def __init__(s,name,s0,curved=False):
        s.n=name;s.curved=curved;j=np.abs(fo[:,6]-s0).argmin();s.j=j;s.p=fo[j,[0,2]];s.h=fo[j,3];s.s0=fo[j,6];s.o=[f'#{name}站'];s.k=0
    def pt(s,z,lat):
        """z:沿往淡水軌里程;lat:左側為正。(lat 為 ('L',d) 時從往象山軌起算)"""
        q=s.s0+z;i=min(max(int(q-fo[0,6]),0),len(fo)-2);i=min(np.searchsorted(fo[:,6],q,'right')-1,len(fo)-1);i=max(i,0);x,Z,h=fo[i,0],fo[i,2],fo[i,3];r=q-fo[i,6];x+=math.cos(h)*r;Z+=math.sin(h)*r
        if isinstance(lat,tuple): lat=s.sep(x,Z,h)+lat[1]
        return s.loc(x+lat*math.sin(h),Z-lat*math.cos(h))
    def sep(s,x,Z,h):
        dx,dz=fi[:,0]-x,fi[:,2]-Z;a=dx*math.cos(h)+dz*math.sin(h);l=dx*math.sin(h)-dz*math.cos(h);m=np.abs(l)<30;a=np.where(m,a,1e9);i=np.abs(a).argmin();return l[i]+a[i]*0
    def loc(s,x,z):
        dx,dz=x-s.p[0],z-s.p[1];return dx*math.sin(s.h)-dz*math.cos(s.h),dx*math.cos(s.h)+dz*math.sin(s.h)
    def c(s,t): s.o.append('#'+t)
    def lat(s,side,d): return -d if side=='R' else ('L',d)
    def bx(s,side,z0,z1,d,y,w,h,tex=None,uv=None,tilt=0,rx=0,ext=0,m=12.):
        """沿軌長方塊;d=離該側軌道中心的距離;tilt=向外側升高的角度"""
        n=max(1,math.ceil((z1-z0)/m)) if s.curved else 1
        for a,b in zip(np.linspace(z0,z1,n+1),np.linspace(z0,z1,n+1)[1:]):
            la=s.lat(side,d) if side else d;p,q=s.pt(a,la),s.pt(b,la);L=math.hypot(q[0]-p[0],q[1]-p[1])+(.12 if n>1 else 0)+ext;ry=math.degrees(math.atan2(q[0]-p[0],q[1]-p[1]))
            s.k+=1;u=uv(L) if uv else '%.1f %.1f 0 2 %.2f %.2f'%(s.k*.3%1,s.k*.7%1,max(w,h)/6,L/8)
            rz=0 if not tilt else (-tilt if side=='L' else tilt)
            s.o.append('building %.2f %.2f %.2f %g %.2f %g %g %.2f %g %s %s'%((p[0]+q[0])/2,y,(p[1]+q[1])/2,rx,ry,rz,w,L,h,tex or K,u))
    def cy(s,side,z,d,y,r,h): p=s.pt(z,s.lat(side,d));s.o.append('cylinder %.2f %g %.2f 0 0 0 %g %g'%(p[0],y,p[1],r,h))
    def flex(s,side,z,d,y,bw,bl,tw,tl,h,tex):
        p,q=s.pt(z-1,s.lat(side,d) if side else d),s.pt(z+1,s.lat(side,d) if side else d);ry=math.degrees(math.atan2(q[0]-p[0],q[1]-p[1]))
        s.o.append('flexroof %.2f %.2f %.2f 0 %.2f 0 %g %g %g %g %g 0 0 %s'%((p[0]+q[0])/2,y,(p[1]+q[1])/2,ry,bw,bl,tw,tl,h,Lx+tex))
    def save(s): open(s.n+'站.txt','w',encoding='utf-8',newline='').write('\n'.join(s.o)+'\n');print(s.n,len(s.o))
wall=lambda fl:(lambda L:'0 0 0 2 %d %d'%(4*max(1,round(L/8)),3*fl))
tile=lambda L:'0 0 0 2 4 %.2f'%(3*L/2.4)
plain='0 0 0 2 4 3';pl=lambda L:plain
def platform(s,side,a,b,W=4.,y=0,base=-.4):
    s.bx(side,a,b,1.9+W/2,y+base,W,.8-base)
    s.bx(side,a,b,1.9+W/2,y+.8,W,.2,'月台地板.png',lambda L:'0 0 0 0 1 %d'%max(1,round(L*25/140)))
    s.bx(side,a,b,2.45,y+1,.3,.02,Lx+'月台警戒線.png',lambda L:'0 0 0 2 4 %d'%(3*max(1,round(L*.7))))
    s.bx(side,a+1,b-1,1.98,y+1,.12,1.35,Lx+'月台門.png',lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/10))))
def furn(s,side,zs,d,y=1):
    for z in zs:
        s.bx(side,z-1.5,z+1.5,d,y+.35,.9,.1,PL,pl,m=99);s.bx(side,z-1.3,z+1.3,d,y,.3,.35,PL,pl,m=99);s.cy(side,z+2.6,d,y,.28,.9)
def board(s,side,z,d,y=1):
    s.bx(side,z-1,z+1,d,y+1,.1,2,s.n+'站告示牌.jpg',lambda L:'0 0 0 0 4 3',m=99)
    for e in(-.9,.9): s.bx(side,z+e-.05,z+e+.05,d,y,.1,1,PL,pl,m=99)
def name_strip(s,side,a,b,d,y): s.bx(side,a,b,d,y,.12,.5,s.n+'站看板單.png',lambda L:'0 0 0 0 %d 3'%max(2,round(33*L/140)))
TILE=Lx+'車站磁磚牆.png';GAB=Lx+'車站端牆.png';GTOP=Lx+'磁磚.png';RIM=Lx+'橘瓦.png'
def gable(s,side,z,e):
    """月台尾端的山牆:灰磚牆(門、小窗)、三角牆頂、橘色翹簷與下到軌旁的樓梯。e=-1 為起點端,+1 為終點端"""
    a,b=sorted((z+e*.05,z-e*.35))
    s.bx(side,a,b,6.3,-.4,6.6,5.55,GAB,lambda L:'0 0 0 2 4 3',m=99)
    m=(a+b)/2;p,q=s.pt(m-1,s.lat(side,6.1)),s.pt(m+1,s.lat(side,6.1));ry=math.degrees(math.atan2(q[0]-p[0],q[1]-p[1]))
    s.o.append('flexroof %.2f 5.15 %.2f 0 %.2f 0 7.2 .4 .1 .4 2.35 0 0 %s'%((p[0]+q[0])/2,(p[1]+q[1])/2,ry,GTOP))
    a,b=sorted((z+e*.75,z-e*.1))                    # 山牆外的翹簷,比屋面略高
    for d0,y0,d1,y1 in((1.2,5.1,6.15,7.95),(6.,7.95,10.3,5.1)):
        t=math.degrees(math.atan2(y1-y0,d1-d0));s.bx(side,a,b,(d0+d1)/2,(y0+y1)/2-.1,math.hypot(d1-d0,y1-y0),.4,RIM,lambda L:'0 0 0 2 4 3',tilt=t,m=99)
    s.bx(side,a,b,6.05,7.8,.8,.75,RIM,lambda L:'0 0 0 2 4 3',m=99)
    for i in range(4): c=z+e*(.25+i*.35);s.bx(side,c-.2,c+.2,4.4,-.4,1.5,1.4-i*.35,m=99)
    a,b=sorted((z+e*.05,z+e*1.6))
    for d in(3.6,5.2): s.bx(side,a,b,d,.75,.08,.9,PL,pl,m=99)
DW=4.                                               # 出入口半寬
def exit_sign():
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new('RGB',(512,96),(247,199,28));d=ImageDraw.Draw(im);f=ImageFont.truetype('C:/Windows/Fonts/msjhbd.ttc',58);e=ImageFont.truetype('C:/Windows/Fonts/msjhbd.ttc',40)
    d.text((150,46),'出口',(25,25,25),font=f,anchor='lm');d.text((290,50),'Exit',(25,25,25),font=e,anchor='lm')
    d.polygon([(70,20),(105,52),(80,52),(80,78),(60,78),(60,52),(35,52)],(25,25,25));im.save('textures/'+SIGN)
SIGN=Lx+'出口牌.png'
def paving():
    import numpy as np
    from PIL import Image
    r=np.random.default_rng(4);a=np.zeros((256,256,3))
    for i in range(16):
        for j in range(16): b=(150,112,96) if (i%8 in(0,7) or j%8 in(0,7)) else (176,164,150);a[i*16:i*16+16,j*16:j*16+16]=np.array(b)+r.normal(0,6)
    a[::16]*=.88;a[:,::16]*=.88;Image.fromarray(np.clip(a+r.normal(0,4,a.shape),0,255).astype('uint8')).save('textures/'+Lx+'廣場磚.png');Image.new('RGB',(8,8),(232,190,20)).save('textures/'+Lx+'止衝擋黃.png')
def gates(s,side,c,d):
    """出入口的驗票閘門、門楣與出口牌"""
    for i in range(6): z=c-DW+.45+i*(2*DW-.9)/5;s.bx(side,z-.14,z+.14,d,1,1.5,1.,PL,pl,m=99);s.bx(side,z-.1,z+.1,d,2,1.1,.12,Lx+'橘瓦.png',lambda L:'0 0 0 2 4 3',m=99)
    s.bx(side,c-1.6,c+1.6,5.75,3.05,.12,.6,SIGN,lambda L:'0 0 0 2 4 3',m=99)
def canopy(s,side,a,b,W,gap,doors=(),ridge=6.,out=9.9,wallh=3.2):
    """月台斜屋頂:朝軌道與朝外兩片,屋脊在月台後緣上方"""
    y0,y1=5.15,7.6;th=math.degrees(math.atan2(y1-y0,ridge-1.5))
    parts=[(a,b)] if not gap else [(a,gap[0]),(gap[1],b)]
    for p,q in parts:
        s.bx(side,p,q,(1.5+ridge)/2,(y0+y1)/2,math.hypot(ridge-1.5,y1-y0),.22,O,tile,tilt=th)
        t2=math.degrees(math.atan2(y1-5.2,out-ridge));s.bx(side,p,q,(ridge+out)/2,(5.2+y1)/2,math.hypot(out-ridge,y1-5.2),.22,O,tile,tilt=-t2)
        s.bx(side,p,q,ridge,y1-.05,.7,.4,O,tile)
        s.bx(side,p,q,1.6,y0-.25,.15,.35,K)
    p=a
    for c in sorted(doors)+[None]:                  # 側牆在出入口處斷開,上方留門楣
        q=c-DW if c else b;s.bx(side,p,q,1.9+W+.15,-.4,.3,wallh+1.4,TILE,lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/9))))
        if c: s.bx(side,c-DW,c+DW,1.9+W+.15,3.7,.3,.5,m=99);p=c+DW
    n=round((b-a)/9)
    for z in np.linspace(a+1,b-1,n+1):
        if gap and gap[0]-1<z<gap[1]+1: continue
        s.bx(side,z-.3,z+.3,1.9+W-.4,-.4,.6,7.3,m=99);s.bx(side,z-.18,z+.18,(1.8+out-.4)/2,4.75,out-2.2,.35,m=99)
    s.bx(side,a+2,b-2,3.6,5.6,.15,.08,PL,pl)
def annex(s,side,a,b,d1,no=None):
    for p,q in ([(a,b)] if not no else [(a,no[0]),(no[1],b)]):
        if q-p<3: continue
        s.bx(side,p,q,(6.4+d1)/2,-.4,d1-6.4,4.6,WALL,wall(1))
        s.bx(side,p-.5,q+.5,(9.2+d1+1)/2,4.3,math.hypot(d1+1-9.2,1.0),.2,O,tile,tilt=-math.degrees(math.atan2(1.0,d1+1-9.2)))
def hall(s,side,a,b,d1,upper,steps=True):
    """挑高大廳:石材立面、列柱、兩層屋頂中間夾採光窗"""
    c=(a+b)/2;L=b-a;d0=6.3;W=d1-d0;m=(d0+d1)/2
    ht=lambda q:'0 0 0 2 %d 3'%(4*max(1,round(q/16)));e=d1-2.6
    for p,q in((a+1,c-DW),(c+DW,b-1)): s.bx(side,p,q,(d0+e)/2,-.4,e-d0,6.2,Lx+'車站大廳.png',ht,m=99)
    s.bx(side,c-DW,c+DW,(d0+e)/2,4.1,e-d0,1.7,m=99) # 中間是穿過大廳的通道,地面與月台同高
    s.bx(side,c-DW,c+DW,(5.9+e)/2,-.4,e-5.9,1.4,'月台地板.png',lambda q:'0 0 0 0 1 2',m=99)
    for i in range(3): s.bx(side,c-DW,c+DW,e+.25+i*.5,-.4,.5,1.18-i*.22,m=99)
    gates(s,side,c,min(d0+2.2,e-1.2))
    s.bx(side,a,b,m,-.4,W,.5,m=99)
    for z in np.linspace(a+.6,b-.6,max(3,round(L/6)+1)):
      if abs(z-c)>DW-.5: s.bx(side,z-.45,z+.45,d1-.6,-.4,.9,6.2,m=99)
    s.bx(side,a,b,d1-.6,4.6,.5,1.2,m=99)
    s.bx(side,c-6,c+6,d1-.08,4.75,.12,.9,s.n+'站看板單.png',lambda q:'-.17 0 0 2 .8 3',m=99)
    if steps:
        for i in range(3): s.bx(side,c-L*.28,c+L*.28,d1+.3+i*.4,-.4,.8,.42-i*.13,m=99)
    s.flex(side,c,m,5.8,W+4,L+4,max(2,W-5),L-6,1.9,'橘瓦屋頂.png')
    s.bx(side,a+4,b-4,m,7.4,max(1.5,W-6),1.5,Lx+'公寓_灰.png' if 0 else WALL,wall(1),m=99)
    s.flex(side,c,m,8.7,max(4,W-2.5),L-3,1.2,L-9,2.3,upper)
def link(s,a,b,upper):
    """二樓跨線連通道"""
    p,q=s.pt((a+b)/2,-6.5),s.pt((a+b)/2,('L',6.5));wd=math.hypot(p[0]-q[0],p[1]-q[1]);x,z=(p[0]+q[0])/2,(p[1]+q[1])/2;u,v=s.pt(a,0),s.pt(b,0);ry=math.degrees(math.atan2(v[0]-u[0],v[1]-u[1]))
    s.o.append('building %.2f 5.75 %.2f 0 %.2f 0 %.2f %.2f .5 %s 0.2 0.4 0 2 %.2f %.2f'%(x,z,ry,wd,b-a,K,wd/6,(b-a)/8))
    s.o.append('building %.2f 6.25 %.2f 0 %.2f 0 %.2f %.2f 3 %s 0 0 0 2 %d 3'%(x,z,ry,wd,b-a,WALL,4*2))
    s.o.append('flexroof %.2f 9.25 %.2f 0 %.2f 0 %.2f %.2f %.2f 1 2.2 0 0 %s'%(x,z,ry,wd+2,b-a+3,wd-5,Lx+upper))
    for side in 'RL':
        for e in(a+.8,b-.8): s.bx(side,e-.4,e+.4,5.8,-.4,.8,6.2,m=99)
        # 電扶梯:月台往二樓
        L=11.;t=math.degrees(math.asin(4.9/L));dz=L*math.cos(math.radians(t));s.bx(side,a-dz,a,4.9,(1+5.9)/2-.3,1.1,.5,PL,pl,rx=t,m=99,ext=L-dz);
        for e in(-.6,.6): s.bx(side,a-dz,a,4.9+e,(1+5.9)/2+.1,.08,.9,PL,pl,rx=t,m=99,ext=L-dz)
        s.bx(side,b+2,b+5,4.6,1,2.4,4,'電梯門.png',lambda q:'.2 0 0 0 4 3',m=99)
SPEC=[ # 名稱 起點 月台 連通道 (大廳側,z0,z1,深) (副廳) 側屋 屋頂
('復興崗',1180,(18,145),(100,111),('R',70,98,21),('L',112,134,11.5),[('R',22,116,17)],'橘瓦屋頂.png',False),
('忠義',2630,(9,151),(102,119),('R',62,98,21),('L',50,78,12.5),[('R',18,116,17),('L',78,138,10.8)],'藍灰屋頂.png',False),
('關渡',3495,(14,155),(43,61),('L',66,104,21),('R',90,113,11.5),[('L',47,141,17)],'橘瓦屋頂.png',False),
('竹圍',5595,(38,179),(98,112),('R',68,96,25),('L',68,96,10.5),[('R',37,132,17)],'藍灰屋頂.png',False),
('紅樹林',7450,(92,235),(160,174),('R',176,212,21),('L',134,158,11),[('R',124,220,16)],'藍灰屋頂.png',True)]
def build5():
    for n,s0,(a,b),lk,H,h2,ax,up,cv in SPEC:
        s=St(n,s0,cv);s.o+=['#側式月台兩座(平面車站),二樓跨線連通道;相對座標原點=前一段軌道起點,rel_x 正=左側','#月台、警戒線、月台門']
        for side in 'RL': platform(s,side,a,b)
        s.c('月台屋頂、側牆、柱')
        dr={H[0]:[(H[1]+H[2])/2],h2[0]:[(h2[1]+h2[2])/2]}
        for side in 'RL': canopy(s,side,a,b,4,lk,dr[side])
        s.c('月台尾端山牆')
        for side in 'RL': gable(s,side,a,-1);gable(s,side,b,1)
        s.c('站名看板、告示牌、座椅')
        for side in 'RL': name_strip(s,side,a+3,b-3,2.6,4.2);furn(s,side,[z for z in np.arange(a+12,b-8,24) if not lk[0]-14<z<lk[1]+8 and abs(z+.5-dr[side][0])>DW+2.5],4.6);[board(s,side,z,5.2) for z in(a+8,b-8)]
        s.c('連通道');link(s,*lk,up)
        s.c('大廳');hall(s,H[0],H[1],H[2],H[3],up);s.c('副出口');hall(s,h2[0],h2[1],h2[2],max(h2[3],11.5),'橘瓦屋頂.png',False)
        s.c('側屋')
        for A in ax: annex(s,A[0],A[1],A[2],A[3],(H[1]-1,H[2]+1) if A[0]==H[0] else (h2[1]-1,h2[2]+1) if A[0]==h2[0] else None)
        if n=='紅樹林':
            s.c('立體停車場(三層)')
            for y in(-.4,2.9,6.2,9.5): s.bx('L',52,126,17.5,y,17,.4,m=99)
            for y in(-.0,3.3,6.6): 
                for d in(9.2,25.8): s.bx('L',52,126,d,y,.25,1.1,m=99)
            for z in np.linspace(53,125,8):
                for d in(9.6,25.4): s.bx('L',z-.35,z+.35,d,-.4,.7,10,m=99)
            s.c('往輕軌站的連通廊');s.bx('R',221,241,9.9,-.4,4.6,4.2,WALL,wall(1));s.bx('R',220.5,241,9.9,3.8,5.4,.25,O,tile)   # 輕軌站本體見 lrt.py
        s.save()
def tamsui():
    s=St('淡水',9575);R=lambda z0,z1,d0,d1,y,h,tex=None,uv=None:s.bx(None,z0,z1,(d0+d1)/2,y,abs(d1-d0),h,tex,uv)
    AR=Lx+'紅磚拱門.png';BR=Lx+'紅磚.png';au=lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/16)));bu=lambda L:'0 0 0 2 %d 6'%(4*max(1,round(L/4)));G=-6.65
    s.o+=['#高架車站:一座島式月台在二樓,大廳在地面層;紅磚拱牆、紅瓦、高起的屋脊','#站體(地面層)']
    R(8,130,-3.6,18.9,G,5.5,AR,au);R(130,256,-3.6,21,G,5.5,AR,au);R(8,256,-4,21,G+5.5,.15)
    for z0,z1,d0,d1,h in((19,74,-13.7,-3.6,5.2),(127,162,-7.5,-3.6,5.2),(163,199,-34,-3.6,6.4),(199,209,-30,-3.6,5.6),(209,229,-17,-3.6,5.2),(100,152,20.9,25.6,5.2),(163,199,20.9,25.8,5.2),(244,264,20.9,25.8,5.2)):
        R(z0,z1,d0,d1,G,h,AR,au);w=abs(d1-d0);c=(d0+d1)/2;s.flex(None,(z0+z1)/2,c,G+h,w+1.6,z1-z0+1.6,max(.8,w*.25),max(1,z1-z0-w*.6),min(3.2,w*.28)+.6,'紅瓦屋頂.png')
    s.c('軌道層側牆');
    R(8,256,-3.6,-3.3,-1,2.6,BR,bu);s.bx('L',8,240,3.35,-1,.3,2.6,BR,bu)
    s.c('月台')
    a,b=57,216;n=4
    for z0,z1 in zip(np.linspace(a,b,n+1),np.linspace(a,b,n+1)[1:]):
        sp=[s.sep(*fo[np.abs(fo[:,6]-s.s0-q).argmin()][[0,2,3]]) for q in(z0,z1)];w=min(sp)-3.8;c=(sum(sp)/2)/2
        s.bx(None,z0,z1,c,-1,w,1.8);s.bx(None,z0,z1,c,.8,w,.2,'月台地板.png',lambda L:'0 0 0 0 2 8')
    for side,sg in(('L',-1),('R',-1)):
        dd=-1; s.bx(side,a,b,-2.45,1,.3,.02,Lx+'月台警戒線.png',lambda L:'0 0 0 2 4 330');s.bx(side,a+1,b-1,-1.98,1,.12,1.35,Lx+'月台門.png',lambda L:'0 0 0 2 64 3')
        name_strip(s,side,a+3,b-3,-3,4.4)
    s.c('屋頂:紅瓦兩坡,中間高起一道帶採光窗的屋脊')
    c=8.4;y0,y1=5.6,8.6;W=13.6;th=math.degrees(math.atan2(y1-y0,W-2.6))
    for sg in(-1,1):
        L_=math.hypot(W-2.6,y1-y0);p=c+sg*(W+2.6)/2
        s.k+=1;q0,q1=s.pt(42,p),s.pt(232,p);s.o.append('building %.2f %.2f %.2f 0 0 %.2f %.2f 190 .3 %s 0 0 0 2 4 %d'%(q0[0],(y0+y1)/2,(q0[1]+q1[1])/2,sg*th,L_,Lx+'紅瓦.png',237))
        for e in(c+sg*(W-.05),): R(42,232,e-.22,e+.22,y0-.3,.42,Lx+'黃瓦簷.png',tile)
        for e in(42,232): q=s.pt(e,p);s.o.append('building %.2f %.2f %.2f 0 0 %.2f %.2f .45 .55 %s 0 0 0 2 4 3'%(q[0],(y0+y1)/2-.1,q[1],sg*th,L_+.1,Lx+'黃瓦簷.png'))
        R(47,227,c+sg*3.75-.15,c+sg*3.75+.15,9.85,.35,Lx+'黃瓦簷.png',tile)
        R(48,226,c+sg*2.7-.1,c+sg*2.7+.1,8.3,1.7,WALL,wall(1))
    s.flex(None,137,c,10,7.4,184,.9,176,1.8,'紅瓦屋頂.png');R(49,225,c-.35,c+.35,11.7,.45,Lx+'橘瓦.png',tile);R(62,212,c-1.1,c+1.1,11.3,1.5,Lx+'天窗.png',lambda L:'0 0 0 2 %d 3'%(4*round(L/6)))
    for z,q in((47,-1),(227,1)):  # 燕尾
        s.bx(None,z-2.5,z+2.5,c,11.9,.6,.45,Lx+'橘瓦.png',tile,rx=q*13)
    s.c('柱、橫梁')
    for z in np.arange(48,232,12):
        for d in(-4.2,21): R(z-.3,z+.3,d-.3,d+.3,G,12.3)
        for d in(c-1.9,c+1.9): y=1 if z>57 else -1;R(z-.25,z+.25,d-.25,d+.25,y,8.6-y)   # 月台從 57 開始,之前的柱子立在樓板上
        R(z-.2,z+.2,-4.4,21.2,5.2,.4)
    s.c('座椅、告示牌、電扶梯')
    for z in(70,94,190,206):
        R(z-1.5,z+1.5,c-.45,c+.45,1.35,.1,PL,pl);R(z-1.3,z+1.3,c-.15,c+.15,1,.35,PL,pl)
    for z in(82,200): s.bx(None,z-1,z+1,c,2,.1,2,'淡水站告示牌.jpg',lambda L:'0 0 0 0 4 3')
    for z in(112,140,164): R(z-5,z+5,c-1.5,c+1.5,1,1.1,PL,pl)
    R(124,128,c-1.6,c+1.6,1,4,'電梯門.png',lambda L:'.2 0 0 0 4 3')
    s.c('終點止衝擋');
    for side in 'RL':                                # 黃色止衝擋,後面是砂坑與端牆
        YE=Lx+'止衝擋黃.png'
        s.bx(side,239.2,239.6,0,.85,2.5,.5,YE,pl,m=99);s.bx(side,239.2,239.6,0,.2,2.5,.25,YE,pl,m=99)
        for e in(-1,1): s.bx(side,239.6,242.4,e,.1,.2,.3,YE,pl,m=99);s.bx(side,239.2,239.6,e,.1,.2,1.2,YE,pl,m=99);s.bx(side,239.5,242.4,e,.65,.16,.16,YE,pl,rx=22,m=99)
        s.bx(side,242.6,246,0,-1,3.4,1.15,Lx+'道碴.png',lambda L:'0 0 0 2 3 3',m=99)
    s.c('終點端:月台收尾、欄杆、機房、端牆')
    R(216,232,3.4,13.4,-1,1.8);R(216,232,3.4,13.4,.8,.2,'月台地板.png',lambda L:'0 0 0 0 2 1')
    for d in(3.5,13.3): R(216,232,d-.1,d+.1,1,1.1,BR,bu)
    R(231.8,232,3.4,13.4,1,1.1,BR,bu)
    R(233,238.5,4.2,12.6,-1,4.6,BR,bu);s.flex(None,235.7,8.4,3.6,10,7.2,2.4,1.6,1.7,'紅瓦屋頂.png')
    R(247,256,-3.6,21,-1,4.4,AR,au);s.flex(None,251.5,8.7,3.4,26.6,11,16,1.2,3.0,'紅瓦屋頂.png');R(243.6,259.4,-4.8,-4.4,3.2,.3,Lx+'黃瓦簷.png',tile) if 0 else None
    s.bx('L',240,256,3.35,-1,.3,2.6,BR,bu);R(232,247,20.7,21,-1,2.6,BR,bu)
    s.c('站前廣場鋪面(二號、一號出口外)')
    for z0,z1,d0,d1 in((120,163,-40,-7.6),(199,262,-40,-17.2),(229,262,-17.2,-3.8),(256.2,284,-40,40),(152,163,21,40),(199,244,21.2,40)): R(z0,z1,d0,d1,G-.4,.47,Lx+'廣場磚.png',lambda L,w=abs(d1-d0):'0 0 0 2 %.1f %.1f'%(4*w/8,3*L/8))
    s.c('出口站名')
    for z,d in((145,-7.65),(181,-34.1),(181,25.95)): s.bx(None,z-5,z+5,d,G+3.9,.14,.8,'淡水站看板單.png',lambda L:'-.17 0 0 2 .8 3')
    s.save()
exit_sign();paving();build5();tamsui()
