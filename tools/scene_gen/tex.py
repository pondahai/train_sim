import numpy as np,os
from PIL import Image,ImageDraw,ImageFont
T='textures/';L=T+'沿線/';r=np.random.default_rng(5)
def noise(im,a): 
    x=np.asarray(im).astype(float);x+=r.normal(0,a,x.shape[:2])[...,None];return Image.fromarray(np.clip(x,0,255).astype('uint8'))
def ribs(w,h,c,p,axis):
    n=w if axis==0 else h;t=np.arange(n)%p/p;s=np.where(t<.3,1.12,np.where(t<.42,.68,.95+.1*np.sin(t*6)))
    a=np.ones((h,w,3))*np.array(c);a*=(s[None,:,None] if axis==0 else s[:,None,None]);return noise(Image.fromarray(np.clip(a,0,255).astype('uint8')),4)
ribs(256,256,(222,132,46),32,1).save(L+'橘瓦.png');ribs(1024,256,(222,132,46),8,0).save(L+'橘瓦屋頂.png')
ribs(256,256,(166,62,44),32,1).save(L+'紅瓦.png');ribs(1024,256,(166,62,44),8,0).save(L+'紅瓦屋頂.png')
ribs(1024,256,(92,118,138),16,0).save(L+'藍灰屋頂.png')
im=ribs(512,256,(205,210,212),16,1);d=ImageDraw.Draw(im);d.rectangle((200,0,312,255),fill=(168,196,208));[d.line((200,y,312,y),fill=(120,140,150),width=2) for y in range(0,256,32)];im.save(L+'廠房屋頂.png')
# 廠房牆:淺灰浪板+藍色帶+大門
im=ribs(512,256,(196,204,206),8,0);d=ImageDraw.Draw(im);d.rectangle((0,0,511,34),fill=(38,98,168))
for x in(0,256): d.rectangle((x+40,96,x+216,255),fill=(70,84,94));[d.line((x+k,96,x+k,255),fill=(52,62,70),width=2) for k in range(40,217,22)];d.rectangle((x+40,52,x+216,82),fill=(120,150,168))
im.save(L+'廠房牆.png')
# 車站大廳立面:石材柱、深色玻璃、門楣
im=noise(Image.new('RGB',(512,256),(196,184,164)),6);d=ImageDraw.Draw(im)
for x in range(0,512,128):
    d.rectangle((x+22,74,x+106,255),fill=(44,54,60));d.rectangle((x+22,74,x+106,110),fill=(96,120,132));d.line((x+64,74,x+64,255),fill=(150,150,146),width=3);d.line((x+22,111,x+106,111),fill=(150,150,146),width=4)
    d.rectangle((x+30,190,x+58,250),fill=(200,176,110))
d.rectangle((0,0,511,10),fill=(150,138,118));d.rectangle((0,56,511,62),fill=(150,138,118));im.save(L+'車站大廳.png')
# 紅磚、拱門
def brick(w,h):
    a=np.zeros((h,w,3));
    for y in range(0,h,8):
        for x in range(-16,w,16):
            o=8 if y//8%2 else 0;c=np.array((196,122,88))*r.uniform(.86,1.1);a[y:y+7,max(0,x+o):max(0,x+o+15)]=c;a[y+7:y+8,:]=(168,120,96)
    a[a.sum(2)==0]=(168,120,96);return Image.fromarray(np.clip(a,0,255).astype('uint8'))
brick(256,256).save(L+'紅磚.png')
im=brick(512,256);d=ImageDraw.Draw(im)
for x in(0,256):
    d.ellipse((x+30,70,x+226,200),fill=(196,180,160));d.rectangle((x+30,135,x+226,255),fill=(196,180,160));d.ellipse((x+40,82,x+216,196),fill=(38,36,38));d.rectangle((x+40,138,x+216,255),fill=(38,36,38))
    d.rectangle((x+52,170,x+204,196),fill=(110,96,72))
d.rectangle((0,20,511,28),fill=(196,180,160));im.save(L+'紅磚拱門.png')
for x in range(0,512,128): d.ellipse((x+54,34,x+74,54),fill=(236,232,222))
im.save(L+'紅磚拱門.png')
# 磁磚、月台磁磚牆(八角花窗)、車站端牆、天窗、黃瓦簷
def tiles(w,h,c,p):
    a=np.ones((h,w,3))*np.array(c)
    for y in range(0,h,p):
        for x in range(0,w,p): a[y:y+p,x:x+p]*=r.uniform(.95,1.05)
    a[::p]*=.8;a[:,::p]*=.8;return Image.fromarray(np.clip(a,0,255).astype('uint8'))
tiles(256,256,(158,152,142),16).save(L+'磁磚.png')
im=tiles(512,256,(196,182,162),12);d=ImageDraw.Draw(im);d.rectangle((0,16,511,40),fill=(178,42,40))
for x in(128,384):
    o=lambda k:[(x-k,130-k*.42),(x-k*.42,130-k),(x+k*.42,130-k),(x+k,130-k*.42),(x+k,130+k*.42),(x+k*.42,130+k),(x-k*.42,130+k),(x-k,130+k*.42)]
    d.polygon(o(50),fill=(150,138,122));d.polygon(o(43),fill=(196,214,218))
    for k in(28,12): d.line(o(k)+[o(k)[0]],fill=(52,48,44),width=4)
    for u,v in((-1,0),(0,-1),(1,0),(0,1)): d.line((x+u*12,130+v*12,x+u*43,130+v*43),fill=(52,48,44),width=4)
im.save(L+'車站磁磚牆.png')
im=tiles(384,320,(158,152,142),14);d=ImageDraw.Draw(im)           # 6.6 x 5.55 公尺;月台面在下緣上方 1.4 公尺
d.rectangle((104,104,176,239),fill=(44,46,50));d.rectangle((98,98,182,104),fill=(120,114,106))
for x in(40,300): d.rectangle((x,120,x+34,154),fill=(52,60,68));d.rectangle((x,120,x+34,154),outline=(120,114,106),width=4)
im.save(L+'車站端牆.png')
im=Image.new('RGB',(256,64),(236,238,236));d=ImageDraw.Draw(im)
for x in range(6,256,25): [d.rectangle((x,y,x+17,y+15),fill=(150,176,186)) for y in(10,32)]
im.save(L+'天窗.png');ribs(256,256,(226,168,52),32,1).save(L+'黃瓦簷.png')
# 月台門
im=Image.new('RGB',(512,128),(176,182,186));d=ImageDraw.Draw(im)
for x in(0,256): d.rectangle((x+8,14,x+118,104),fill=(120,148,158));d.rectangle((x+128,6,x+248,122),fill=(206,210,212));d.rectangle((x+136,16,x+184,100),fill=(112,142,154));d.rectangle((x+192,16,x+240,100),fill=(112,142,154));d.rectangle((x+128,108,x+248,116),fill=(236,190,40))
im.save(L+'月台門.png')
# 側線(道碴+枕木+鋼軌,沿 v 方向);道碴.png 已換成 CC0 素材做的圖,不再產生
b=np.ones((256,256,3))*np.array((122,114,104))+r.normal(0,16,(256,256,1));B=Image.fromarray(np.clip(b,0,255).astype('uint8'))
d=ImageDraw.Draw(B);[d.rectangle((38,y,218,y+12),fill=(98,90,82)) for y in range(4,256,32)]
for x in(70,178): d.rectangle((x,0,x+8,255),fill=(92,72,60));d.rectangle((x+2,0,x+5,255),fill=(190,190,192))
B.save(L+'側線.png')
# 列車側面(cube 佈局:四面各 1/4;頂面取下方)
im=Image.new('RGB',(1024,384),(214,218,220));d=ImageDraw.Draw(im)
for q in range(4):
    x=q*256;d.rectangle((x,128,x+255,255),fill=(222,226,228));d.rectangle((x,204,x+255,216),fill=(28,88,170));d.rectangle((x,244,x+255,255),fill=(60,62,66))
    if q in(0,2):
        for k in range(4): d.rectangle((x+8+k*62,150,x+34+k*62,192),fill=(44,56,64));d.rectangle((x+40+k*62,144,x+60+k*62,240),outline=(150,154,158),width=2);d.rectangle((x+43+k*62,150,x+57+k*62,192),fill=(44,56,64))
    else: d.rectangle((x+20,140,x+236,196),fill=(34,42,50));d.rectangle((x+30,222,x+60,236),fill=(250,240,190));d.rectangle((x+196,222,x+226,236),fill=(250,240,190))
im.save(L+'列車.png')
# 站名
F='C:/Windows/Fonts/msjhbd.ttc';f=lambda n:ImageFont.truetype(F,n)
for n,e,k in(('復興崗','Fuxinggang','23'),('忠義','Zhongyi','24'),('關渡','Guandu','25'),('竹圍','Zhuwei','26'),('紅樹林','Hongshulin','27'),('淡水','Tamsui','28')):
    im=Image.open(T+'奇岩站看板單.png').convert('RGBA');d=ImageDraw.Draw(im);bg=im.getpixel((330,150));d.rectangle((420,18,1700,278),fill=bg);d.rounded_rectangle((424,46,608,254),30,fill=(255,255,255));
    d.text((516,98),'R',font=f(84),fill=(30,30,30),anchor='mm');d.text((516,196),k,font=f(84),fill=(30,30,30),anchor='mm');d.text((670,140),n,font=f(160),fill='white',anchor='lm');w=d.textlength(n,font=f(160));d.text((700+w,162),e,font=f(76),fill='white',anchor='lm');im.save(T+n+'站看板單.png')
    im=Image.open(T+'奇岩站告示牌.jpg').convert('RGB');d=ImageDraw.Draw(im);bl=im.getpixel((700,60));d.rectangle((100,4,790,118),fill=bl);d.rounded_rectangle((34,27,88,95),12,fill='white');d.text((61,48),'R',font=f(24),fill=(20,20,20),anchor='mm');d.text((61,78),k,font=f(24),fill=(20,20,20),anchor='mm');d.text((108,46),n+'站資訊圖',font=f(40),fill='white',anchor='lm');d.text((108,90),e+' Station Information Map',font=f(22),fill='white',anchor='lm');im.save(T+n+'站告示牌.jpg',quality=88)
fs=['沿線/橘瓦.png','沿線/橘瓦屋頂.png','沿線/紅瓦.png','沿線/廠房屋頂.png','沿線/廠房牆.png','沿線/車站大廳.png','沿線/紅磚拱門.png','沿線/月台門.png','沿線/側線.png','沿線/列車.png','淡水站告示牌.jpg']
import sys
S=Image.new('RGB',(1000,900),'white')
for i,q in enumerate(fs): a=Image.open(T+q).convert('RGB');a.thumbnail((320,200));S.paste(a,(i%3*330,i//3*210))
S.paste(Image.open(T+'紅樹林站看板單.png').convert('RGB').crop((0,0,2400,309)).resize((330,43)),(660,840));S.save(sys.argv[1]+'/tx.png')
