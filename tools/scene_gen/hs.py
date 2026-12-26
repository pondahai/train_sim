exec(open(__file__.replace('hs.py','sc.py'),encoding='utf-8').read())
sys.path.insert(0,SP);sys.path.insert(0,os.getcwd())
import zlib,random,scene_cli as cli
from retex import *
from osm_buildings import min_area_rect,polygon_area
s_=open(SP+'/gen_line.py',encoding='utf-8').read();i=s_.index('def emit(');exec(s_[i:s_.index('for b_ in sorted(B')])
d_=open(SP+'/depot.py',encoding='utf-8').read();i=d_.index('def rects(');exec(d_[i:d_.index("O.append('#地面(道碴)')")])
f_=open(SP+'/fill.py',encoding='utf-8').read();i=f_.index('def cor(');exec(f_[i:f_.index('OB=[]')])
NEW='房屋_北投至淡水.txt';sc=open('scene.txt',encoding='utf-8').read();ln='import %s 25.0657556 121.5181223\n'%NEW
if ln in sc: sc=sc.replace(ln,'')
open('scene.txt','w',encoding='utf-8',newline='').write(sc)
s,_=cli.parse('scene.txt')
S=np.array([(*p,) for d,g in cli.segments_with_distance(s) for t in np.arange(0,g.length,4.) for p in [g.get_position_orientation(t)[0]]])[:,[0,2]]
OB=[]
for l,b in s.buildings:
    x,y,z,w,d,h=[float(b[i]) for i in(1,2,3,7,8,9)]
    if y+h<1.2 or z<7300: continue
    OB.append((x,z,math.hypot(w,d)/2,cor(x,z,w,d,float(b[5]))))
OX=np.array([o[:3] for o in OB]);print('既有物件',len(OB))
def clear(x,z,w,d,ry,extra=(),m=.3):
    A=cor(x,z,w,d,ry,m);R=math.hypot(w,d)/2+m
    for k in np.where(np.hypot(OX[:,0]-x,OX[:,1]-z)<OX[:,2]+R)[0]:
        if sat(A,OB[k][3]): return False
    if any(sat(A,q) for q in extra): return False
    r=math.radians(ry);u=S[:,0]-x;v=S[:,1]-z;a=u*math.cos(r)-v*math.sin(r);b=u*math.sin(r)+v*math.cos(r)
    return not ((abs(a)<w/2+4.5)&(abs(b)<d/2+4.5)).any()
LANDMARK={291266260,291266300,291266480,291266517,291266560,292265326}   # 已由 shell.py 做成獨立場景(淡水殼牌倉庫.txt)
D=json.load(open(SP+'/north.json',encoding='utf-8'))['elements'];out=[];done=[];C=dict(棟=0,樓層有標=0,樓層估計=0,衝突略過=0,示意=0);skip=[]
def low(x,z,w,d,ry,n,tex): 
    H=n*3.4+.4;c=f'{x:.1f} %.2f {z:.1f} 0 {ry%360:.1f} 0 %.1f %.1f %.2f 沿線/%s'
    return [f'#{n}樓','building '+c%(-.4,w,d,H,'%s.png 0 0 0 2 %d %d'%(tex,4*max(1,round(max(w,d)/12)),3*n)),'building '+c%(H-.4,w+.3,d+.3,.5,'屋頂.png 0 0 0 2 %d 3'%(4*max(1,round(max(w,d)/12))))]
for e in D:
    t=e.get('tags',{});k=t.get('building')
    if not k or k in('train_station','depot','roof','carport','construction'): continue
    if e['id'] in LANDMARK: continue
    G=[e['geometry']] if e.get('geometry') else [m['geometry'] for m in e.get('members',[]) if m.get('role')=='outer' and m.get('geometry')]
    for g in G:
        P=np.array([W(o['lat'],o['lon']) for o in g if o])
        if len(P)<4: continue
        if np.hypot(*(P[0]-P[-1]))<.01: P=P[:-1]
        c=P.mean(0);dist=np.hypot(S[:,0]-c[0],S[:,1]-c[1]).min();sl=rel(c)
        try: lv=round(float(t['building:levels']))
        except Exception: lv=0
        if dist>170 and not(lv>=8 and dist<300 or lv>=15 and dist<450 and 3000<sl[0]<4000) and np.hypot(*(c-F['out'][-1,[0,2]]))>520 or sl[0]<40: continue   # 終點淡水站周圍放寬到 520 公尺
        A=polygon_area([tuple(q) for q in P])
        if A<28 or 1000<sl[0]<2560 and sl[1]>0: continue
        rnd=zlib.crc32(str(e['id']).encode());n=lv
        if not n:
            C['樓層估計']+=1
            mx,mz,w,d,_=min_area_rect([tuple(q) for q in P]);comp=A/(w*d+1e-6)
            if k in('industrial','warehouse','shed','service','outbuilding','garage','hangar'): n=1
            elif k in('school','college','university','kindergarten','public','hospital'): n=3+rnd%2
            elif k=='house': n=2+rnd%2
            elif A<70: n=1+rnd%3
            elif k=='apartments' and sl[0]>4900 and 350<A<1400 and min(w,d)>14: n=10+rnd%6
            elif k in('commercial','office','retail','hotel'): n=4+rnd%4
            else: n=(4,4,5,5,3)[rnd%5]
        else: C['樓層有標']+=1
        mr=min_area_rect([tuple(q) for q in P]);R=[]
        # 世界 (x,z) 平面角 a → ry=90-a 時長軸沿 z;此處 w 沿 x
        if A/(mr[2]*mr[3])>.8 or A<150: R=[(mr[0],mr[1],mr[2],mr[3],-mr[4])]
        else:
            a,u,v,q=rects(P)
            for x0,x1,z0,z1 in q: m=v*(x0+x1)/2+u*(z0+z1)/2;R.append((m[0],m[1],x1-x0,z1-z0,math.degrees(a)))
        ok=[r for r in R if clear(*r)]
        if not ok: C['衝突略過']+=1;skip.append((k,round(sl[0]),round(sl[1])));continue
        C['棟']+=1
        if t.get('name'): out.append('#'+t['name'].replace('\n',' '))
        for x,z,w,d,ry in ok:
            done.append(cor(x,z,w,d,ry))
            if k in('industrial','warehouse','shed','hangar'): out+=low(x,z,w,d,ry,max(1,n)+1,'鐵皮')
            elif n<=2: out+=low(x,z,w,d,ry,n,('公寓_米白','公寓_灰','公寓_粉褐')[rnd%3])
            elif k in('school','college','university','office','hospital','public'): out+=low(x,z,w,d,ry,n,'辦公_灰')
            else: out+=emit(x,z,w,d,ry-180,n,'map' if dist<70 and n<8 else 'osm')
# 沒有建物資料的住宅路段:示意矮房(中央北路外側)
RDS=[]
for l,b in s.buildings:
    if '道路_北投至淡水' in str(l) and float(b[9])==.4: RDS.append(cor(float(b[1]),float(b[3]),float(b[7])+1,float(b[8]),float(b[5])))
RC=np.array([q.mean(0) for q in RDS]);RR=np.array([np.hypot(*(q[0]-q.mean(0))) for q in RDS])
rng=random.Random(7);o=F['out'];ex=['#示意房屋(OSM 無建物資料的住宅路段,位置與樓層皆為示意)']
for a,b in((1390,1990),(2800,3230)):
    for off in(28,46,64):
        m=a
        while m<b:
            t=o[np.abs(o[:,6]-m).argmin()];h=t[3];w=rng.choice((12,14,16));d=rng.choice((14,18,24));la=-(off+rng.uniform(0,3))
            x,z=t[0]+la*math.sin(h),t[2]-la*math.cos(h);ry=90-math.degrees(h)
            if rng.random()<.85 and clear(x,z,w,d,ry,done) and not any(sat(cor(x,z,w,d,ry,.5),RDS[i]) for i in np.where(np.hypot(RC[:,0]-x,RC[:,1]-z)<RR+20)[0]): ex+=emit(x,z,w,d,ry-180,rng.choice((2,3,3,4,4,5)),'osm');done.append(cor(x,z,w,d,ry));C['示意']+=1
            m+=d+rng.choice((1.5,3,8))
print(C,skip[:12],len(out),len(ex))
open(NEW,'w',encoding='utf-8',newline='').write('\n'.join(['#北投至淡水沿線房屋(世界座標子場景);輪廓來自 OSM,未標樓層者依類型與面積估計','#資料來源: © OpenStreetMap contributors (ODbL)']+out+ex)+'\n')
k='import 北投機廠.txt 25.0657556 121.5181223\n';assert sc.count(k)==1
open('scene.txt','w',encoding='utf-8',newline='').write(sc.replace(k,ln+k))
