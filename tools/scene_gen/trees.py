import numpy as np;from PIL import Image,ImageDraw
r=np.random.default_rng(4)
def tree(f,cols,trunk,box):
    im=Image.new('RGBA',(256,384),(*cols[0],0));d=ImageDraw.Draw(im);x0,y0,x1,y1=box
    if trunk: d.polygon([(119,384),(124,y1-60),(132,y1-60),(138,384)],fill=(92,76,58,255));[d.line((128,y1-20,128+k,y1-80),fill=(92,76,58,255),width=6) for k in(-50,46)]
    P=[]
    for i in range(420):
        a=r.uniform(0,6.283);q=r.uniform(0,1)**.5*.93;P.append((q*np.cos(a),q*np.sin(a)))
    P.sort(key=lambda p:-p[1])
    for u,v in P:
        x=(x0+x1)/2+u*(x1-x0)/2;y=(y0+y1)/2+v*(y1-y0)/2;s=r.uniform(8,19);c=np.array(cols[0])*(1-(1-v)/2)+np.array(cols[1])*((1-v)/2);c=c*r.uniform(.8,1.15)
        for k in range(7): xx,yy=x+r.normal(0,s*.7),y+r.normal(0,s*.6);t=r.uniform(3,8);d.ellipse((xx-t,yy-t*.8,xx+t,yy+t*.8),fill=(*np.clip(c*r.uniform(.88,1.12),0,255).astype(int),255))
    im.save('textures/沿線/'+f)
tree('樹_闊葉.png',((44,66,32),(112,142,64)),True,(14,12,242,270))
tree('樹_水筆仔.png',((40,60,32),(98,128,58)),False,(8,60,248,380))
