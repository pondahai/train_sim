import sys,os,time,io,contextlib
os.chdir(sys.argv[1]);sys.path.insert(0,sys.argv[1]);pos=float(sys.argv[2])
import pygame
t0=time.time();real=pygame.display.set_mode
pygame.display.set_mode=lambda size,flags=0,*a,**k:real(size,flags|pygame.HIDDEN,*a,**k)
pygame.event.set_grab=lambda *a:None
import tram as T
F=[];first=[None];ev=pygame.event.get;st=[None]
def get(*a,**k):
    n=time.time()
    if first[0] is None: first[0]=n
    F.append(n);e=ev(*a,**k)
    if n-first[0]>8: e=list(e)+[pygame.event.Event(pygame.QUIT)]
    return e
pygame.event.get=get
up=T.Tram.update
def update(self,*a,**k):
    if len(F)<3: self.distance_on_track=pos;self.current_speed=15.0
    return up(self,*a,**k)
T.Tram.update=update
import main
b=io.StringIO()
with contextlib.redirect_stdout(b):
    try: main.main()
    except SystemExit: pass
o=b.getvalue();bad=[l for l in o.splitlines() if ('警告' in l or '錯誤' in l or 'Error' in l) and 'latlon' not in l]
import numpy as np
d=np.diff(F[20:]);print(sys.argv[1][-12:],pos,'載入 %.1fs'%(first[0]-t0),'frames',len(F),'中位 %.1fms p95 %.1fms'%(np.median(d)*1e3,np.percentile(d,95)*1e3),'bad',len(bad),bad[:4])
