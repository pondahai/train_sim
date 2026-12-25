import json,math,re,sys,os;sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['tools','.']
import numpy as np
SP=os.path.dirname(os.path.abspath(__file__))
from osm_buildings import latlon_to_en
src=open(SP+'/lay.py',encoding='utf-8').read().split("if __name__")[0]
_a=sys.argv;sys.argv=['x',SP];exec(src);sys.argv=_a
F={w:trace(w,1.) for w in CMD}
for w in F: F[w]=np.c_[F[w],np.r_[0,np.cumsum(F[w][:-1,5])]]
def W(lat,lon): e,n=latlon_to_en(lat,lon,25.1343073,121.4965158);return 2177.5-e,7577.7+n
def rel(p,w='out'):
    f=F[w];j=np.hypot(f[:,0]-p[0],f[:,2]-p[1]).argmin();h=f[j,3];dx,dz=p[0]-f[j,0],p[1]-f[j,2]
    return f[j,6]+dx*math.cos(h)+dz*math.sin(h), dx*math.sin(h)-dz*math.cos(h)  # 正=左側
