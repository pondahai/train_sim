"""圓山站周邊房屋:對照 OSM 輪廓,把場景還沒有的建物補上,連同底下的地面與道路。
既有物件不動,重疊的 OSM 建物略過。參數:Overpass 資料檔(預設本資料夾的 yh.json)。"""
import sys,os,json,math,zlib,random;sys.stdout.reconfigure(encoding='utf-8');SP=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[SP,'tools','.']
import numpy as np,scene_cli as cli
from retex import *
from osm_buildings import min_area_rect,polygon_area,latlon_to_en
s_=open(SP+'/gen_line.py',encoding='utf-8').read();i=s_.index('def emit(');exec(s_[i:s_.index('for b_ in sorted(B')])
d_=open(SP+'/depot.py',encoding='utf-8').read();i=d_.index('def rects(');exec(d_[i:d_.index("O.append('#地面(道碴)')")])
f_=open(SP+'/fill.py',encoding='utf-8').read();i=f_.index('def cor(');exec(f_[i:f_.index('OB=[]')])
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
NEW='房屋_圓山站.txt';ANCHOR='import 沿線_民權西路至劍潭_校正.txt 25.0657556 121.5181223'
X0,X1,Z0,Z1=-690,270,230,1180;NEARD=400                      # 範圍(世界座標)與離軌道最遠距離
open(NEW,'w').close();s,_=cli.parse('scene.txt')
S=np.array([p for r in cli.split_routes(s)[:2] for d,g in r for t in np.arange(0,g.length,3.) for p in [g.get_position_orientation(t)[0]]]);S=S[(S[:,2]>Z0-450)&(S[:,2]<Z1+450)]
num=lambda b,*k:[float(b[i]) for i in k]
OB=[];GR=[];RIV=[]
for l,b in s.buildings:
    x,y,z,w,d,h=num(b,1,2,3,7,8,9)
    if not(X0-250<x<X1+250 and Z0-250<z<Z1+250) or '近軌' in str(l): continue
    q=(x,z,math.hypot(w,d)/2,cor(x,z,w,d,float(b[5])))
    if y+h>1.2 and h>1 and y<20: OB.append(q)
    elif w*d>300 and -.6<y+h<1: GR.append(q+(y+h,'道路' in str(b[16]) or '柏油' in str(b[16])))
    if y+h<-2 or '河水' in str(b[16]): RIV.append(q)
for _,c in s.cylinders:
    x,y,z,r,h=num(c,1,2,3,7,8)
    if X0<x<X1 and Z0<z<Z1 and y+h>1.2: OB.append((x,z,r*1.42,cor(x,z,2*r,2*r,0)))
HL=[num(h,1,2,3,4,5) for _,h in s.hills if h[0]=='hill']
def hillh(x,z): return max([y+h*.5*(math.cos(math.pi*math.hypot(x-a,z-c)/r)+1) for a,y,c,r,h in HL if math.hypot(x-a,z-c)<r],default=-99)
def over(A,x,z,R,L): return any(math.hypot(o[0]-x,o[1]-z)<o[2]+R and sat(A,o[3]) for o in L)
def track(x,z,w,d,ry,m,low=99):
    r=math.radians(ry);u=S[:,0]-x;v=S[:,2]-z;a=u*math.cos(r)-v*math.sin(r);b=u*math.sin(r)+v*math.cos(r);return ((abs(a)<w/2+m)&(abs(b)<d/2+m)&(S[:,1]<low)).any()
def inpoly(P,x,z):
    c=False
    for (a,b),(e,f) in zip(P,np.roll(P,-1,0)):
        if (b>z)!=(f>z) and x<a+(z-b)/(f-b)*(e-a): c=not c
    return c
D=json.load(open(sys.argv[1] if len(sys.argv)>1 else SP+'/yh.json',encoding='utf-8'))['elements']
def rings(e): return [np.array([W(o['lat'],o['lon']) for o in g if o]) for g in ([e['geometry']] if e.get('geometry') else [m['geometry'] for m in e.get('members',[]) if m.get('role')=='outer' and m.get('geometry')])]
box=lambda P:len(P)>1 and P[:,0].max()>X0 and P[:,0].min()<X1 and P[:,1].max()>Z0 and P[:,1].min()<Z1
E=[(e.get('id'),e.get('tags',{}),P) for e in D if e.get('tags') for P in rings(e) if box(P)]
OWN=[P for i,_,P in E if i in(60793441,764011467,183801913)]   # 圓山公園、圓山自然景觀公園:建物由 yp.py 負責
C=dict(公園內略過=0,棟=0,樓層有標=0,樓層估計=0,已有物件略過=0,在山丘上略過=0,太遠略過=0,道路段=0,地面=0);out=[];done=[];skip=[]
L='沿線/'
def low(x,z,w,d,ry,n,tex,y0=-.4):
    H=n*3.4+.4;c=f'{x:.1f} %.2f {z:.1f} 0 {ry%360:.1f} 0 %.1f %.1f %.2f 沿線/%s';u=4*max(1,round(max(w,d)/12))
    return ['building '+c%(y0,w,d,H,f'{tex}.png 0 0 0 2 {u} {3*n}'),'building '+c%(y0+H,w+.3,d+.3,.5,f'屋頂.png 0 0 0 2 {u} 3')]
def temple(x,z,w,d,ry):                                # 廟宇:磚紅牆身加橘瓦斜屋頂
    h=4.5 if min(w,d)<9 else 6.;t=(w+2,d+2,max(w-3,w*.6),.4) if w>d else (w+2,d+2,.4,max(d-3,d*.6))
    return [f'building {x:.1f} -0.40 {z:.1f} 0 {ry%360:.1f} 0 {w:.1f} {d:.1f} {h+.4:.2f} 沿線/公寓_紅磚.png 0.1 0.1 0 2 1 1',f'flexroof {x:.1f} {h:.2f} {z:.1f} 0 {ry%360:.1f} 0 {t[0]:.1f} {t[1]:.1f} {t[2]:.1f} {t[3]:.1f} {min(w,d)*.3:.1f} 0 0 dijanan01.png']
def canopy(x,z,w,d,ry):                                # 棚架:只有屋頂與柱
    o=[f'building {x:.1f} 5.00 {z:.1f} 0 {ry%360:.1f} 0 {w:.1f} {d:.1f} 0.40 沿線/鐵皮.png 0 0 0 2 {4*max(1,round(max(w,d)/10))} 3']
    return o+[f'cylinder {a:.1f} -0.4 {b:.1f} 0 0 0 0.25 5.4' for a,b in cor(x,z,w,d,ry,-1)]
def shape(P):
    if np.hypot(*(P[0]-P[-1]))<.01: P=P[:-1]
    if len(P)<3: return 0,[]
    A=polygon_area([tuple(q) for q in P]);m=min_area_rect([tuple(q) for q in P])
    if A<20 or m is None: return A,[]
    if A/(m[2]*m[3])>.8 or A<150: return A,[(m[0],m[1],m[2],m[3],-m[4])]
    a,u,v,q=rects(P);R=[]
    for x0,x1,z0,z1 in q: c=v*(x0+x1)/2+u*(z0+z1)/2;R.append((c[0],c[1],x1-x0,z1-z0,math.degrees(a)))
    return A,R
for id_,t,P in E:
    k=t.get('building')
    if not k or k in('train_station','transportation','construction','toilets') or t.get('location')=='underground': continue
    c=P.mean(0)
    if not(X0<c[0]<X1 and Z0<c[1]<Z1): continue
    # 699007108 是護國禪寺後方坡腳的小屋,估計樓層會過高,不做
    if id_ in(11736180,857123141): continue           # 臺北市立美術館由 tfam.py 負責
    if id_==699007108 or any(inpoly(P_,*c) for P_ in OWN): C['公園內略過']+=1;continue
    dist=np.hypot(S[:,0]-c[0],S[:,2]-c[1]).min()
    if dist>NEARD: C['太遠略過']+=1;continue
    A,R=shape(P)
    if A<28: continue
    if hillh(*c)>.6: C['在山丘上略過']+=1;continue
    ok=[r for r in R if not over(cor(*r,.3),r[0],r[1],math.hypot(r[2],r[3])/2+.3,OB) and not track(*r,4.5)]
    if not ok: C['已有物件略過']+=1;skip.append(t.get('name') or k);continue
    rnd=zlib.crc32(str(id_).encode())
    try: n=round(float(t['building:levels']))
    except Exception: n=0
    if n: C['樓層有標']+=1
    else:
        C['樓層估計']+=1
        if k in('school','university','public','civic'): n=3+rnd%2
        elif k=='house': n=2
        elif A<70: n=1+rnd%3
        elif k in('commercial','office','hotel'): n=6+rnd%4
        elif '大樓' in t.get('name',''): n=10+rnd%4
        else: n=(4,4,5,5,3)[rnd%5]
    C['棟']+=1
    if t.get('name'): out.append('#'+t['name'].replace('\n',' '))
    for r in ok:
        x,z,w,d,ry=r;done.append(cor(*r))
        if k=='roof': out+=canopy(*r)
        elif k=='temple': out+=temple(*r)
        elif n<=2 or dist>200 or k in('school','university','public','civic','church'):
            tex='辦公_灰' if k in('school','university','public','civic') else ('公寓_米白','公寓_灰','公寓_粉褐','公寓_紅磚')[rnd%4] if n<8 else ('大樓_白','大樓_褐')[rnd%2]
            out+=low(x,z,w,d,ry,max(1,n),tex)
        else: out+=emit(x,z,w,d,ry-180,n,'osm')
# ---- 地面:墊在現有地面(頂 -0.25 以上)之下;出土段與河道不鋪
PK=[P for _,t,P in E if t.get('leisure')=='park'];g=40;gnd=[];HAVE=set()
for x in np.arange(X0+g/2,X1,g):
    for z in np.arange(Z0+g/2,Z1,g):
        A=cor(x,z,g,g,0)
        if np.hypot(S[:,0]-x,S[:,2]-z).min()>NEARD+40 or track(x,z,g,g,0,6,1.5) or over(A,x,z,29,RIV): continue
        cover=[all(any(math.hypot(o[0]-p,o[1]-q)<o[2] and sat(cor(p,q,.2,.2,0),o[3]) for o in GR) for p,q in cor(x,z,g,g,0,-1))]
        if cover[0]: continue
        tex='綠地' if any(inpoly(P,x,z) for P in PK) else '市區地面'
        gnd.append(f'building {x:.0f} -1.30 {z:.0f} 0 0 0 {g} {g} 1 沿線/{tex}.png 0 0 0 2 10 7.4');HAVE.add((round((x-X0-g/2)/g),round((z-Z0-g/2)/g)));C['地面']+=1
# ---- 道路:新鋪的地面全畫,現有地面只補主要道路
WD=dict(trunk=10.5,primary=10.5,secondary=9,tertiary=8,residential=6.5,unclassified=6.5,service=4,living_street=5);rd=[]
for n,(id_,t,P) in enumerate(E):
    w=WD.get(t.get('highway'))
    if not w or t.get('tunnel') or t.get('bridge') or t.get('layer','0')not in('0',): continue
    for a,b in zip(P,P[1:]):
        Lg=np.hypot(*(b-a));m=max(1,int(np.ceil(Lg/20)))
        if Lg<1: continue
        for i in range(m):
            p,q=a+(b-a)*i/m,a+(b-a)*(i+1)/m;c=(p+q)/2
            if not(X0<c[0]<X1 and Z0<c[1]<Z1) or w<5 and any(inpoly(P_,*c) for P_ in OWN): continue
            l=Lg/m;ry=math.degrees(math.atan2(*(q-p)))%360;top=-.3
            u=[o for o in GR if math.hypot(o[0]-c[0],o[1]-c[1])<o[2]+l and sat(cor(*c,w,l,ry),o[3])]
            if u:                                     # 現有地面上只補主要道路,避開既有道路、房屋與軌道旁
                top=max(o[4] for o in u)
                if w<8 or any(o[5] for o in u) or track(*c,w,l,ry,14) or over(cor(*c,w,l,ry),*c,l+w,OB): continue
            elif (int((c[0]-X0)//g),int((c[1]-Z0)//g)) not in HAVE or track(*c,w,l,ry,3,3): continue
            rd.append(f'building {c[0]:.1f} {top-.20+.004*(n%9):.3f} {c[1]:.1f} 0 {ry:.1f} 0 {w} {l+.6:.1f} 0.24 沿線/{"道路" if w>6 else "柏油"}.png 0 0 0 2 4 {3*l/9:.2f}');C['道路段']+=1
key=lambda l:l.split('沿線/')[1].split()[0] if '沿線/' in l else ''
open(NEW,'w',encoding='utf-8',newline='').write('\n'.join(['#圓山站周邊房屋、地面、道路(世界座標子場景),由 tools/scene_gen/yh.py 產生;輪廓來自 OSM,未標樓層者依類型與面積估計','#資料來源: © OpenStreetMap contributors (ODbL)','#地面']+sorted(gnd,key=key)+['#道路']+sorted(rd,key=key)+['#房屋']+out)+'\n')
raw=open('scene.txt',encoding='utf-8',newline='').read();NL='\r\n' if '\r\n' in raw else '\n';imp=f'import {NEW} 25.0657556 121.5181223'
if imp not in raw: assert raw.count(ANCHOR)==1;open('scene.txt','w',encoding='utf-8',newline='').write(raw.replace(ANCHOR,ANCHOR+NL+imp))
print(C,'行數',len(out)+len(gnd)+len(rd),'略過:',skip)
