"""高架橋、出土段坡道與橋墩:依 scene.txt 的軌道重新產生(北投站以北沿用原檔)。"""
import sys,os,math;sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['tools','.']
import numpy as np
import scene_cli as cli,re
from scipy.spatial import cKDTree
OUTF='高架橋_民權西路至北投_校正.txt';Lx='沿線/';K='混凝土長面.jpg';ZN=7263.
south=lambda x,z:(z<ZN)&(x<3000)                   # 北投站以南;忠義到關渡的平面段 z 也小於 ZN,要用 x 排除
raw=open('scene.txt',encoding='utf8').read().split('\n');raw=['' if t.startswith('import '+OUTF) or t.startswith('import 近軌') or t.startswith('import 聲音') else t for t in raw]
import io,contextlib,scene_parser
with contextlib.redirect_stdout(io.StringIO()): SC=scene_parser.parse_scene_from_lines(raw,'.','scene.txt',load_textures=False)
RT=cli.split_routes(SC);T=[]
def rs(P):
    P=np.array(P,float);d=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,[0,2]],axis=0).T))];k=np.r_[True,np.diff(d)>1e-6];P,d=P[k],d[k];s=np.r_[np.arange(0,d[-1]-.5,1.),d[-1]];q=np.column_stack([np.interp(s,d,P[:,i]) for i in range(3)]);g=np.gradient(q[:,[0,2]],axis=0);g/=np.hypot(*g.T)[:,None];return np.column_stack([q,g,s])
for r in RT:
    o=[]
    for d,g in r:
        for t in np.arange(0,g.length,1.): p,f=g.get_position_orientation(t);o.append((*p,*f,d-r[0][0]+t))
    T.append(np.array(o))
NM=len(T)
for r in RT:
    for d,g in r:
        for b in g.visual_branches:
            q=rs(b['points'])
            if south(q[0,0],q[0,2]): T.append(q)
KD=[cKDTree(t[:,[0,2]]) for t in T]
O=[];DK=[];B=lambda s:O.append(s)
def beam(P,Q,w,h,tex,uv=None,ext=.3):
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);L=np.linalg.norm(d);c=(P+Q)/2-np.array([0,h,0])
    if h==1. and tex==K: DK.append((*c,math.atan2(d[0],d[2]),w,L+ext,h))
    uv=uv or '%.2f 0 0 2 %.2f %.2f'%(len(O)%7/7,4*w/6,3*L/8);B('building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f %s%s %s'%(*c,math.degrees(math.atan2(d[1],H)),math.degrees(math.atan2(d[0],d[2])),w,L+ext,h,Lx,tex,uv))
at=lambda t,i,l,y:(t[i,0]+l*t[i,4],t[i,1]+y,t[i,2]-l*t[i,3])
def near(n,i):    # 其他軌道相對第 n 條第 i 點:(側移, 高差, 編號)
    p=T[n][i];o=[]
    for m in range(len(T)):
        if m==n: continue
        d,j=KD[m].query(p[[0,2]])
        if d<16:
            v=T[m][j,[0,2]]-p[[0,2]]
            if abs(v@p[3:5])<1.6: o.append((v@np.array((p[4],-p[3])),T[m][j,1]-p[1],m))
    return o
BX=[(b[1],b[2],b[3],math.radians(b[5]+180),b[7],b[8],b[9],str(b[16]),str(l)) for l,b in SC.buildings if b[3]<7700]
def cover_test(sel):
    A=np.array([x[:7] for x in sel],float).reshape(-1,7);r=np.hypot(A[:,4],A[:,5])/2;k=cKDTree(A[:,[0,2]]) if len(A) else None;rm=r.max() if len(A) else 0
    def f(x,z,y0=-99,y1=99,m=0.):
        if k is None: return A[:0]
        i=k.query_ball_point((x,z),rm+m);a=A[i];dx,dz=x-a[:,0],z-a[:,2];c,s=np.cos(a[:,3]),np.sin(a[:,3]);return a[(abs(dx*c-dz*s)<a[:,4]/2+m)&(abs(dx*s+dz*c)<a[:,5]/2+m)&(a[:,1]<y1)&(a[:,1]+a[:,6]>y0)]
    return f
STA=re.compile('^(圓山|劍潭|士林|芝山|明德|石牌|唭哩岸|奇岩|北投)站(_校正)?.txt')
deck=cover_test([b for b in BX if STA.match(b[8]) and 3.5<=b[4]<=5 and b[6]<=1.2 and b[5]>=3.5])          # 車站檔自帶橋面
road=cover_test([b for b in BX if re.search('道路|柏油',b[7]) and b[1]<4]);riv=cover_test([b for b in BX if re.search('河水|綠地',b[7]) and b[1]<-10]);solid=cover_test([b for b in BX if b[6]>3 and b[4]*b[5]<9000 and '綠地' not in b[7]])
RAIL=lambda L:'0 0 0 2 %d 3'%(4*max(1,round(L/3.6)))
S0=next(d-RT[0][0][0]+g.length for d,g in RT[0] if d-RT[0][0][0]+g.length>345)     # 隧道段終點
ramp=lambda n,i:T[n][i,1]<2.6
isdeck=lambda b:3.5<=b[4]<=5 and b[6]<=1.2 and b[5]>=3.5
low=cover_test([b for b in BX if (STA.match(b[8]) or b[8].isdigit()) and not isdeck(b) and b[4]*b[5]<2500])     # 月台、站房、階梯、步道
def sta_rail(n,i,j):    # 車站橋面(車站檔自帶)兩側的護欄:遇月台、站房、階梯、步道或鄰軌就斷開
    t=T[n]
    for s in(-1,1):
        def free(q):
            y=t[q,1]
            if any(l*s>0 and abs(l)<6.4 and abs(dy)<.9 and abs(l)<4.45 for l,dy,k in near(n,q)) or any(abs(dy)<4 and abs(l-s*2.1)<1.8 for l,dy,k in near(n,q)): return False
            if any(len(low(*[at(t,q,s*l,0)[c] for c in(0,2)],y+.1,y+1.)) for l in(1.95,2.1,2.25)): return False
            return not any(len(low(*[at(t,q,s*l,0)[c] for c in(0,2)],y-.7,y+1.)) for l in(2.6,3.,3.5,4.))
        ok=[free(q) for q in range(i,j+1)];a=0
        while a<len(ok):
            if not ok[a]: a+=1;continue
            b=a
            while b+1<len(ok) and ok[b+1]: b+=1
            if b-a>=2: beam(at(t,i+a,s*2.1,.75),at(t,i+b,s*2.1,.75),.2,1.75,'高架護欄.png',RAIL(b-a),.12);cnt['車站護欄']+=1
            a=b+1
hd=lambda t:np.unwrap(np.arctan2(t[:,4],t[:,3]))
cnt=dict(橋面=0,護欄=0,車站護欄=0,橋墩=0,坡道=0,略過橋墩=0)
start={0:S0,1:None};d,j=KD[1].query(T[0][int(S0),[0,2]]);start[1]=T[1][j,5]
for n,t in enumerate(T):
    a0=int(start.get(n,0) or 0);h=hd(t);i=a0;last=-9;pier=8
    zN=south(t[:,0],t[:,2])
    while i<len(t)-1:
        if not zN[i]: i+=1;continue
        j=i
        while j+1<len(t) and zN[j+1] and j-i<24:
            m=(i+j+1)//2
            if abs(h[j+1]-h[i])*(j+1-i)/8>.05 or abs((t[i,1]+t[j+1,1])/2-t[m,1])>.03: break
            a,b=near(n,j+1),near(n,i)
            f=lambda q:sorted((k,l>0,round(min(abs(l),4.5)/.5),abs(l)<6.4) for l,dy,k in q if abs(dy)<.9 and .3<abs(l)<7)
            if f(a)!=f(b) and j-i>=3: break
            j+=1
        if j==i: j=i+1
        m=(i+j)//2;y=t[m,1];pq=[]
        full=deck(*t[m,[0,2]],y-1.3,y+.1)
        cov=len(full)>0 and len(deck(*t[i,[0,2]],y-1.3,y+.1))>0 and len(deck(*t[j,[0,2]],y-1.3,y+.1))>0
        if cov: sta_rail(n,i,j);i=j;continue
        ed=[]                                         # 兩端各自的左右邊緣
        for q in(i,j):
            e=[-2.2,2.2]
            for l,dy,k in near(n,q):
                if abs(dy)>=.3:
                    if -4.9<dy<0 and .3<abs(l)<4.05: s=1 if l>0 else 0;v=max(.3,abs(l)-1.85);e[s]=(1 if s else -1)*min(abs(e[s]),v)
                    continue
                if abs(l)<.3:
                    if k<n: e=None;break
                    continue
                if abs(l)<4.45: 
                    s=1 if l>0 else 0;v=max(.3,abs(l)/2)
                    if v<abs(e[s]): e[s]=v if s else -v
            ed.append(e)
        if ed[0] is None or ed[1] is None: i=j;continue
        w0,w1=ed[0][1]-ed[0][0],ed[1][1]-ed[1][0];c0,c1=sum(ed[0])/2,sum(ed[1])/2
        beam(at(t,i,c0,-.03-.004*(n%3)),at(t,j,c1,-.03-.004*(n%3)),max(w0,w1),1.,K);cnt['橋面']+=1
        nb=near(n,m)
        for s in(-1,1):
            if any(l*s>0 and abs(l)<6.4 and abs(dy)<.9 for l,dy,k in nb+near(n,i)+near(n,j)): 
                if ramp(n,m) and n==0:                # 出土段兩軌之間的隔牆
                    l=min((l for l,dy,k in nb if l*s>0),key=abs,default=None)
                    if l and abs(l)>3.7: beam(at(t,i,l/2,1.8),at(t,j,l/2,1.8),.4,3.,K)
                continue
            if any(l*s>0 and abs(l)<3.9 and -6<dy<-.5 for l,dy,k in nb): pass
            if ramp(n,m): beam(at(t,i,s*2.6,2.7),at(t,j,s*2.6,2.7),.8,5.6,K);cnt['坡道']+=1
            else:
                if any(abs(dy)<4 and abs(l-s*2.1)<1.8 for q in(i,m,j) for l,dy,k in near(n,q)): continue
                beam(at(t,i,s*2.1,.75),at(t,j,s*2.1,.75),.2,1.75,'高架護欄.png',RAIL(j-i),.12);cnt['護欄']+=1
        i=j
    # 橋墩:約 25 公尺一座;兩線並行時共用,由編號小的軌道負責
    i=a0+12 if n<NM else 10**9
    while i<len(t)-3:
        if not zN[i] or t[i,1]<2.9: i+=1;continue
        ok=False
        for ds in(0,3,-3,6,-6,9,-9,12):
            q=i+ds
            if not 2<q<len(t)-3 or not zN[q]: continue
            nb=[x for x in near(n,q) if x[2]<NM and abs(x[1])<.9 and abs(x[0])<8.5]
            if any(k<n for _,_,k in nb): ok=None;break
            if len(deck(*t[q,[0,2]],t[q,1]-1.3,t[q,1]+.1)): ok=None;break
            l=(max([0]+[x[0] for x in nb])+min([0]+[x[0] for x in nb]))/2;w=max([0]+[x[0] for x in nb])-min([0]+[x[0] for x in nb])+3.6;x,y,z=at(t,q,l,0)
            if len(road(x,z,m=1.2)) or len(solid(x,z,-3,y-2.5,1.)): continue
            if any(KD[k].query((x,z))[0]<3.6 and T[k][KD[k].query((x,z))[1],1]<y-1.5 for k in range(NM)): continue
            bot=-18.5 if len(riv(x,z)) else -.8
            r=1.1 if w<5 else 1.3;B('cylinder %.2f %g %.2f 0 0 0 %g %.2f 沿線/素面.png 0 0 0 2 8 6'%(x,bot,z,r,y-1.6-bot));a,b=max(0,q-1),q+1;P,Q=at(t,q,l-w/2,-1.),at(t,q,l+w/2,-1.);beam(P,Q,2.4,.9,K,None,0);cnt['橋墩']+=1;ok=True;break
        if ok is False: cnt['略過橋墩']+=1
        i+=25
# 補洞:岔軌剛分開處、車站橋面邊緣等沒有橋面托住的道碴,下面補一塊
stn=cover_test([b for b in BX if b[4]*b[5]>1 and math.hypot(b[4],b[5])<170 and 2<b[1]+b[6]<12]+DK);cnt['補洞']=0
LS=(-1.75,-1.2,-.6,0,.6,1.2,1.75)
for n,t in enumerate(T):
    U=[]
    for i in range(len(t)):
        y=t[i,1];u=set()
        if south(t[i,0],t[i,2]) and y>=2.6 and not(n==0 and i<S0):
            u={l for l in LS if not (lambda a:len(a) and (a[:,1]+a[:,6]>y-.45).any())(stn(*[at(t,i,l,0)[c] for c in(0,2)],y-3,y+.1))}
            if u and any(-4.9<dy<-.3 and abs(l)<4.05 for l,dy,k in near(n,i)): u=set()
        U.append(u)
    i=0
    while i<len(t):
        if not U[i]: i+=1;continue
        j=i;u=set(U[i])
        while j+1<len(t) and j-i<6 and (U[j+1] or j+2<len(t) and U[j+2]): j+=1;u|=U[j]
        lo,hi=(max(-2.05,min(u)-.7),min(2.05,max(u)+.7));a,b=max(0,i-1),min(len(t)-1,j+1);l=(lo+hi)/2
        beam(at(t,a,l,-.06),at(t,b,l,-.06),hi-lo,.95,K);cnt['補洞']+=1;i=j+1
# 北投站以北:原檔照用
rd=lambda f:open(f,encoding='utf-8-sig').read().split('\n')
for f in('高架橋_劍潭至北投.txt','北投站南側高架.txt'):
    k=0
    for t in rd(f):
        w=t.split()
        if w and w[0] in('building','cylinder') and float(w[3])>=ZN+3: O.append(' '.join(w));k+=1
    print('沿用',f,k)
key=lambda l:(l[0]!='b',l.split('沿線/')[1].split()[0] if '沿線/' in l else '')
O.sort(key=key);open(OUTF,'w',encoding='utf-8',newline='').write('\n'.join(['#高架橋(世界座標子場景):民權西路出土段坡道、橋面、護欄、橋墩;依校正後軌道重新產生,橋墩位置為示意','#北投站以北沿用原檔']+O)+'\n');print(cnt,len(O))
