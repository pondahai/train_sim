import sys;sys.stdout.reconfigure(encoding='utf-8');sys.path[:0]=['tools','.']
import scene_cli as c,math
s=c.parse('scene.txt')[0]
for st,g in c.segments_with_distance(s):
    n=len(g.points)
    if n>1 and hasattr(g,'radius'):
        q=g.length/(n-1);sg=q*q/8/g.radius
        if sg>.02: print(round(st),'R',round(g.radius),'長',round(g.length),'點',n,'偏差',round(sg,2))
