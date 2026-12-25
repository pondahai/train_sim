"""淡海輕軌:紅樹林站(高架島式站台)與往竿蓁林的高架橋。線形依 OSM(lrt.json),高度與外觀為示意。
先跑 rds.py、hs.py、sta.py;之後再跑 mtn.py、gnd.py。"""
exec(open(__file__.replace('lrt.py','sc.py'),encoding='utf-8').read())
from PIL import Image
from ground import G as gnd                                        # 山坡高度
OUT='輕軌_紅樹林.txt';T='textures/沿線/';K='混凝土長面.jpg'
J=json.load(open(SP+'/lrt.json',encoding='utf-8'))
def res(P,st=2.):
    P=np.array(P);L=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))];q=np.arange(0,L[-1],st);return np.c_[np.interp(q,L,P[:,0]),np.interp(q,L,P[:,1])]
A,B=[res([W(*p) for p in J[k]]) for k in 'ab']                    # A 靠馬路側,B 靠捷運側
END=880.                                                         # 之後離捷運 350 公尺以上,不再畫
near=lambda p,Q:Q[np.hypot(Q[:,0]-p[0],Q[:,1]-p[1]).argmin()]
C=np.array([(p+near(p,B))/2 for p in A]);C=res(C)
k=np.ones(5)/5;C=np.c_[np.convolve(np.pad(C[:,0],2,'edge'),k,'valid'),np.convolve(np.pad(C[:,1],2,'edge'),k,'valid')];C=C[:int(END/2)]
S=np.r_[0,np.cumsum(np.hypot(*np.diff(C,axis=0).T))]
Hd=lambda s:(lambda d:d/np.hypot(*d))(at(s+3)-at(s-3))
def at(s): return np.array([np.interp(s,S,C[:,0]),np.interp(s,S,C[:,1])])
def sep(s):
    """該處兩軌間距(垂直於中線)"""
    p,d=at(min(max(s,3),S[-1]-3)),Hd(min(max(s,3),S[-1]-3));n=np.array((d[1],-d[0]));r=[]
    for Q in(A,B): v=Q-p;m=np.abs(v@d)<3;r.append((v[m]@n).mean() if m.any() else 0)
    return r
TOP=7.6                                                          # 紅樹林站橋面(軌道底)高度
DE=S[-1];DS=DE-150
# 橋面隨山坡爬升:至少高出地面 6 公尺,坡度不超過 6%;末端落到山坡上
_q=np.arange(0,DE+1,2.);_g=gnd(np.array([at(v) for v in _q]));_y=np.maximum(TOP,_g+6)
for _ in range(2):
    for i in range(1,len(_q)): _y[i]=max(_y[i],_y[i-1]-.12)
    for i in range(len(_q)-2,-1,-1): _y[i]=max(_y[i],_y[i+1]-.12)
_y[_q<100]=TOP
for i in range(1,len(_q)): _y[i]=min(_y[i],_y[i-1]+.12)
_y=np.where(_q>DS,_y+(_g[-1]-.1-_y)*np.clip((_q-DS)/(DE-DS),0,1),_y)
def yt(s): return float(np.interp(s,_q,_y))
print('橋面高',_y[::40].round(1),'離地',(_y-_g)[::40].round(1))
rng=np.random.default_rng(5);O=['#淡海輕軌紅樹林站與高架橋(世界座標子場景)','#線形: © OpenStreetMap contributors (ODbL);高度、站體外觀為示意']
def off(s,l): s=min(max(s,3.01),DE-3.01) if not 3<s<DE-3 else s;d=Hd(s);p=at(s);return p+np.array((d[1],-d[0]))*l
def bar(a,b,la,lb,w,y,h,tex=K,uv=None,tilt=0,ya=None,yb=None):
    p,q=off(a,la),off(b,lb);L=math.hypot(*(q-p));m=(p+q)/2;ya=yt(a) if ya is None else ya;yb=yt(b) if yb is None else yb
    O.append('building %.2f %.2f %.2f %.2f %.2f %g %.2f %.2f %.2f %s %s'%(m[0],(ya+yb)/2+y,m[1],math.degrees(math.atan2(yb-ya,L)),math.degrees(math.atan2(q[0]-p[0],q[1]-p[1])),tilt,w,L+.08,h,tex if tex=='月台地板.png' else '沿線/'+tex,uv or '%.1f %.1f 0 2 %.2f %.2f'%(rng.random(),rng.random(),max(w,h)/6,L/8)))
def col(im,name): Image.new('RGB',(8,8),im).save(T+name)
col((226,231,232),'輕軌白.png');col((232,190,20),'止衝擋黃.png');col((150,158,162),'鋼軌灰.png')
# 綠色磁磚牆(樓梯、電梯間)
im=np.zeros((128,128,3));
for i in range(8):
    for j in range(8): im[i*16:i*16+16,j*16:j*16+16]=[(206,214,200),(150,178,150),(92,132,110),(188,204,184)][rng.integers(0,4)]
im[::16]*=.85;im[:,::16]*=.85;Image.fromarray(im.astype('uint8')).save(T+'輕軌磁磚.png')
im=np.full((96,256,3),(168,206,204.));im[:6]=im[-6:]=im[:,:5]=im[:,126:131]=(232,236,236);im+=np.linspace(14,-14,96)[:,None,None];Image.fromarray(np.clip(im,0,255).astype('uint8')).save(T+'輕軌玻璃.png')
plain='0 0 0 2 4 3'
# --- 道路與捷運軌道:橋墩要避開 ---
RB=[]
for f_ in('道路_北投至淡水.txt',):
    for l in open(f_,encoding='utf-8'):
        t=l.split()
        if l.startswith('building') and float(t[7])>3: RB.append([float(v) for v in(t[1],t[3],t[5],t[7],t[8])])
RB=np.array(RB);MT=np.vstack([F['out'],F['in']])[:,[0,2]]
def blocked(p,m=1.6):
    r=np.radians(RB[:,2]);a,b=p[0]-RB[:,0],p[1]-RB[:,1]
    return bool(((np.abs(a*np.cos(r)-b*np.sin(r))<RB[:,3]/2+m)&(np.abs(a*np.sin(r)+b*np.cos(r))<RB[:,4]/2+m)).any()) or np.hypot(*(MT-p).T).min()<4.2
O.append('#橋面、欄牆、箱梁、鋼軌')
ST0,ST1=22.,76.                                                   # 站台起訖(中線里程)
s=0.
while s<DE-1:
    e=min(s+(9 if s<100 or s>DS else 7),DE);(a0,b0),(a1,b1)=sep(s),sep(e);lo0,hi0=min(a0,b0),max(a0,b0);lo1,hi1=min(a1,b1),max(a1,b1)
    lo0,lo1,hi0,hi1=[np.clip(v,-6.5,6.5) for v in(lo0,lo1,hi0,hi1)];w=max(hi0-lo0,hi1-lo1)+4.2;c0,c1=(lo0+hi0)/2,(lo1+hi1)/2
    if yt((s+e)/2)-gnd(at((s+e)/2))[0]>.5:
        bar(s,e,c0,c1,w,-.5,.5);bar(s,e,c0,c1,w*.55,-1.6,1.1)
        for g in(-1,1): bar(s,e,c0+g*(w/2-.1),c1+g*(w/2-.1),.2,-.6,1.55,'輕軌白.png',plain)
    else: bar(s,e,c0,c1,w,-.45,.45)
    for u,v in((lo0,lo1),(hi0,hi1)):
        bar(s,e,u,v,2.4,0,.12)
        for g in(-.72,.72): bar(s,e,u+g,v+g,.08,.12,.12,'鋼軌灰.png',plain)
    s=e
O.append('#橋墩');np_=0;s=8.
while s<DS+95:
    for ds in(0,3,-3,6,-6,9,-9,12,-12,15):
        q=s+ds;l=sum(sep(q))/2;p=off(q,l)
        if 3<q<DE and not blocked(p):
            z0=gnd(p)[0]-.8;h=yt(q)-1.6-z0-.4
            if h>1: bar(q-.9,q+.9,l,l,2.2,0,h+.4,ya=z0,yb=z0);bar(q-1,q+1,l,l,5.6,-2.2,.7,ya=yt(q),yb=yt(q));np_+=1
            break
    s+=31
O.append('#電車線桿與接觸線')
for q in np.arange(96,DE-20,36):
    (a,b)=sep(q);hi=max(a,b)+1.75;p=off(q,hi);O.append('cylinder %.2f %.2f %.2f 0 0 0 .11 6.6'%(p[0],yt(q)-.3,p[1]));bar(q-.05,q+.05,(a+b)/2+.6,(a+b)/2+.6,abs(a-b)+2.6,6.,.1,'鋼軌灰.png',plain)
for a_,b_ in zip(np.arange(8,DE-20,12),np.arange(20,DE-8,12)):
    for i in(0,1): bar(a_,b_,sep(a_)[i],sep(b_)[i],.04,5.7,.04,'鋼軌灰.png',plain)
O.append('#紅樹林站:島式站台、頂棚、側面玻璃、止衝擋')
def half(q): a,b=sep(q);return (a+b)/2,abs(a-b)/2
c,h=half(50);pw=2*h-2.75
bar(ST0,ST1,c,c,pw,0,.72);bar(ST0,ST1,c,c,pw,.72,.13,'月台地板.png','0 0 0 0 1 9')
for g in(-1,1): bar(ST0,ST1,c+g*(pw/2-.45),c+g*(pw/2-.45),.2,.85,.02,'月台警戒線.png','0 0 0 2 4 %d'%(3*38))
R=h+2.35                                                         # 外側彎管柱
for q in np.arange(ST0-4,ST1+5,9):
    for g in(-1,1):
        bar(q-.22,q+.22,c+g*R,c+g*R,.44,-.4,4.3,'輕軌白.png',plain)
        for (x0,y0),(x1,y1) in(((R,3.8),(R-.5,5.1)),((R-.5,5.1),(R-1.7,6.1)),((R-1.7,6.1),(R-3.4,6.6))):
            t=math.degrees(math.atan2(y1-y0,x1-x0));L=math.hypot(x1-x0,y1-y0)+.2;p=off(q,c+g*(x0+x1)/2);d=Hd(q)
            O.append('building %.2f %.2f %.2f 0 %.2f %.1f %.2f .44 .44 沿線/輕軌白.png %s'%(p[0],yt(q)+(y0+y1)/2-.2,p[1],math.degrees(math.atan2(d[0],d[1])),t*g if 0 else -t*g,L,plain))
    bar(q-.15,q+.15,c,c,2*(R-3.2),6.45,.3,'輕軌白.png',plain)
for g in(-1,1):
    bar(ST0-6,ST1+6,c+g*(R-3.1),c+g*(R-3.1),3.4,6.75,.16,'輕軌白.png',plain);bar(ST0-6,ST1+6,c+g*(R-.02),c+g*(R-.02),.06,.9,1.5,'輕軌玻璃.png','0 0 0 2 %d 3'%(4*22))
bar(ST0-6,ST1+6,c,c,max(.8,2*(R-4.8)),6.85,.1,'輕軌玻璃.png','0 0 0 2 4 %d'%(3*22))
for q in(34,48,62): bar(q-1.4,q+1.4,c,c,.8,1.3,.1,'素面.png',plain);bar(q-1.2,q+1.2,c,c,.25,.85,.45,'素面.png',plain)
for q in(28,42,56,70): bar(q-.2,q+.2,c,c,.4,.85,5.7,'輕軌白.png',plain)
bar(49,53,c,c,.12,3.6,.8,'出口牌.png','0 0 0 2 4 3')
for i in(0,1):
    l=sep(ST0)[i]
    bar(ST0-.6,ST0-.25,l,l,2.3,.75,.45,'止衝擋黃.png',plain);bar(ST0-.6,ST0-.25,l,l,2.3,.15,.25,'止衝擋黃.png',plain)
    for g in(-.95,.95): bar(ST0-2.4,ST0-.3,l+g,l+g,.18,.15,.3,'止衝擋黃.png',plain);bar(ST0-.6,ST0-.3,l+g,l+g,.18,.15,.9,'止衝擋黃.png',plain)
O.append('#樓梯與電梯間、往捷運站的連通廊')
bar(2,12,c,c,2*R,-TOP-.4,TOP-.1+.4,'輕軌磁磚.png','0 0 0 2 20 24');bar(1,13.5,c,c,2*R,0,5.2,'輕軌磁磚.png','0 0 0 2 20 12');bar(0,14.5,c,c,2*R+1,5.2,.35,'輕軌白.png',plain)
bar(13.4,13.6,c,c,2*h-4,0,2.8,'車站大廳.png','0 0 0 2 4 3')
bar(12.9,13.62,c,c,4.6,3.0,.75,'輕軌站名.png','0 0 0 2 4 3')
from PIL import ImageDraw,ImageFont
im=Image.new('RGB',(768,128),(206,36,52));d=ImageDraw.Draw(im);d.ellipse((26,14,126,114),fill=(255,255,255));fo_=lambda z:ImageFont.truetype('C:/Windows/Fonts/msjhbd.ttc',z)
d.text((76,62),'V01',(206,36,52),font=fo_(40),anchor='mm');d.text((150,46),'輕軌紅樹林站',(255,255,255),font=fo_(56),anchor='lm');d.text((152,102),'LRT Hongshulin Station',(255,255,255),font=fo_(26),anchor='lm');im.save(T+'輕軌站名.png')
open(OUT,'w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print('輕軌',len(O),'橋長 %.0f'%DE,'橋墩',np_,'站台寬 %.1f'%pw)
raw=open('scene.txt',encoding='utf-8').read();k='import 沿線_北投至淡水.txt 25.0657556 121.5181223';assert k in raw
if OUT not in raw: open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(k,k+'\nimport %s 25.0657556 121.5181223'%OUT))
