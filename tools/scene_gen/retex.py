import math,zlib
L='沿線/'
def flat(n,w,d,h,m): return f'{L}{n}.png 0 0 0 2 {4*max(1,round(max(w,1)/m))} {3*max(1,round(max(d,1)/m))}'
def facade(w,d,h,key,style=None):
    n=max(1,round(h/3.3)); k=zlib.crc32(key.encode())
    if not style:
        style=['公寓_米白','公寓_粉褐','公寓_灰','公寓_紅磚','公寓_米白','大樓_白'][k%6] if n<=6 else ['大樓_白','大樓_褐','辦公_灰'][k%3]
    return f'{L}{style}.png 0 0 0 2 {4*max(1,round((w+d)/2/7))} {3*n}'
def pick(w,d,h,x,y,z,station):
    a,b=min(w,d),max(w,d)
    if station and ((h>=6.9 and b>=80 and a>=8) or (w==d and w in(7,10))): return f'{L}車站外牆.png 0 0 0 2 {4*max(1,round(b/12))} 3'
    if h<=1 and w==4: return f'concreate_wall.jpg 0 0 0 0 1 {max(1,round(d/6))}'
    if h<=10 and w*d>=5000 and a>=60: return flat('市區地面',w,d,h,16)
    if h<=1 and a>=3 and b>=60: return flat('柏油' if a<=12 else '市區地面',w,d,h,16)
    if a<=1 and b>=5 and h>=5 and not station: return f'concreate_wall.jpg 0 0 0 0 {max(1,round(b/8))} 3'
    if h>=5 and a>=5 and not station:
        if (w,d,h) in((20,100,20),(90,20,20)): return facade(w,d,h,'','辦公_灰')
        if h<=5 or a<8: return flat('素面',b,h,h,5)
        return facade(w,d,h,f'{x},{z},{w}')
    return flat('素面',b,h,h,4)
def retex(text,station):
    out=[]
    for l in text.split('\r\n'):
        t=l.split()
        if t and t[0].lower()=='building' and len(t)==10 and '#' not in l:
            x,y,z,_,_,_,w,d,h=map(float,t[1:]);l=l.rstrip()+' '+pick(w,d,h,x,y,z,station)
        out.append(l)
    return '\r\n'.join(out)
def rd(p): return open(p,encoding='utf-8',newline='').read()
def wr(p,s): open(p,'w',encoding='utf-8',newline='').write(s)
def details(cx,w,z,name,exit_z=None,l=140):
    z0=z-l/2;o=['#細部:警戒線、燈、座椅、垃圾桶']
    for s in(-1,1): o.append(f'building {cx+s*(w/2-.6):g} 1 {z:g} 0 0 0 .3 {l} .02 {L}月台警戒線.png 0 0 0 2 4 300')
    for s in(-1,1): o.append(f'building {cx+s*1.6:g} 6.4 {z:g} 0 0 0 .15 {l-4} .08 {L}素面.png 0 0 0 2 4 3')
    for q in(22,46,92,116):
        o+= [f'building {cx:g} 1.35 {z0+q:g} 0 0 0 1 3 .1 {L}素面.png 0 0 0 2 4 3',f'building {cx:g} 1 {z0+q:g} 0 0 0 .3 2.6 .35 {L}素面.png 0 0 0 2 4 3',f'building {cx:g} 1.45 {z0+q:g} 0 0 0 .08 3 .45 {L}素面.png 0 0 0 2 4 3',f'cylinder {cx:g} 1 {z0+q+2.4:g} 0 0 0 .28 .9']
    if exit_z: 
        ex=7.5;f=exit_z+5
        o+=['#出口:站名、雨遮',f'building {ex} -1.7 {f+.05:g} 0 0 0 5 .1 .9 {name}站看板單.png -.17 0 0 2 .8 3',f'building {ex} -3.4 {f+2.5:g} 0 0 0 10 5 .25 {L}素面.png 0 0 0 2 8 3']
        o+=[f'cylinder {ex+s*4.5:g} -7 {f+4.6:g} 0 0 0 .15 3.6' for s in(-1,1)]
        o+=[f'building {ex} -7 {f+.06:g} 0 0 0 6 .1 3 {L}騎樓店面_1.png 0 0 0 2 2 3'] if 0 else []
    return '\r\n'.join(o)
