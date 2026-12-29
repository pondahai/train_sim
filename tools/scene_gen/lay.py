import json,math,sys,re,numpy as np
sys.stdout.reconfigure(encoding='utf-8')
from PIL import Image
SP=sys.argv[1];Y0=6.25209388
J={w:json.load(open(f'{SP}/tf_{w}_0.004.json'))['cmd'] for w in('out','in')}
def build(cmd,plan):
    """plan: [(起,訖,千分率)];在坡度變化處切段"""
    out=[];s=0
    cuts=sorted({p for a,b,g in plan for p in(a,b)})
    for c in cmd:
        L=c[1] if c[0]=='straight' else c[1]*abs(math.radians(c[2]))
        b=[s]+[x for x in cuts if s+.5<x<s+L-.5]+[s+L]
        for a,e in zip(b,b[1:]):
            g=sum(g for p,q,g in plan if p-.6<=a and e<=q+.6)
            out.append((c[0],e-a if c[0]=='straight' else c[1],None if c[0]=='straight' else c[2]*(e-a)/L,g))
        s+=L
    return out
l1=560.4*math.radians(12.087);L=Y0/.028
P={'out':[(0,L,-28.)]}
a=440.;b=616-.0
ci=J['in'];s=0;acc=[]
for c in ci:
    s+=c[1] if c[0]=='straight' else c[1]*abs(math.radians(c[2]));acc.append(s)
b=acc[3];P['in']=[(a,b,-Y0/(b-a)*1000)]
def _pt(cmd,w,s1):
    x,z,h=(2177.5,7577.7,53.69) if w=='out' else (2173.7,7581.5,53.70);h=math.radians(h);s=0;A=[]
    for c in cmd:
        k=0 if c[0]=='straight' else math.copysign(1/c[1],c[2]);L=c[1] if c[0]=='straight' else c[1]*abs(math.radians(c[2]));n=max(1,round(L));d=L/n
        for i in range(n): A.append((s,x,z));x+=math.cos(h+k*d/2)*d;z+=math.sin(h+k*d/2)*d;h+=k*d;s+=d
    A=np.array(A);return A if s1 is None else A[np.abs(A[:,0]-s1).argmin()]
_q=_pt(J['out'],'out',9150.);_A=_pt(J['in'],'in',None);RAI=float(_A[np.hypot(_A[:,1]-_q[1],_A[:,2]-_q[2]).argmin(),0]);print('往象山爬坡起點',RAI)
ST=[('復興崗',1180.),('忠義',2630.),('關渡',3495.),('竹圍',5595.),('紅樹林',7450.),('淡水',9575.)]
RA,RL=9150.,250.   # 淡水前爬上高架
P['out']+=[(RA,RA+RL,Y0/RL*1000)]+[(q,q,0.) for _,q in ST];P['in']+=[(RAI,RAI+RL,Y0/RL*1000)]
SEG={w:build(J[w],P[w]) for w in J}
def fmt(g):
    r=[]
    for k,x,t,gr in g:
        q='' if not gr else ' %.4f'%gr
        r.append(('straight %.2f'%x if k=='straight' else 'curve %.1f %.3f'%(x,t))+q)
    return r
CMD={w:fmt(SEG[w]) for w in SEG}
ST0=0
st={'out':(2177.5,6.25209,7577.7,53.69),'in':(2173.7,6.25209,7581.5,53.70)}
def trace(w,step):
    x,y,z,h=st[w];h=math.radians(h);R=[];carry=0
    for c in CMD[w]:
        t=c.split();
        if t[0]=='straight': L=float(t[1]);k=0;g=float(t[2]) if len(t)>2 else 0
        else: k=math.copysign(1/float(t[1]),float(t[2]));L=abs(math.radians(float(t[2])))/abs(k);g=float(t[3]) if len(t)>3 else 0
        n=max(1,round(L/step))
        for i in range(n):
            d=L/n;R.append((x,y,z,h,g,d));hm=h+k*d/2;x+=math.cos(hm)*d;z+=math.sin(hm)*d;y+=g/1000*d;h+=k*d
    return np.array(R)
if __name__=='__main__':
    T={w:trace(w,12.) for w in CMD};F={w:trace(w,2.) for w in CMD}
    for w in T: print(w,'終點',F[w][-1][:3].round(2),'長',F[w][:,5].sum().round(1))
    # 交會處高差
    o,i=F['out'],F['in'];m=1e9
    for p in o[:300]:
        d=np.hypot(i[:,0]-p[0],i[:,2]-p[2]);j=d.argmin()
        if d[j]<3.6: m=min(m,i[j][1]-p[1])
    print('交會最小高差',round(m,2))
    G=['#路基與高架(世界座標子場景):北投到淡水,由 OSM 線形產生']
    rng=np.random.default_rng(3);f=lambda v:('%.2f'%v)
    def box(x,y,z,rx,ry,wd,ln,h,tex=None):
        if tex is None:
            a,b=rng.random(2).round(1);return f'building {x:.2f} {y:.2f} {z:.2f} {rx:.2f} {ry:.2f} 0 {wd:g} {ln:.1f} {h:g} 沿線/混凝土長面.jpg {a:g} {b:g} 0 2 {wd/6:.2f} {ln/8:.2f}'
    SKIP=[(2195.65,7601.02),(2190.75,7604.70),(2204.38,7623.27)]  # 會立在大業路路面上
    for w in T:
        ot=F['in' if w=='out' else 'out'];n=0
        G.append('#'+{'out':'往淡水','in':'往象山'}[w])
        for k,(x,y,z,h,g,d) in enumerate(T[w]):
            # 段中心
            hm=T[w][k+1][3] if k+1<len(T[w]) else h; hm=(h+hm)/2 if abs(hm-h)<.3 else h
            cx=x+math.cos(hm)*d/2;cz=z+math.sin(hm)*d/2;cy=y+g/1000*d/2;ry=90-math.degrees(hm);rx=math.degrees(math.atan(g/1000))
            hi=cy+.4  # 路面(-0.4)到軌底
            if cy>1.6:
                G.append(box(cx,cy-1,cz,rx,ry,4,d+.5,1))
                for sd in(-1,1):
                    if np.hypot(ot[:,0]-cx-sd*2.12*math.sin(hm),ot[:,2]-cz+sd*2.12*math.cos(hm)).min()<3 and abs(ot[np.hypot(ot[:,0]-cx,ot[:,2]-cz).argmin()][1]-cy)<2: continue
                    G.append(box(cx+sd*2.12*math.sin(hm),cy-1.1,cz-sd*2.12*math.cos(hm),rx,ry,.2,d+.5,1.75))
                if k%2==0 and np.hypot(ot[:,0]-cx,ot[:,2]-cz).min()>4.6 or (k%2==0 and cy<ot[np.hypot(ot[:,0]-cx,ot[:,2]-cz).argmin()][1]-1): min(math.hypot(cx-a,cz-b) for a,b in SKIP)>1 and G.append(f'cylinder {cx:.2f} -.8 {cz:.2f} 0 0 0 1.1 {cy-.2:.2f}')
            elif cy<.2: G.append(f'building {cx:.2f} {cy-.8:.2f} {cz:.2f} {round(rx,2):g} {ry:.2f} 0 4.2 {d+.6:.1f} .8 沿線/道碴.png {rng.random():.1f} {rng.random():.1f} 0 2 7 {d*1.25:.1f}')
            else: G.append(box(cx,-.8,cz,rx,ry,4.2,d+.6,round(cy+.8,2)))
    open('路基_北投至淡水.txt','w',encoding='utf-8',newline='\n').write('\n'.join(G)+'\n')
    # 地面與水面:依底圖顏色分類
    M=np.array(Image.open('textures/map_北投至淡水.png').convert('RGB').convert('RGB')).astype(int)
    XM,ZM=1700+6150+3.8,5700+6100-3.8
    WAT=np.array((170,205,225));GR=[np.array((214,230,205)),np.array((205,224,210))]
    def cls(x0,z0,w,d):
        a=M[max(0,int(ZM-z0-d)):max(0,int(ZM-z0)),max(0,int(XM-x0-w)):max(0,int(XM-x0))][::3,::3].reshape(-1,3)
        if not len(a): return None,0
        wa=(np.abs(a-WAT).max(1)<8).mean();gr=max((np.abs(a-q).max(1)<8).mean() for q in GR)
        return ('水' if wa>.5 else '綠' if gr>.45 else '市'),wa
    A=np.vstack([o,i])[:,[0,2]][::5]
    old=[]
    for l in open('沿線_劍潭至北投.txt',encoding='utf-8'):
        t=l.split()
        if len(t)>10 and t[0]=='building' and '地面' in t[10] and t[2]=='-1.4': old.append((float(t[1]),float(t[3]),float(t[7]),float(t[8])))
    old=np.array(old);C=50;cell={}
    for ix in range(1700//C,8200//C):
        for iz in range(6100//C,11900//C):
            x,z=ix*C+C/2,iz*C+C/2;dd=np.hypot(*(A-(x,z)).T).min()
            if dd>(330 if np.hypot(o[-1,0]-x,o[-1,2]-z)>600 else 560) or ((np.abs(old[:,0]-x)<old[:,2]/2)&(np.abs(old[:,1]-z)<old[:,3]/2)).any() or (z<7600 and x<2400): continue
            c,wa=cls(ix*C,iz*C,C,C)
            if c is None: c='綠'
            if c=='水' and dd<45: c='綠'
            cell[ix,iz]=c
    H=['#沿線(世界座標子場景):地面與水面,依 OSM 底圖顏色分類','#資料來源: © OpenStreetMap contributors (ODbL)'];TX={'市':'市區地面','綠':'綠地','水':'河水'}
    # 沒有什麼建築的「市區」格改成草地
    blg=[l.split() for l in open('房屋_北投至淡水.txt',encoding='utf-8') if l.startswith('building')];are={}
    for t in blg: q=(int(float(t[1])//C),int(float(t[3])//C));are[q]=are.get(q,0)+float(t[7])*float(t[8])
    stp=[F['out'][np.abs(np.cumsum(F['out'][:,5])-q-80).argmin()][[0,2]] for _,q in ST]
    for q,c in cell.items():
        m=(q[0]*C+25,q[1]*C+25)
        if c=='市' and are.get(q,0)<.05*C*C and min(np.hypot(*(p-m)) for p in stp)>110: cell[q]='草'
    TX['草']=TX['綠']='草地'
    done=set();cnt={}
    for (ix,iz),c in sorted(cell.items(),key=lambda q:(q[0][1],q[0][0])):
        if (ix,iz) in done: continue
        n=1
        while n<4 and cell.get((ix+n,iz))==c and (ix+n,iz) not in done: n+=1
        r=1
        while r<4 and all(cell.get((ix+q,iz+r))==c and (ix+q,iz+r) not in done for q in range(n)): r+=1
        done|={(ix+q,iz+s) for q in range(n) for s in range(r)};cnt[c]=cnt.get(c,0)+1
        H.append(f'building {ix*C+n*C/2:g} {-2.4 if c=="水" else -1.4} {iz*C+r*C/2:g} 0 0 0 {n*C} {r*C} 1 沿線/{TX[c]}.png 0 0 0 2 {n*12} {r*9}')
    # 遠處河面
    H.append('#淡水河遠處水面')
    for ix in range(4600//200,8200//200):
        for iz in range(6000//200,11800//200):
            sub=[(ix*4+q,iz*4+s) for q in range(4) for s in range(4)]
            free=[q for q in sub if q not in cell]
            if not free or np.hypot(*(A-(ix*200+100,iz*200+100)).T).min()>1500: continue
            if len(free)==16:
                if cls(ix*200,iz*200,200,200)[1]>.5: H.append(f'building {ix*200+100} -2.4 {iz*200+100} 0 0 0 200 200 1 沿線/河水.png 0 0 0 2 48 36')
            else:
                for q in free:
                    if cls(q[0]*C,q[1]*C,C,C)[1]>.5: H.append(f'building {q[0]*C+25} -2.4 {q[1]*C+25} 0 0 0 50 50 1 沿線/河水.png 0 0 0 2 12 9')
    open('沿線_北投至淡水.txt','w',encoding='utf-8',newline='\n').write('\n'.join(H)+'\n')
    s=0;out=[];N=dict((q,n) for n,q in ST)
    for c,g in zip(CMD['out'],SEG['out']):
        out.append(c);m=[q for q in N if abs(q-s)<.6]
        if m: out.append('#%s站'%N[m[0]]);out.append('import %s站.txt'%N[m[0]])
        t=c.split();s+=float(t[1]) if t[0]=='straight' else float(t[1])*abs(math.radians(float(t[2])))
    json.dump({'out':out,'in':CMD['in']},open(SP+'/cmd_new.json','w'));assert sum('import' in q for q in out)==6
    print('路基',len(G),'地面',len(H),cnt)
    json.dump(CMD,open(SP+'/cmd.json','w'));print(CMD['out'][:5],CMD['in'][:6])
