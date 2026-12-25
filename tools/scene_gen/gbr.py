exec(open(__file__.replace('gbr.py','sc.py'),encoding='utf-8').read())
from PIL import Image,ImageDraw
Lx='沿線/';T='textures/沿線/';rng=np.random.default_rng(3);K='混凝土長面.jpg'
def base(w,h,c,s):
    a=np.ones((h,w,3))*np.array(c)+rng.normal(0,s,(h,w,1));return Image.fromarray(np.clip(a,0,255).astype('uint8'))
base(128,128,(186,44,42),3).save(T+'紅鋼.png')
im=base(128,192,(74,74,76),6);d=ImageDraw.Draw(im);[d.rectangle((x,0,x+2,191),fill=(226,226,222)) for x in(10,115)];im.save(T+'匝道.png')
im=base(256,192,(74,74,76),6);d=ImageDraw.Draw(im);[d.rectangle((x,0,x+2,191),fill=(226,226,222)) for x in(10,243)];[d.rectangle((x,0,x+2,191),fill=(228,186,60)) for x in(122,131)];[d.rectangle((x,20,x+2,104),fill=(226,226,222)) for x in(66,187)];im.save(T+'道路_四線.png')
O=['#關渡大橋(世界座標子場景):主橋為五孔、三座紅色中路式鋼拱,兩岸引道、匝道與橋下道路','#平面線形來自 OSM;跨距比例、橋面高與拱高依照片估計','#資料來源: © OpenStreetMap contributors (ODbL)']
D={e['id']:e for e in json.load(open(SP+'/north.json',encoding='utf-8'))['elements'] if e['type']=='way'}
G=lambda i:[tuple(W(q['lat'],q['lon'])) for q in D[i]['geometry']]
k=[0]
def beam(P,Q,w,h,tex,uv=None,top=False,ext=0.):
    """連接兩點的長方塊;top=True 表示 P、Q 在頂面,否則在中心"""
    P,Q=np.array(P,float),np.array(Q,float);d=Q-P;H=math.hypot(d[0],d[2]);L=np.linalg.norm(d)
    if L<.05: return
    ry=math.degrees(math.atan2(d[0],d[2]));rx=math.atan2(d[1],H);n=np.array([-d[0]/L*math.sin(rx)*(L/max(H,1e-6)) if H>.01 else 0,math.cos(rx),-d[2]/L*math.sin(rx)*(L/max(H,1e-6)) if H>.01 else 0])
    c=(P+Q)/2-n*h*(1 if top else .5);k[0]+=1
    uv=uv or '%.1f %.1f 0 2 %.2f %.2f'%(k[0]*.3%1,k[0]*.7%1,max(w,h)/6,L/8)
    O.append('building %.2f %.3f %.2f %.2f %.2f 0 %g %.2f %g %s%s %s'%(c[0],c[1],c[2],math.degrees(rx),ry,w,L+ext,h,Lx,tex,uv))
# ---- 主橋
A,B=np.array(G(250500239)[0]),np.array(G(250500239)[-1]);L=math.hypot(*(B-A));t=(B-A)/L;nv=np.array([-t[1],t[0]]);YE,YC=10.,16.
deck=lambda u:YC-(YC-YE)*((u-L/2)/(L/2))**2
pt=lambda u,v,y:(A[0]+t[0]*u+nv[0]*v,y,A[1]+t[1]*u+nv[1]*v)
sp=np.array([44,143,165,143,44])*L/539;pr=np.r_[0,np.cumsum(sp)];Y0=1.8;RB=10.35;RED='紅鋼.png'
rd=lambda ln:'0 0 0 2 4 %.2f'%(3*ln/9)
O.append('#主橋橋面');us=np.linspace(0,L,45)
for a,b in zip(us,us[1:]):
    ln=b-a;beam(pt(a,0,deck(a)),pt(b,0,deck(b)),19,.5,'道路_四線.png',rd(ln),True,.05)
    for s in(-1,1):
        beam(pt(a,s*9.4,deck(a)+.1),pt(b,s*9.4,deck(b)+.1),.6,2.4,RED,None,True,.05);beam(pt(a,s*9.35,deck(a)+1.1),pt(b,s*9.35,deck(b)+1.1),.2,.18,RED,None,True)
        beam(pt((a+b)/2,s*9.35,deck((a+b)/2)),pt((a+b)/2+.01,s*9.35,deck((a+b)/2)+1),.15,.15,RED)
    beam(pt(a,-9,deck(a)-1.1),pt(a,9,deck(a)-1.1),.5,1.1,RED)
O.append('#鋼拱、橫撐、吊桿')
def rib(f,u0,u1,n):
    U=np.linspace(u0,u1,n+1)
    for a,b in zip(U,U[1:]):
        for s in(-1,1): beam(pt(a,s*RB,f(a)),pt(b,s*RB,f(b)),1.3,1.9,RED,None,False,.35)
    return U
for i,h in((1,31.),(2,37.),(3,31.)):
    a,b=pr[i],pr[i+1];f=lambda u:Y0+4*h*(u-a)*(b-u)/(b-a)**2
    U=rib(f,a,b,24)
    N=[u for u in np.linspace(a,b,19) if f(u)>deck(u)+6.5]
    for u in N: beam(pt(u,-RB,f(u)),pt(u,RB,f(u)),.7,.9,RED)
    for p,q,m in zip(N,N[1:],range(99)): s=1 if m%2 else -1;beam(pt(p,-s*RB,f(p)),pt(q,s*RB,f(q)),.45,.5,RED)
    for u in np.linspace(a,b,21):
        if f(u)>deck(u)+2:
            for s in(-1,1): p=pt(u,s*RB,0);O.append('building %.2f %.2f %.2f 0 %.2f 0 .16 .16 %.2f %s素面.png 0 0 0 2 4 3'%(p[0],deck(u)-.6,p[2],math.degrees(math.atan2(*t)),f(u)-deck(u),Lx))
O.append('#兩端半拱與橋台')
for p,e,s1 in((pr[1],0,-1),(pr[4],L,1)):
    q=e-s1*4;f=lambda u:Y0+(deck(q)-1.6-Y0)*(1-((q-u)/(q-p))**2);rib(f,p,q,7)
O.append('#水中橋墩')
for p in pr[1:5]:
    for s in(-1,1):
        x=pt(p,s*RB,0);O.append('cylinder %.2f -6 %.2f 0 0 0 2.3 7.2 %s素面.png'%(x[0],x[2],Lx))
    beam(pt(p,-RB-2.6,1.6),pt(p,RB+2.6,1.6),4.6,1.5,K);beam(pt(p,-RB,Y0+1.3),pt(p,RB,Y0+1.3),1.4,1.4,RED)
# ---- 引道與匝道:(way, 反向, 起點高, 終點高, 寬, 貼圖)
trk=np.vstack([F['out'],F['in']])[:,[0,2]];GR=-.17
R=[]
def way(ids,ys,w,tex):
    P=[]
    for i in ids:
        g=G(abs(i));g=g[::-1] if i<0 else g;P+=g if not P else g[1:]
    P=np.array(P);s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]
    # 高度控制點:(里程比例 或 該 way 的結點位置) → 線性,再平滑
    brk=[0];c=0
    for i in ids: g=np.array(G(abs(i)));c+=np.hypot(*np.diff(g,axis=0).T).sum();brk.append(c)
    n=max(2,round(s[-1]/8));u=np.linspace(0,s[-1],n+1);y=np.interp(u,brk,ys)
    Y=y.copy()
    for _ in range(3): Y[1:-1]=(Y[:-2]+2*Y[1:-1]+Y[2:])/4
    R.append((np.c_[np.interp(u,s,P[:,0]),Y,np.interp(u,s,P[:,1])],w,tex))
RA='匝道.png';X2='道路.png';X4='道路_四線.png'
way([-1338627475],[10,9.4],15,X4);way([-87103274],[9.4,8.6],11,X2)
way([1435082431,194611491],[8.6,7.1,GR],6,RA);way([-1435082432,-194611494],[8.6,7.1,GR],6,RA)
way([-33069282,-1338627476,-1121200768,-17491257],[10,8.0,4.6,2.0,GR],6,RA)
way([194611508,194611509,385036380],[9.4,8.4,1.4,GR],6,RA)
way([74166720],[10,8.4],14,X4);way([1121245070,1121245069,74166716],[8.4,7.3,3.8,GR],7.5,X2)
way([-1121245072,-1121245071,-105602880],[8.4,7.4,3.6,GR],6,RA)
way([33072352,194611512,385036374],[10,5.2,1.6,GR],6,RA);way([-74166703,-1085524768,-1085524769],[10,4.6,.6,GR],6,RA)
O.append('#引道與匝道')
GD=[(i,w,x) for i,w,x in((17491242,7.5,X2),(33072350,5,RA),(250500332,7.5,X2),(256191894,10.5,X2),(335589363,7.5,X2),(385036402,10.5,X2),(832940003,7.5,X2),(832940024,10.5,X2),(1096885210,10.5,X2),(1096885211,7.5,X2),(1096893669,10.5,X2),(1096893670,7.5,X2),(1096893671,7.5,X2),(1096893673,7.5,X2),(1435082423,7.5,X2),(1435082424,13,X2),(1435082435,7.5,X2),(385036381,5,RA),(17491237,10.5,X2),
 (105602855,7.5,X2),(250500222,7.5,X2),(363155334,7.5,X2),(365764783,5,RA),(105602883,7.5,X2),(1435082421,5,RA),(1435082422,7.5,X2),(1435082429,10.5,X2),(1435082430,7.5,X2),(408783244,7.5,X2),(408783245,7.5,X2),(365764780,7.5,X2),(365764782,7.5,X2))]
gp=[]
for i,w,x in GD:
    P=np.array(G(i));s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))];r=np.array([rel(p) for p in P])
    u=np.linspace(0,s[-1],max(2,round(s[-1]/2)));q=np.c_[np.interp(u,s,P[:,0]),np.interp(u,s,P[:,1])];gp+=[(*p,w/2) for p in q]
gp=np.array(gp);hit=[]
for P,w,tex in R:
    acc=0;m=0
    for p,q in zip(P,P[1:]):
        ln=np.linalg.norm(q-p);el=(p[1]+q[1])/2>.6
        beam(p,q,w,1.2 if el else .4,tex,rd(ln),True,.5)
        h=np.array([q[0]-p[0],q[2]-p[2]]);h/=np.hypot(*h);v=np.array([-h[1],h[0]])
        c=(p+q)/2
        if el:
            beam((p[0],p[1]-.7,p[2]),(q[0],q[1]-.7,q[2]),w+.25,.9,K,None,True,.5)
            for s in(-1,1):
                a=(p[0]+v[0]*s*w/2,p[1]+.75,p[2]+v[1]*s*w/2);b=(q[0]+v[0]*s*w/2,q[1]+.75,q[2]+v[1]*s*w/2)
                # 其他匝道匯入處不設護欄
                mid=np.array([(a[0]+b[0])/2,(a[2]+b[2])/2])
                if any(o is not P and (np.hypot(o[:,0]-mid[0],o[:,2]-mid[1])<ow/2+3.).any() for o,ow,_ in R): continue
                beam(a,b,.25,.95,K,None,True,.4)
        acc+=ln
        if el and c[1]>2.2 and acc>22 and np.hypot(trk[:,0]-c[0],trk[:,1]-c[2]).min()>5 and (np.hypot(gp[:,0]-c[0],gp[:,1]-c[2])-gp[:,2]).min()>1.4 and np.hypot(c[0]-A[0],c[2]-A[1])>12:
            acc=0;m+=1;W_=min(w*.45,4);O.append('building %.2f -.5 %.2f 0 %.2f 0 %.1f 1.6 %.2f %s%s %.1f 0 0 2 %.2f %.2f'%(c[0],c[2],math.degrees(math.atan2(*h)),W_,c[1]-1.6+.5-.3,Lx,K,m*.3%1,W_/6,c[1]/8))
    
for e,u in((A,0),(B,L)):   # 主橋端橋墩
    beam(pt(u,-8,YE-2.4),pt(u,8,YE-2.4),2.4,1.6,K)
    for s in(-6,6): x=pt(u,s,0);O.append('building %.2f -1 %.2f 0 %.2f 0 2 2 %.2f %s%s 0 0 0 2 .5 1'%(x[0],x[2],math.degrees(math.atan2(*t)),YE-2.2,Lx,K))
O.append('#橋下平面道路(民權路、龍米路)')
for j,(i,w,x) in enumerate(GD):
    x=x if x!=X2 else '道路_單向2.png' if w<9 else '道路_單向3.png'
    P=np.array(G(i));s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]
    # 只取橋區附近
    n=max(1,round(s[-1]/14));u=np.linspace(0,s[-1],n+1);y=GR-.02-.012*(j%6)
    for a,b in zip(u,u[1:]):
        p=(np.interp(a,s,P[:,0]),y,np.interp(a,s,P[:,1]));q=(np.interp(b,s,P[:,0]),y,np.interp(b,s,P[:,1]));r=rel(((p[0]+q[0])/2,(p[2]+q[2])/2))
        if not 4060<r[0]<5250 or r[1]>0 and not 4150<r[0]<4900: continue
        beam(p,q,w,.4,x,rd(b-a),True,.6)
open('關渡大橋.txt','w',encoding='utf-8',newline='').write('\n'.join(O)+'\n');print(len(O))
t_=open('scene.txt',encoding='utf-8').read();ln='import 關渡大橋.txt 25.0657556 121.5181223\n'
if ln not in t_:
    q='import 北投機廠.txt 25.0657556 121.5181223\n';assert t_.count(q)==1;open('scene.txt','w',encoding='utf-8',newline='').write(t_.replace(q,q+ln))
# ---- 八里岸地面:只補 沿線_北投至淡水.txt 沒鋪到的格子
C=50;cov=set()
for l in open('沿線_北投至淡水.txt',encoding='utf-8'):
    p=l.split()
    if p and p[0]=='building' and float(p[7])>=50:
        x,z,w,d=float(p[1]),float(p[3]),float(p[7]),float(p[8])
        for i in range(round((x-w/2)/C),round((x+w/2)/C)):
            for j in range(round((z-d/2)/C),round((z+d/2)/C)): cov.add((i,j))
near=np.vstack([r[0][:,[0,2]] for r in R]+[np.array(G(i)) for i,_,_ in GD if rel(G(i)[0])[1]>400])
near=near[near[:,0]>6250];add=[]
for i in range(124,150):
    for j in range(106,150):
        c=np.array((i*C+25,j*C+25))
        if (i,j) in cov or np.hypot(*(near-c).T).min()>400: continue
        add.append((i,j))
# 水域:在八里河岸線以東者。河岸以自行車道(左岸)為準
bk=np.vstack([np.array(G(i)) for i in(85957720,137014567,385036372,385036377,385036378,385036379,1434839437,1434839441) if i in D])
o=['#八里岸地面'];n=[0,0]
rows={}
for i,j in add:
    c=np.array((i*C+25,j*C+25));b=bk[np.hypot(bk[:,1]-c[1],0).argmin()];w=int(c[0]<b[0]-20)
    rows.setdefault((j,w),[]).append(i);n[w]+=1
for (j,w),I in rows.items():
    I.sort();s=I[0];p=s
    for q in I[1:]+[None]:
        if q!=p+1 if q is not None else True:
            m=p-s+1;o.append('building %g %g %g 0 0 0 %d %d 1 沿線/%s.png 0 0 0 2 %d 9'%((s+p+1)*C/2,-2.4 if w else -1.4,j*C+25,m*C,C,'河水' if w else '綠地',m*12));s=q
        p=q
print('地面格',n,len(cov));open('關渡大橋.txt','a',encoding='utf-8',newline='').write('\n'.join(o)+'\n')
