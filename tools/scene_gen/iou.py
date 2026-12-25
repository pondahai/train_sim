exec(open(__file__.replace('iou.py','sc.py'),encoding='utf-8').read())
from PIL import Image,ImageDraw
import scene_cli as cli
s,_=cli.parse('scene.txt');X0,Z0=2100,7500;W_=int(6700);H_=4200
a=Image.new('1',(W_,H_));b=Image.new('1',(W_,H_));da,db=ImageDraw.Draw(a),ImageDraw.Draw(b)
for l,q in s.buildings:
    if '房屋_北投至淡水' not in str(l): continue
    x,y,z,w,d,h=[float(q[i]) for i in(1,2,3,7,8,9)]
    if y>0: continue
    r=math.radians(float(q[5]));db.polygon([(x+m*math.cos(r)+n*math.sin(r)-X0,z-m*math.sin(r)+n*math.cos(r)-Z0) for m,n in((-w/2,-d/2),(-w/2,d/2),(w/2,d/2),(w/2,-d/2))],fill=1)
for e in json.load(open(SP+'/north.json',encoding='utf-8'))['elements']:
    if 'building' in e.get('tags',{}) and e.get('geometry'): da.polygon([(p[0]-X0,p[1]-Z0) for p in [W(o['lat'],o['lon']) for o in e['geometry'] if o]],fill=1)
A,B=np.array(a),np.array(b);print('我們的房屋落在 OSM 輪廓內比例(含示意房)',round((A&B).sum()/B.sum(),3))
